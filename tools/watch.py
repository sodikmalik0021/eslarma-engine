"""Early warnings (owner 2026-12-28: "предупреждать о проблемах ДО того, как они повлияют на публикацию").

Runs every hour from doctor.py. Looks at the real state (queue, schedule, GitHub runs) and tells the owner in Telegram,
each problem at most once per 12 hours (data/watch.json), even when other notifications are off (tg.alert):
  - lessons reserve for less than 2 days / no new source videos at all
  - tomorrow's lesson slots not covered by ready reels (evening check)
  - a lesson slot passed without a publication
  - a reel went to quarantine (failed quality check), with the reason
  - the clock (beat) or production stopped running
  - all lessons of the day published (evening summary)
"""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tg

TZ = timezone(timedelta(hours=6))
NOW = datetime.now(timezone.utc)
LOC = NOW.astimezone(TZ)
ENGINE = os.environ.get("GH_REPO", "sodikmalik0021/eslarma-engine")
HOLD = ("needs_owner", "hold_unclear", "hold_long", "download_failed", "no_source")


def j(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def ts(v):
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def last_run(wf, ok_only=False):
    r = subprocess.run(["gh", "run", "list", "-R", ENGINE, "-w", wf, "-L", "15", "--json", "createdAt,conclusion,status"], capture_output=True, text=True)
    try:
        runs = json.loads(r.stdout or "[]")
    except Exception:
        return None
    for x in runs:
        if not ok_only or x.get("conclusion") == "success":
            return ts(x.get("createdAt"))
    return False  # no such run among the last ones


def lesson(i):
    return i.get("type") != "zikr"


def main():
    st, q, w = j("data/state.json", {}), j("data/queue.json", []), j("data/watch.json", {})
    told = w.setdefault("told", {})
    slots = st.get("slots") or []
    per_day = max(1, len(slots))
    msgs = []

    def say(key, text, hours=12):
        t = ts(told.get(key))
        if t and NOW - t < timedelta(hours=hours):
            return
        told[key] = NOW.isoformat(timespec="seconds"); msgs.append(text)

    ready = [i for i in q if lesson(i) and i.get("status") in ("ready", "approved")]
    pending = [i for i in q if lesson(i) and i.get("status") in ("new", "retry", "downloaded", "in_progress")]
    days = (len(ready) + 0.7 * len(pending)) / per_day
    src = j("data/sources_last.json", {})
    where = ", ".join(src.get("checked") or []) or "—"
    if not pending and len(ready) < per_day * 2:
        say("no_sources", f"⚠️ Заканчиваются уроки домлы. Готовых роликов: {len(ready)}, новых исходных видео: 0.\n"
            f"Я сам проверил источники ({where}) — новых видео нет.\nЧтобы уроки не остановились, пришлите ссылки на новые видео домлы"
            + ("" if (st.get("settings") or {}).get("ig_discovery") == "1" else " или включите автопоиск в Instagram") + ".")
    elif days < 2:
        say("low_reserve", f"⚠️ Запас уроков на {days:.1f} дн. (готово {len(ready)}, в работе {len(pending)}). Пришлите ещё видео домлы.", 24)
    for e in src.get("errors") or []:
        say("src_err:" + e[:40], f"⚠️ Не удалось проверить источник: {e}", 24)

    # evening: is tomorrow covered?
    if LOC.hour == 20:
        if len(ready) < per_day:
            say("tomorrow", f"⚠️ На завтра готово {len(ready)} урока из {per_day}. Производство продолжается, но может не успеть.", 20)

    # a lesson slot of today passed without a publication
    pub = [ts(i.get("published_at")) for i in q if lesson(i) and i.get("status") == "published"]
    pub = [p for p in pub if p]
    for s in slots:
        h, m = map(int, s.split(":"))
        at = LOC.replace(hour=h, minute=m, second=0, microsecond=0)
        if timedelta(minutes=50) < LOC - at < timedelta(hours=6):
            if not any(at - timedelta(minutes=40) <= p.astimezone(TZ) <= at + timedelta(minutes=50) for p in pub):
                say(f"miss:{at.date()}:{s}", f"❗ Урок в {s} не вышел. " + ("Готовых роликов нет." if not ready else "Готовый ролик есть — проверяю публикацию в Instagram."), 30)

    # quarantine
    first = "quarantine" not in w  # first run: the reels already set aside are not news
    seenq = set(w.get("quarantine") or [])
    for i in q:
        k = str(i.get("video_asset") or i.get("url"))
        if i.get("status") in HOLD and k not in seenq:
            seenq.add(k)
            if first:
                continue
            why = i.get("hold_reason") or i.get("held") or i.get("last_error") or i.get("error") or i.get("status")
            msgs.append(f"🛑 Ролик {k} не прошёл проверку и отложен (не будет опубликован): {str(why)[:200]}")
    w["quarantine"] = sorted(seenq)

    # the program itself
    b = last_run("beat.yml")
    if b is not None and (b is False or NOW - b > timedelta(minutes=45)):
        say("beat", "❗ Часы публикации (beat) не запускались больше 45 минут — ролики могут не выйти. Перезапускаю.", 6)
        subprocess.run(["gh", "workflow", "run", "beat.yml", "-R", ENGINE], capture_output=True)
    if pending:
        p = last_run("produce.yml", ok_only=True)
        if p is not None and (p is False or NOW - p > timedelta(hours=12)):
            say("produce", "❗ Производство роликов не завершалось успешно больше 12 часов, хотя исходники есть. Перезапускаю.", 12)
            subprocess.run(["gh", "workflow", "run", "produce.yml", "-R", ENGINE], capture_output=True)

    # evening summary
    if slots:
        lh, lm = map(int, slots[-1].split(":"))
        if LOC.hour * 60 + LOC.minute >= lh * 60 + lm + 60:
            today = [p for p in pub if p.astimezone(TZ).date() == LOC.date()]
            if len(today) >= per_day:
                say(f"day:{LOC.date()}", f"✅ Сегодня вышли все {per_day} урока. Запас: {len(ready)} готовых, {len(pending)} в работе.", 30)

    w["at"] = NOW.isoformat(timespec="seconds")
    w["reserve"] = {"ready": len(ready), "pending": len(pending), "days": round(days, 1)}
    json.dump(w, open("data/watch.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for m in msgs:
        tg.alert(m)
    print("watch:", w["reserve"], len(msgs), "alerts")
    return msgs


if __name__ == "__main__":
    main()
