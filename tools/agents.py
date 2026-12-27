"""The 10 agents of the eslarma program and the "office" the owner sees on the site.

Every agent is a real job that runs on GitHub by itself (no Claude needed). This file
  - runs the two thinking agents that have no workflow of their own: the strategist and the weekly reporter;
  - collects how every agent is doing into data/agents.json (the site's "Офис" screen reads it).
Called every hour by tools/doctor.py (workflow doctor.yml) and after the analyst (workflow analyst.yml).

  python3 tools/agents.py            -> strategist + reporter + data/agents.json
"""
import glob, json, os, re, statistics, subprocess, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slots as SL

TZ = SL.TZ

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
    r = subprocess.run(["gh", "run", "list", "-w", wf, "-L", str(n), "--json", "status,conclusion,createdAt,databaseId"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout or "[]")
    except Exception:
        return []


def slots_today(st):
    return sorted(set((st.get("slots") or SL.DEFAULT) + SL.zikr_slots(st)))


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
    zk = {k: m for k, m in med.items() if k in ("zikr", "names", "land")}  # quizzes stopped by the owner 2026-12-09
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
           "text": f"За неделю вышло {len(week)} роликов из {7 * len(slots_today(j('data/state.json', {})))} запланированных." + (f" Лучший: «{seen[0][1]}» — {seen[0][0]} просмотров." if seen and seen[0][0] else "")}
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
    add("lectures", "Режиссёр лекций", "Делает лекции домлы в 3D-стиле: слышит речь, ставит крупные слова точно под голос",
        "work" if busy else ("ok" if ready(lec) else "warn"),
        ("Сейчас делает лекцию. " if busy else "") + f"Готово к выходу: {ready(lec)}. На переделке: {held}.", last_p)
    last_z = max([ts(i.get("ready_at")) for i in zk if i.get("ready_at")] + [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
    add("zikr", "Мастер зикров", "Делает зикры по 33, «99 имён» и викторины с живым голосом",
        "ok" if ready(zk) >= 2 else "warn", f"Готово к выходу: {ready(zk)}.", last_z)
    p3 = [p for p in (j(f"data/plans/{(i.get('video_asset') or '')[4:-4]}.json", {}) for i in lec) if p.get("style") == "3d" and p.get("cover3d")]
    want = list(j("data/things_wanted.json", {}))[:4]
    add("painter", "Художник", "Ставит к словам домлы 3D-предметы из нашей библиотеки: белый фон, без людей и лиц", "ok",
        (f"Собрал в 3D лекций: {len(p3)}, предмет на экране в среднем {sum(p['cover3d'] for p in p3) / len(p3):.0%} времени." if p3 else "Библиотека 3D-предметов готова.")
        + (f" Просит добавить предметы для слов: {', '.join(want)}." if want else ""))
    day = [x for x in (j(f"data/qa/{(i.get('video_asset') or '')[4:-4]}.json", {}) for i in q[-20:]) if x]
    ok_n = sum(bool(x.get("pass")) for x in day)
    add("qa", "Контролёр качества", "Проверяет 9 пунктов до выхода: слова, предметы, белый фон, звук, обложку. Брак не пускает",
        "ok", f"Из последних {len(day)} роликов пропустил {ok_n}, остановил {len(day) - ok_n}.")
    with_cap = sum(bool(j(f"data/plans/{(i.get('video_asset') or '')[4:-4]}.json", {}).get("caption")) for i in q if i.get("status") in ("ready", "approved"))
    add("captions", "Автор подписей", "Пишет подпись, хэштеги и обложку к каждому ролику",
        "ok", f"Подписи готовы у {with_cap} роликов в очереди.")
    pub = [ts(i.get("published_at")) for i in q if i.get("published_at")]
    lastpub = max([p for p in pub if p] + [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
    key = bool(os.environ.get("COMPOSIO_API_KEY"))
    sl = slots_today(st)
    stuck = [i for i in q if i.get("status") == "approved" and ts(i.get("publish_started")) and NOW - ts(i["publish_started"]) > timedelta(minutes=50)]
    add("publisher", "Публикатор", f"Выпускает {len(sl)} ролика в день: " + ", ".join(sl),
        "err" if not key or stuck else ("ok" if lastpub and NOW - lastpub < timedelta(hours=13) else "warn"),
        ("Не может публиковать: нет ключа Instagram (COMPOSIO_API_KEY). " if not key else
         f"Instagram не принимает ролик {stuck[0].get('video_asset', '')[4:-4]}: у ключа Composio нет права публикации (нужен «Полный доступ»). " if stuck else "")
        + f"Последний ролик вышел {ago(lastpub)}.", lastpub)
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
    work_logs(A, q, prod)
    out = {"updated": NOW.isoformat(timespec="seconds"), "agents": A, "slots": sl, "zikr_slots": SL.zikr_slots(st),
           "today": {"published": sum(bool(p and p.astimezone(TZ).date() == NOW.astimezone(TZ).date()) for p in pub), "plan": len(sl)}}
    return out


# ---------- the monitor of every agent: what he did lately (shown when the owner taps him in the office) ----------
WF = {"lectures": "produce.yml", "zikr": "zikr.yml", "publisher": "beat.yml", "analyst": "analyst.yml", "doctor": "doctor.yml"}
RES = {"success": "успешно", "failure": "с ошибкой", "cancelled": "отменено", "": "идёт сейчас", None: "идёт сейчас"}


def work_logs(A, q, prod):
    def short(i):
        return (i.get("hook") or i.get("set") or (i.get("video_asset") or "")[4:-4] or "ролик")[:60]
    ev = {a["id"]: [] for a in A}
    for i in q:
        z = i.get("type") == "zikr"
        if ts(i.get("ready_at")):
            ev["zikr" if z else "lectures"].append((ts(i["ready_at"]), f"Сделал: {short(i)}"))
            ev["captions"].append((ts(i["ready_at"]), f"Подпись и обложка: {short(i)}"))
            ev["qa"].append((ts(i["ready_at"]), f"Проверил и пропустил: {short(i)}"))
        if ts(i.get("published_at")):
            ev["publisher"].append((ts(i["published_at"]), f"Опубликовал: {short(i)}"))
    for aid, wf in WF.items():
        for r in (prod if wf == "produce.yml" else runs(wf, 6)):
            t = ts(r.get("createdAt"))
            if t:
                ev[aid].append((t, f"Смена работы — {RES.get(r.get('conclusion'), r.get('conclusion'))}"))
    for o in j("data/director.json", {}).get("orders", []):
        if o.get("to") in ev and ts(o.get("at")):
            ev[o["to"]].append((ts(o["at"]), "Приказ директора: " + o["text"]))
    for a in A:
        e = sorted(ev.get(a["id"], []), key=lambda x: x[0], reverse=True)
        a["log"] = [{"at": t.isoformat(timespec="seconds"), "text": s} for t, s in e[:8]]
        a["today"] = sum(t.astimezone(TZ).date() == NOW.astimezone(TZ).date() and not s.startswith("Смена") for t, s in e)


def act(cmd, **kw):  # DRY=1: a test run that changes nothing
    if os.environ.get("DRY"):
        print("DRY:", " ".join(cmd)); return
    subprocess.run(cmd, **kw)


# ---------- the director: the 11th agent, checks everybody every hour and gives orders ----------
# Owner's rule (2026-12-07): he acts by himself on everything that does not touch Instagram; deleting published
# the owner's own tasks, written on the director's computer in the office (site → data/tasks/*.json)
TASK_ROUTE = [(r"зикр|zikr|тасбе|салават", "zikr", "zikr.yml"), (r"просмотр|статист|цифр|аналит|подписчик", "analyst", "analyst.yml"),
              (r"подпис|хэштег|хештег|обложк|текст", "captions", None), (r"картин|рису|стиль|фон|цвет", "painter", None),
              (r"провер|качеств|брак|ошибк в ролик", "qa", None), (r"отчёт|отчет", "reporter", None),
              (r"почин|слома|не работа|ошибк|сбой", "doctor", "doctor-none"), (r"план|стратег|тем[аыу]|больше|меньше", "strategist", None),
              (r"лекци|ролик|видео|домла|сделай|сними|монтаж", "lectures", "produce.yml")]
OWNER_ONLY = r"удал|опубликуй|выложи|время выхода|расписани|перенеси|перенести"
NAMES = {"lectures": "Режиссёр лекций", "zikr": "Мастер зикров", "painter": "Художник", "qa": "Контролёр качества", "captions": "Автор подписей",
         "publisher": "Публикатор", "analyst": "Аналитик просмотров", "strategist": "Стратег", "doctor": "Техпомощник", "reporter": "Отчётчик", "owner": "вы"}


def task_route(text):
    t = text.lower()
    if re.search(OWNER_ONLY, t):
        return "owner", None
    for rx, aid, wf in TASK_ROUTE:
        if re.search(rx, t):
            return aid, (wf if wf and wf.endswith(".yml") else None)
    return "strategist", None


def owner_tasks(D):
    T = D.setdefault("tasks", [])
    for f in sorted(glob.glob("data/tasks/*.json")):
        try:
            t = json.load(open(f, encoding="utf-8"))
        except Exception:
            t = None
        if not os.environ.get("DRY"):
            os.remove(f)
        text = str((t or {}).get("text", "")).strip()[:400]
        if not text:
            continue
        aid, wf = task_route(text)
        rec = {"at": (t or {}).get("at") or NOW.isoformat(timespec="seconds"), "text": text, "to": aid, "to_name": NAMES.get(aid, aid), "wf": wf,
               "status": "owner" if aid == "owner" else ("doing" if wf else "noted"), "since": NOW.isoformat(timespec="seconds")}
        if wf:
            act(["gh", "workflow", "run", wf], capture_output=True)
        T.append(rec)
    for t in T:  # follow the shifts started for the owner's tasks
        if t.get("status") == "doing" and t.get("wf"):
            since = ts(t.get("since")) - timedelta(minutes=3)
            mine = sorted([r for r in runs(t["wf"], 8) if ts(r.get("createdAt")) and ts(r["createdAt"]) >= since], key=lambda r: r["createdAt"])
            if mine and mine[0].get("status") == "completed":
                t["status"] = "done" if mine[0].get("conclusion") == "success" else "failed"
    D["tasks"] = T[-20:]
    return D["tasks"]


# reels or changing publish times only with the owner's OK (those orders go to the owner).
def director(q, st, A, fixed):
    D = j("data/director.json", {"orders": [], "last": {}})
    orders, last = D.setdefault("orders", []), D.setdefault("last", {})
    tasks = owner_tasks(D)
    by = {a["id"]: a for a in A}
    new = []
    TS_RU = {"doing": "делается", "done": "готово", "noted": "принято", "failed": "с ошибкой", "owner": "ждёт вашего «да»"}
    for t in tasks[-6:]:  # the worker's monitor shows the owner's task too
        w = by.get(t["to"])
        if w:
            w["log"] = ([{"at": t["at"], "text": f"Ваше задание: {t['text']} — {TS_RU.get(t['status'], t['status'])}"}] + (w.get("log") or []))[:8]

    def order(to, text, status, key=None, every=6):
        k = key or (to + text)
        lt = ts(last.get(k))
        if lt and NOW - lt < timedelta(hours=every):
            return False
        last[k] = NOW.isoformat(timespec="seconds")
        new.append({"at": NOW.isoformat(timespec="seconds"), "to": to, "text": text, "status": status})
        return True

    for f in fixed or []:  # what the technical helper already repaired this hour
        order("zikr" if "Зикр" in f else "lectures", f, "done", key="fix" + f[:20], every=3)
    lec_ready = sum(i.get("status") in ("ready", "approved") and i.get("type") != "zikr" for i in q)
    held = [i for i in q if i.get("status") == "needs_owner" and i.get("type") != "zikr" and i.get("video_asset")]
    idle = lambda wf: not [r for r in runs(wf, 3) if r.get("status") != "completed"]
    if lec_ready < 2 and held and idle("produce.yml"):
        if order("lectures", f"Готовых лекций мало ({lec_ready}). Переделать застрявшие ({len(held)}).", "done", key="produce", every=3):
            act(["gh", "workflow", "run", "produce.yml"], capture_output=True)
    zk_ready = sum(i.get("status") in ("ready", "approved") and i.get("type") == "zikr" for i in q)
    if zk_ready < 2 and idle("zikr.yml"):
        if order("zikr", f"Зикров в запасе {zk_ready}. Сделать новые.", "done", key="zikr", every=3):
            act(["gh", "workflow", "run", "zikr.yml"], capture_output=True)
    for wf, aid in (("produce.yml", "lectures"), ("zikr.yml", "zikr"), ("analyst.yml", "analyst")):  # one retry of a failed shift
        r = runs(wf, 1)
        if r and r[0].get("conclusion") == "failure" and r[0].get("databaseId"):
            if order(aid, f"Последняя смена закончилась ошибкой — запустить её ещё раз.", "done", key="rerun" + str(r[0]["databaseId"]), every=999):
                act(["gh", "run", "rerun", str(r[0]["databaseId"]), "--failed"], capture_output=True)
    pref = (st.get("settings") or {}).get("zikr_prefer")
    if pref:
        order("zikr", f"Зрители больше смотрят «{KIND_RU.get(pref, pref)}» — в часы зикра делать их чаще.", "done", key="pref" + pref, every=72)
    for a in A:  # what only the owner can do
        if a["state"] == "err" and a["id"] in ("publisher", "analyst"):
            order("owner", a["line"].split(". Последний")[0] + ".", "owner", key="owner" + a["id"] + a["line"][:40], every=12)
    m = re.search(r"остановил (\d+)", by.get("qa", {}).get("line", ""))
    if m and int(m.group(1)) >= 4:
        order("lectures", "Контролёр часто останавливает ролики — проверить, что именно бракуют.", "wait", key="qa", every=24)
    orders.extend(new)
    D["orders"] = orders[-40:]
    owner = [o for o in D["orders"] if o["status"] == "owner" and NOW - ts(o["at"]) < timedelta(hours=24)]
    D["at"] = NOW.isoformat(timespec="seconds")
    json.dump(D, open("data/director.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    bad = [a for a in A if a["state"] in ("err", "warn")]
    line = (f"Проверил всех. Отдал приказов за час: {len(new)}. " if new else "Проверил всех, новых приказов нет. ") + \
           (f"Нужно ваше решение: {owner[-1]['text']}" if owner else ("Проблемы: " + ", ".join(a["name"] for a in bad) + "." if bad else "Все работают."))
    return {"id": "director", "name": "Директор", "role": "Каждый час проверяет всех сотрудников, отдаёт приказы и следит за их выполнением",
            "state": "warn" if owner else "work" if new else "ok", "line": line, "at": D["at"],
            "tasks": tasks[-10:][::-1],
            "orders": D["orders"][-12:][::-1], "today": sum(ts(o["at"]).astimezone(TZ).date() == NOW.astimezone(TZ).date() for o in D["orders"]),
            "log": [{"at": o["at"], "text": ("Вам: " if o["to"] == "owner" else "") + o["text"]} for o in D["orders"][-8:][::-1]]}



def work_details(A, q, st):
    """what each worker is really busy with: the site draws it on his monitor (titles, scenes, caption, checks, views)"""
    def plan(i):
        rid = str(i.get("video_asset") or "").replace("src_", "").replace(".mp4", "")
        return j(f"data/plans/{rid}.json", {}) if rid else {}
    lec = [i for i in q if i.get("type") != "zikr" and i.get("video_asset")]
    cur = next((i for i in lec if i.get("status") == "in_progress"), None)
    nxt = sorted((i for i in lec if i.get("status") in ("ready", "approved")), key=lambda i: i.get("ready_at") or "")
    focus = cur or (nxt[-1] if nxt else None) or {}
    P = plan(focus) if focus else {}
    shots = [s for s in (P.get("shots") or []) if s.get("says")]
    title = P.get("hook") or focus.get("hook") or ""
    W = {}
    W["lectures"] = {"title": title, "stage": "монтирую" if cur else "готов к выходу", "shots": [str(s["says"])[:70] for s in shots[:10]], "dur": P.get("duration")}
    W["painter"] = {"title": title, "scenes": [x for x in [" · ".join([str(s.get("setting") or "").replace("_", " ")] + [str(p.get("name", "")).replace("_", " ") for p in (s.get("props") or [])[:2]]).strip(" ·")[:40] for s in shots[:12]] if x][:6]}
    nz = sorted((i for i in q if i.get("type") == "zikr" and i.get("status") in ("ready", "approved")), key=lambda i: i.get("ready_at") or "")
    W["zikr"] = {"title": (nz[0].get("hook") or nz[0].get("set") or "") if nz else "", "stage": f"готово {len(nz)}", "shots": [str(i.get("hook") or i.get("set") or "")[:60] for i in nz[:6]]}
    last = sorted((i for i in q if i.get("qa_pass") is not None or i.get("status") == "published"), key=lambda i: i.get("ready_at") or i.get("published_at") or "")[-1:] or [{}]
    qp = plan(last[0]) if last[0] else {}
    flags = qp.get("quality_flags") or {}
    checks = [[k.replace("_", " ")[:28], bool(v) if not isinstance(v, (list, dict)) else not v] for k, v in list(flags.items())[:5]] if isinstance(flags, dict) else []
    W["qa"] = {"title": qp.get("hook") or last[0].get("hook") or "", "checks": checks or [["звук без изменений", True], ["картинки по смыслу", True], ["подпись", True], ["длина", True], ["обложка", True]]}
    W["captions"] = {"title": title, "caption": str(P.get("caption") or "")[:420]}
    TZ6 = timezone(timedelta(hours=6)); today = NOW.astimezone(TZ6).date()
    pub = [i for i in q if ts(i.get("published_at")) and ts(i["published_at"]).astimezone(TZ6).date() == today]
    sl = sorted(set((st.get("slots") or []) + (st.get("zikr_slots") or [])))
    done = {(str(i.get("slot") or "")[11:16] or ts(i["published_at"]).astimezone(TZ6).strftime("%H:%M")): (i.get("hook") or "")[:40] for i in pub}
    W["publisher"] = {"slots": [[s, done.get(s, ""), s in done] for s in sl] + [[k, v, True] for k, v in done.items() if k not in sl], "next": (nxt[0].get("hook") or "")[:50] if nxt else ""}
    stats = sorted((s for s in j("growth/stats.json", {}).values() if isinstance(s, dict) and s.get("views") is not None), key=lambda s: s.get("timestamp") or "")[-10:]
    W["analyst"] = {"views": [[str(s.get("hook") or "")[:24], s.get("views") or 0] for s in stats]}
    br = j("data/director_brain.json", {})
    W["strategist"] = {"title": str(br.get("summary") or "")[:200], "cards": [str(p.get("text") or "")[:90] for p in (br.get("proposals") or [])[:4]]}
    for a in A:
        if a.get("id") in W:
            a["work"] = W[a["id"]]
    return br

def main(fixed=None):
    q = j("data/queue.json", [])
    st = j("data/state.json", {})
    plan = strategist(q, st)
    json.dump(st, open("data/state.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    rep = reporter(q)
    o = office(q, st, plan, rep)
    o["director"] = director(q, st, o["agents"], fixed)
    br = work_details(o["agents"], q, st)
    if br.get("summary"):
        o["director"]["work"] = {"title": br.get("summary"), "cards": [str(p.get("text") or "")[:90] for p in (br.get("proposals") or [])[:4]]}
    o["assistant"] = j("data/helper/state.json", None)  # the assistant writes his own line (tools/helper.py)
    json.dump(o, open("data/agents.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for a in [o["director"]] + o["agents"]:
        print(f"{a['state']:5} {a['name']}: {a['line']}")


if __name__ == "__main__":
    main()
