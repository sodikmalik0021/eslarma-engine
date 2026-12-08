"""Director's brain: after every reel has had time to collect views (and once a day) he studies the numbers
and writes concrete proposals: when to post, which topics / hooks / formats to make more, what to change in the design.
He also answers the owner's tasks from the site. Free: the thinking model is GitHub Models (GITHUB_TOKEN, permission
models: read); without it he still writes the number-based findings.

  python3 tools/director_brain.py      (run from analyst.yml, data/ and growth/ are the private repo)
Writes: data/director_brain.json (the full analysis for the site), new orders/answers in data/director.json,
        the accepted notes into growth/learned.json -> prompt_notes (the reel planner reads them).
"""
import json, os, re, statistics, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=6))
NOW = datetime.now(timezone.utc)
MODEL = os.environ.get("BRAIN_MODEL", "openai/gpt-4.1-mini")


def j(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def ts(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00").replace("+0000", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def kind(i):
    s = str(i.get("set") or "")
    if i.get("type") != "zikr":
        return "лекция"
    return "99 имён" if s.startswith("names") else "викторина" if s.startswith("quiz") else "Земля оживает" if s.startswith("land") else "зикр"


def rows():
    """one row per published reel that has numbers"""
    q, stats = j("data/queue.json", []), j("growth/stats.json", {})
    by_link = {i.get("permalink"): i for i in q if i.get("permalink")}
    out = []
    for s in stats.values():
        if not isinstance(s, dict) or s.get("views") is None:
            continue
        t = ts(s.get("timestamp"))
        if not t or NOW - t < timedelta(hours=20):  # too fresh: the numbers are still growing
            continue
        i = by_link.get(s.get("permalink"), {})
        v = s.get("views") or 0
        out.append({"hook": (i.get("hook") or s.get("hook") or "")[:90], "kind": kind(i) if i else "?", "topic": i.get("topic") or "",
                    "hour": t.astimezone(TZ).hour, "day": t.astimezone(TZ).strftime("%a"), "date": t.astimezone(TZ).strftime("%d.%m"),
                    "views": v, "reach": s.get("reach") or 0, "watch": s.get("avg_watch") or 0,
                    "shares": s.get("shares") or 0, "saved": s.get("saved") or 0, "likes": s.get("likes") or 0,
                    "eng": round(100 * ((s.get("shares") or 0) + (s.get("saved") or 0) + (s.get("likes") or 0)) / v, 1) if v else 0,
                    "link": s.get("permalink")})
    return sorted(out, key=lambda r: r["date"])


def groups(R, key, min_n=2):
    g = {}
    for r in R:
        g.setdefault(r[key], []).append(r["views"])
    return sorted(((k, int(statistics.median(v)), len(v)) for k, v in g.items() if len(v) >= min_n), key=lambda x: -x[1])


def facts(R):
    if not R:
        return {"n": 0}
    hours = groups(R, "hour")
    kinds = groups([r for r in R if r["kind"] != "?"], "kind", 1)
    last7 = [r["views"] for r in R[-7:]]
    prev7 = [r["views"] for r in R[-14:-7]]
    best = sorted(R, key=lambda r: -r["views"])[:5]
    worst = sorted(R, key=lambda r: r["views"])[:5]
    return {"n": len(R), "median_views": int(statistics.median(r["views"] for r in R)),
            "median_watch_s": round(statistics.median(r["watch"] for r in R), 1),
            "by_hour": [{"hour": f"{h:02d}:00", "median_views": m, "reels": n} for h, m, n in hours],
            "by_kind": [{"kind": k, "median_views": m, "reels": n} for k, m, n in kinds],
            "trend": {"last7": int(statistics.median(last7)) if last7 else 0, "prev7": int(statistics.median(prev7)) if prev7 else 0},
            "best": best, "worst": worst}


def ask_model(F, comp, settings, tasks):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return None
    prompt = (
        "Ты директор Instagram-аккаунта @eslarma.uz (исламские ролики на узбекском по лекциям Абдуллоха домлы: "
        "анимированные лекции и короткие зикр-ролики). Цель: рост просмотров, досмотров, репостов и подписчиков. "
        "Ниже точные цифры по опубликованным роликам (время Бишкек). Сделай выводы ТОЛЬКО из этих цифр, без выдумок; "
        "если данных мало, так и скажи.\n\n"
        f"ЦИФРЫ: {json.dumps(F, ensure_ascii=False)}\n\nКОНКУРЕНТЫ: {json.dumps(comp, ensure_ascii=False)[:2500]}\n\n"
        f"ТЕКУЩИЕ НАСТРОЙКИ: время публикаций {settings.get('slots')}, зикр {settings.get('zikr_slots')}, стиль {settings.get('settings')}\n\n"
        f"ЗАДАНИЯ ВЛАДЕЛЬЦА БЕЗ ОТВЕТА: {json.dumps(tasks, ensure_ascii=False)}\n\n"
        "Ответь строго JSON без пояснений вокруг: {\"summary\": \"2-3 предложения по-русски: что работает, что нет\", "
        "\"proposals\": [{\"area\": \"время|тема|хук|формат|дизайн|подпись\", \"text\": \"конкретное действие по-русски\", \"why\": \"на каких цифрах основано\"}], "
        "\"planner_notes\": [\"до 4 коротких указаний по-английски для автора следующих роликов (хук, тема, первые 3 секунды, подпись)\"], "
        "\"best_slots\": [\"HH:MM\"], \"answers\": [{\"task\": \"текст задания\", \"answer\": \"ответ по-русски\"}]}. "
        "proposals: 3-6 штук, только то, что подтверждают цифры. best_slots: 2-4 времени, лучшие по цифрам (если данных мало, оставь текущие).")
    msgs = [{"role": "user", "content": prompt}]
    ways = [("https://models.github.ai/inference/chat/completions", lambda: tok, MODEL)]
    if os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"):  # backup: the owner's Gemini key behind the Supabase relay (same as the assistant)
        ways.append(("https://akwwwlifaohkrtdnrekc.supabase.co/functions/v1/eslarma-brain", oidc, "gemini-auto"))
    for url, key, model in ways:
        try:
            req = urllib.request.Request(url, data=json.dumps({"model": model, "messages": msgs, "temperature": 0.3}).encode(),
                                         headers={"Authorization": "Bearer " + key(), "Content-Type": "application/json", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=150) as r:
                raw = r.read().decode(errors="replace")
            txt = json.loads(raw)["choices"][0]["message"]["content"]
            m = re.search(r"\{.*\}", txt, re.S)
            if m:
                print("model:", model); return json.loads(m.group(0))
        except urllib.error.HTTPError as e:
            print("model", model, e.code, e.read()[:200])
        except Exception as e:
            print("model", model, str(e)[:200], (locals().get("raw") or "")[:200])
    return None


def oidc():
    u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=eslarma-brain"
    r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(r, timeout=30) as f:
        return json.loads(f.read())["value"]


def plain(F, settings):
    """the number-based findings, used when the model is not available"""
    P = []
    if F.get("by_hour"):
        h = F["by_hour"][0]
        P.append({"area": "время", "text": f"Лучшее время по просмотрам — {h['hour']} (медиана {h['median_views']} просмотров, роликов {h['reels']}).", "why": "просмотры по часу выхода"})
    if len(F.get("by_kind", [])) >= 2:
        k, w = F["by_kind"][0], F["by_kind"][-1]
        P.append({"area": "формат", "text": f"Больше всего смотрят «{k['kind']}» ({k['median_views']}), меньше всего «{w['kind']}» ({w['median_views']}).", "why": "медиана просмотров по виду ролика"})
    t = F.get("trend", {})
    if t.get("prev7"):
        ch = round(100 * (t["last7"] - t["prev7"]) / t["prev7"])
        P.append({"area": "тема", "text": f"Последние 7 роликов: медиана {t['last7']} просмотров ({'+' if ch >= 0 else ''}{ch}% к прошлым 7).", "why": "сравнение недель"})
    return {"summary": f"Разобрал {F.get('n', 0)} роликов. Медиана {F.get('median_views', 0)} просмотров, досмотр {F.get('median_watch_s', 0)} с.", "proposals": P, "planner_notes": [], "best_slots": [], "answers": []}


def main():
    R = rows()
    F = facts(R)
    st = j("data/state.json", {})
    D = j("data/director.json", {"orders": [], "last": {}})
    old = j("data/director_brain.json", {})
    # think again only when new reels have numbers, or once a day, or when the owner asked something
    open_tasks = [t["text"] for t in D.get("tasks", []) if t.get("status") in ("failed", "noted", "owner") and not t.get("answered")][-3:]
    seen_n, last = old.get("n", -1), ts(old.get("at"))
    if F.get("n") == seen_n and last and NOW - last < timedelta(hours=20) and not open_tasks:
        print("director brain: nothing new"); return
    comp = {"links": j("growth/competitors.json", {}).get("analysis") or j("data/competitor_links.json", [])}
    A = ask_model(F, comp, st, open_tasks) or plain(F, st)
    A["at"], A["n"], A["facts"] = NOW.isoformat(timespec="seconds"), F.get("n", 0), {k: v for k, v in F.items() if k not in ("best", "worst")}
    A["best"], A["worst"] = [{k: r[k] for k in ("hook", "kind", "date", "hour", "views", "watch", "shares")} for r in F.get("best", [])], \
                            [{k: r[k] for k in ("hook", "kind", "date", "hour", "views", "watch", "shares")} for r in F.get("worst", [])]
    json.dump(A, open("data/director_brain.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # the director's monitor: his findings become orders; answers go to the owner
    now = NOW.isoformat(timespec="seconds")
    orders = D.setdefault("orders", [])
    orders.append({"at": now, "to": "strategist", "text": "Разбор: " + str(A.get("summary", ""))[:300], "status": "done"})
    to = {"время": "owner", "тема": "lectures", "хук": "captions", "подпись": "captions", "формат": "lectures", "дизайн": "painter"}
    for p in (A.get("proposals") or [])[:6]:
        orders.append({"at": now, "to": to.get(str(p.get("area")), "lectures"), "text": str(p.get("text", ""))[:300], "status": "owner" if to.get(str(p.get("area"))) == "owner" else "done"})
    for a in (A.get("answers") or [])[:3]:
        orders.append({"at": now, "to": "owner", "text": f"Ответ на «{str(a.get('task',''))[:60]}»: {str(a.get('answer',''))[:300]}", "status": "done"})
    for t in D.get("tasks", []):
        if t.get("text") in open_tasks and A.get("answers"):
            t["answered"] = now
    D["orders"] = orders[-40:]
    json.dump(D, open("data/director.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # what the planner of the next reels must follow (hook, topic, first seconds, caption)
    notes = [str(x)[:200] for x in (A.get("planner_notes") or []) if x][:4]
    if notes:
        L = j("growth/learned.json", {})
        L["director_notes"] = notes
        L["prompt_notes"] = [n for n in (L.get("prompt_notes") or []) if n not in (old.get("planner_notes") or [])][:6] + notes
        L["updated"] = now
        json.dump(L, open("growth/learned.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("director brain:", A.get("summary"))
    for p in A.get("proposals") or []:
        print(" -", p.get("area"), p.get("text"))


if __name__ == "__main__":
    main()
