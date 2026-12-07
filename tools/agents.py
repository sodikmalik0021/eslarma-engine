"""The 10 agents of the eslarma program and the "office" the owner sees on the site.

Every agent is a real job that runs on GitHub by itself (no Claude needed). This file
  - runs the two thinking agents that have no workflow of their own: the strategist and the weekly reporter;
  - collects how every agent is doing into data/agents.json (the site's "Офис" screen reads it).
Called every hour by tools/doctor.py (workflow doctor.yml) and after the analyst (workflow analyst.yml).

  python3 tools/agents.py            -> strategist + reporter + data/agents.json
"""
import json, os, statistics, subprocess
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)


def j(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def ts(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def ago(t):
    if not t:
        return "ещё не было"
    m = int((NOW - t).total_seconds() // 60)
    return f"{m} мин назад" if m < 60 else f"{m // 60} ч назад" if m < 48 * 60 else f"{round(m / 1440)} дн назад"


def runs(wf, n=8):
    r = subprocess.run(["gh", "run", "list", "-w", wf, "-L", str(n), "--json", "status,conclusion,createdAt"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout or "[]")
    except Exception:
        return []


def kind(i):
    s = str(i.get("set") or "")
    if i.get("type") != "zikr":
        return "lecture"
    return "names" if s.startswith("names") else "quiz" if s.startswith("quiz") else "land" if s.startswith("land") else "zikr"


KIND_RU = {"lecture": "лекции", "zikr": "зикры", "names": "99 имён", "quiz": "викторины", "land": "«Земля оживает»"}


def views_by_kind(q):
    stats = j("growth/stats.json", {})
    by_link = {s.get("permalink"): s for s in stats.values() if isinstance(s, dict) and s.get("permalink")}
    out = {}
    for i in q:
        s = by_link.get(i.get("permalink"))
        if s and s.get("views") is not None:
            out.setdefault(kind(i), []).append(int(s["views"]))
    return out


def strategist(q, st):
    """reads the views of every kind of reel and decides which zikr-slot reels to make more often"""
    v = views_by_kind(q)
    med = {k: statistics.median(x) for k, x in v.items() if len(x) >= 3}
    zk = {k: m for k, m in med.items() if k in ("zikr", "names", "quiz", "land")}
    plan = {"at": NOW.isoformat(timespec="seconds"), "median_views": med, "counts": {k: len(x) for k, x in v.items()}}
    if len(zk) >= 2:
        best = max(zk, key=zk.get)
        plan["prefer"] = best
        plan["note"] = f"Больше всего смотрят {KIND_RU[best]} (в среднем {int(zk[best])} просмотров) — в часы зикра их будет больше."
        st.setdefault("settings", {})["zikr_prefer"] = best
    else:
        plan["note"] = "Пока мало данных: нужно хотя бы по 3 ролика каждого вида с просмотрами."
    json.dump(plan, open("data/strategy.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return plan


def reporter(q):
    """once a week (Monday) a short report in Russian: what came out, what was watched most"""
    last = ts(j("data/report.json", {}).get("at"))
    if last and NOW - last < timedelta(days=6, hours=20):
        return j("data/report.json", {})
    if NOW.weekday() != 0 and last:
        return j("data/report.json", {})
    week = [i for i in q if ts(i.get("published_at")) and NOW - ts(i["published_at"]) < timedelta(days=7)]
    stats = j("growth/stats.json", {})
    by_link = {s.get("permalink"): s for s in stats.values() if isinstance(s, dict) and s.get("permalink")}
    seen = sorted(((by_link.get(i.get("permalink"), {}).get("views") or 0, i.get("hook") or i.get("video_asset")) for i in week), reverse=True)
    rep = {"at": NOW.isoformat(timespec="seconds"), "published": len(week),
           "by_kind": {KIND_RU[k]: sum(kind(i) == k for i in week) for k in KIND_RU if any(kind(i) == k for i in week)},
           "top": [{"title": t, "views": v} for v, t in seen[:3]],
           "text": f"За неделю вышло {len(week)} роликов из 42 запланированных." + (f" Лучший: «{seen[0][1]}» — {seen[0][0]} просмотров." if seen and seen[0][0] else "")}
    json.dump(rep, open("data/report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return rep


def office(q, st, plan, rep):
    A = []

    def add(id_, name, role, state, line, at=None):
        A.append({"id": id_, "name": name, "role": role, "state": state, "line": line, "at": at.isoformat(timespec="seconds") if at else None})
    lec = [i for i in q if i.get("type") != "zikr"]
    zk = [i for i in q if i.get("type") == "zikr"]
    ready = lambda xs: sum(i.get("status") in ("ready", "approved") for i in xs)
    held = sum(i.get("status") == "needs_owner" for i in lec)
    prod = runs("produce.yml")
    busy = any(r["status"] != "completed" for r in prod)
    last_p = max([ts(i.get("ready_at")) for i in lec if i.get("ready_at")] + [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
    add("lectures", "Режиссёр лекций", "Делает ролики-лекции домлы: слышит речь, ставит кадры по смыслу",
        "work" if busy else ("ok" if ready(lec) else "warn"),
        ("Сейчас делает лекцию. " if busy else "") + f"Готово к выходу: {ready(lec)}. На переделке: {held}.", last_p)
    last_z = max([ts(i.get("ready_at")) for i in zk if i.get("ready_at")] + [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
    add("zikr", "Мастер зикров", "Делает зикры по 33, «99 имён» и викторины с живым голосом",
        "ok" if ready(zk) >= 2 else "warn", f"Готово к выходу: {ready(zk)}.", last_z)
    art = (st.get("settings") or {}).get("art_on", "0")
    fails = [x for x in (j(f"data/qa/{(i.get('video_asset') or '')[4:-4]}.json", {}) for i in lec[-12:]) if "painted" in str(x)]
    add("painter", "Художник", "Рисует картинки к лекциям (FLUX на бесплатной видеокарте Kaggle)",
        "ok" if art in ("0", "") else ("warn" if fails else "ok"),
        "Сейчас лекции идут в старом рисованном стиле, новый художник на проверке." if art in ("0", "") else ("Kaggle не дорисовывает картинки." if fails else "Рисует."))
    day = [x for x in (j(f"data/qa/{(i.get('video_asset') or '')[4:-4]}.json", {}) for i in q[-20:]) if x]
    ok_n = sum(bool(x.get("pass")) for x in day)
    add("qa", "Контролёр качества", "Проверяет каждый ролик до выхода и не пускает брак",
        "ok", f"Из последних {len(day)} роликов пропустил {ok_n}, остановил {len(day) - ok_n}.")
    with_cap = sum(bool(j(f"data/plans/{(i.get('video_asset') or '')[4:-4]}.json", {}).get("caption")) for i in q if i.get("status") in ("ready", "approved"))
    add("captions", "Автор подписей", "Пишет подпись, хэштеги и обложку к каждому ролику",
        "ok", f"Подписи готовы у {with_cap} роликов в очереди.")
    pub = [ts(i.get("published_at")) for i in q if i.get("published_at")]
    lastpub = max([p for p in pub if p] + [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
    key = bool(os.environ.get("COMPOSIO_API_KEY"))
    add("publisher", "Публикатор", "Выпускает 6 роликов в день: 06:30, 09:00, 12:00, 15:00, 18:00, 21:00",
        "err" if not key else ("ok" if lastpub and NOW - lastpub < timedelta(hours=11) else "warn"),
        ("Не может публиковать: нет ключа Instagram (COMPOSIO_API_KEY). " if not key else "") + f"Последний ролик вышел {ago(lastpub)}.", lastpub)
    an = j("data/analyst.json", {})
    add("analyst", "Аналитик просмотров", "Каждый день собирает просмотры, лайки и сохранения всех роликов",
        "err" if not key else ("ok" if an.get("ok") else "warn"),
        "Ждёт ключ Instagram, без него не видит цифры." if not key else (an.get("line") or "Ещё не собирал цифры."), ts(an.get("at")))
    add("strategist", "Стратег", "По просмотрам решает, каких роликов делать больше",
        "ok" if plan.get("prefer") else "wait", plan.get("note", ""), ts(plan.get("at")))
    dr = j("data/doctor.json", {})
    add("doctor", "Техпомощник", "Каждый час ищет неполадки, чинит сам и пишет вам о том, что не может",
        "warn" if dr.get("sig") else "ok", ("Нашёл неполадку: " + dr["sig"].split("|")[0]) if dr.get("sig") else "Всё работает.", NOW)
    add("reporter", "Отчётчик", "Раз в неделю пишет короткий отчёт: что вышло и что лучше смотрят",
        "ok" if rep.get("at") else "wait", rep.get("text") or "Первый отчёт будет в понедельник.", ts(rep.get("at")))
    out = {"updated": NOW.isoformat(timespec="seconds"), "agents": A,
           "today": {"published": sum(bool(p and p.date() == NOW.date()) for p in pub), "plan": 6}}
    json.dump(out, open("data/agents.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return out


def main():
    q = j("data/queue.json", [])
    st = j("data/state.json", {})
    plan = strategist(q, st)
    json.dump(st, open("data/state.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    rep = reporter(q)
    o = office(q, st, plan, rep)
    for a in o["agents"]:
        print(f"{a['state']:5} {a['name']}: {a['line']}")


if __name__ == "__main__":
    main()
