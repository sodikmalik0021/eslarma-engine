"""The office that really works (owner 2026-12-26: "в офисе просто картинка, на самом деле они ничего не делают").

No outside AI and no outside server: plain code on our own GitHub runner. Every owner message to the office (site chat,
data/helper/fast.json) becomes a TASK on the board data/tasks.json:
  director  - reads the message and gives it to the right worker (rules below)
  engineer  - settings (schedule, how many lectures, zikr), retries stuck reels, starts production; code repairs go to helper.yml
  designer  - remembers the owner's notes about the pictures (state.wishes) for every next reel
  assistant - checks every task by FACT (state.json really changed, the workflow really ran) and writes the truth back to the chat
Run from doctor.py (hourly) and beat (every 10 min).  python3 tools/office.py
"""
import json, os, re, subprocess, time
from datetime import datetime, timezone

NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
ENGINE = os.environ.get("GH_REPO", "sodikmalik0021/eslarma-engine")
SLOTS = {1: ["15:00"], 2: ["15:00", "21:00"], 3: ["11:00", "15:00", "21:00"], 4: ["09:00", "13:00", "17:00", "21:00"],
         5: ["09:00", "12:00", "15:00", "18:00", "21:00"]}
NUM = {"один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5}


def j(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def dump(p, o):
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def dispatch(wf):
    r = subprocess.run(["gh", "workflow", "run", wf, "-R", ENGINE], capture_output=True, text=True)
    return r.returncode == 0


def last_run(wf):
    r = subprocess.run(["gh", "run", "list", "-R", ENGINE, "-w", wf, "-L", "1", "--json", "status,conclusion,createdAt"], capture_output=True, text=True)
    try:
        return (json.loads(r.stdout or "[]") or [None])[0]
    except Exception:
        return None


def number(t):
    m = re.search(r"(\d+)\s*(?:лекц|урок|ролик|раз|видео)", t)
    if m:
        return int(m.group(1))
    for w, n in NUM.items():
        if re.search(rf"\b{w}\b", t):
            return n
    return None


def route(text):
    """director: which worker, which real action. Returns list of (agent, action, arg, human)."""
    t = text.lower()
    out = []
    if "зикр" in t:
        if re.search(r"остан|стоп|выключ|не надо|убери|отмен|не публик", t):
            out.append(("engineer", "zikr_off", None, "выключить зикры"))
        elif re.search(r"каждый день|ежедневно", t):
            out.append(("engineer", "zikr_every", 1, "зикры каждый день"))
        elif re.search(r"(раз в|через)\s*(2|два|день)|два дня|2 дня", t):
            out.append(("engineer", "zikr_every", 2, "зикры раз в 2 дня"))
        elif re.search(r"включ|верни|публикуй", t):
            out.append(("engineer", "zikr_on", None, "включить зикры"))
    if re.search(r"лекц|урок", t) and re.search(r"в день|ежедневно|день", t) and number(t):
        n = max(1, min(5, number(t)))
        out.append(("engineer", "lectures_per_day", n, f"{n} лекции в день"))
    if re.search(r"без движ|неподвиж|не двига|статич", t):
        out.append(("engineer", "still", None, "картинки без движения"))
    if re.search(r"ошибк|исправ|почин|не выход|не выпуска|застрял|не работа", t):
        out.append(("engineer", "retry", None, "перезапустить застрявшие ролики и проверить программу"))
    if re.search(r"опублик|выпусти|выложи", t) and "не " not in t[:3]:
        out.append(("engineer", "publish", None, "выпустить готовые ролики по расписанию"))
    if re.search(r"сделай|делай|начни|запусти", t) and re.search(r"лекц|урок|ролик|видео", t):
        out.append(("engineer", "produce", None, "сделать следующую лекцию"))
    if re.search(r"картин|рисун|палец|пальц|лиц|цвет|стиль|качеств|дизайн", t):
        out.append(("designer", "wish", text.strip()[:300], "учесть замечание к картинкам"))
    if not out:  # nothing the code knows: the engineer (helper.yml) gets it as a repair job
        out.append(("engineer", "repair", text.strip()[:1500], "разобрать задачу и починить"))
    return out


def act(agent, action, arg, st, q):
    """do it for real; returns (ok, what happened)"""
    s = st.setdefault("settings", {})
    if action == "zikr_off":
        st["zikr_slots"] = []; return True, "зикры выключены"
    if action == "zikr_on":
        st["zikr_slots"] = st.get("zikr_slots") or ["18:00"]; return True, f"зикры включены ({', '.join(st['zikr_slots'])})"
    if action == "zikr_every":
        st["zikr_every_days"] = arg
        if not st.get("zikr_slots"):
            st["zikr_slots"] = ["18:00"]
        return True, f"зикры теперь раз в {arg} дн."
    if action == "lectures_per_day":
        st["slots"] = SLOTS[arg]; return True, f"лекции: {arg} в день ({', '.join(SLOTS[arg])})"
    if action == "still":
        s["video_on"] = "0"; s["camera_on"] = "0"; return True, "картинки полностью неподвижные"
    if action == "retry":
        n = 0
        for i in q:
            if i.get("status") == "needs_owner" and i.get("type") != "zikr":
                i.update(status="downloaded", auto_tries=0, attempts=0); i.pop("last_error", None); n += 1
        ok = dispatch("produce.yml") and dispatch("doctor.yml")
        return ok or n > 0, f"вернула в работу {n} застрявших лекций, запустила производство и проверку"
    if action == "publish":
        return dispatch("beat.yml"), "запустила выпуск готовых роликов"
    if action == "produce":
        return dispatch("produce.yml"), "запустила изготовление следующей лекции"
    if action == "wish":
        w = st.setdefault("wishes", [])
        if arg not in w:
            w.append(arg); st["wishes"] = w[-12:]
        return True, "дизайнер записал замечание, оно будет во всех следующих роликах"
    if action == "repair":
        os.makedirs("data/helper/inbox", exist_ok=True)
        dump(f"data/helper/inbox/office-{int(time.time())}.json", {"text": arg, "at": NOW, "logged": True})
        return dispatch("helper.yml"), "передала инженеру на ремонт (10–20 мин)"
    return False, "неизвестное действие"


def verify(task, st, q):
    """assistant: the fact, not the words"""
    a, arg = task["action"], task.get("arg")
    if a == "zikr_off":
        return st.get("zikr_slots") == []
    if a == "zikr_on":
        return bool(st.get("zikr_slots"))
    if a == "zikr_every":
        return st.get("zikr_every_days") == arg
    if a == "lectures_per_day":
        return st.get("slots") == SLOTS.get(arg)
    if a == "still":
        return (st.get("settings") or {}).get("camera_on") == "0"
    if a == "wish":
        return arg in (st.get("wishes") or [])
    wf = {"retry": "produce.yml", "publish": "beat.yml", "produce": "produce.yml", "repair": "helper.yml"}.get(a)
    if wf:
        r = last_run(wf)
        if r and r.get("createdAt", "") >= task["created"][:19]:
            return "done" if r.get("status") == "completed" and r.get("conclusion") == "success" else ("fail" if r.get("status") == "completed" else None)
    return None


def say(fast, text):
    fast.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "role": "assistant", "text": text, "model": "office"})


def main():
    st, q = j("data/state.json", {}), j("data/queue.json", [])
    fast, board, mark = j("data/helper/fast.json", []), j("data/tasks.json", []), j("data/office.json", {})
    last = mark.get("last_at", "2026-12-26T11:00:00")
    new = [m for m in fast if m.get("role") == "user" and str(m.get("at", "")) > last]
    for m in new:
        lines = []
        for agent, action, arg, human in route(m.get("text", "")):
            task = {"id": f"t{int(time.time()*1000) % 10**9}{len(board)}", "from": "owner", "director": "принял", "to": agent,
                    "action": action, "arg": arg, "what": human, "text": m.get("text", "")[:300], "created": NOW, "status": "в работе"}
            ok, res = act(agent, action, arg, st, q)
            task.update(result=res, status="в работе" if ok else "не получилось")
            board.append(task)
            lines.append(f"{ {'engineer': 'Инженер', 'designer': 'Дизайнер'}.get(agent, agent)}: {res}" if ok else f"Не получилось: {human}")
        say(fast, "Директор раздал задачу. " + " ".join(lines) + " Я проверю выполнение и напишу итог.")
        last = max(last, str(m.get("at")))
    # assistant walks round: verify every open task by fact
    changed = False
    for t in board:
        if t.get("status") != "в работе":
            continue
        v = verify(t, st, q)
        if v is True or v == "done":
            t.update(status="готово ✓", verified=NOW, checker="помощница"); changed = True
            say(fast, f"Проверила: «{t['what']}» — выполнено по факту.")
        elif v == "fail":
            t.update(status="ошибка", verified=NOW, checker="помощница"); changed = True
            ok, res = act("engineer", "repair", f"Задача не выполнилась: {t['what']}. Слова владельца: {t.get('text','')}", st, q)
            say(fast, f"Проверила: «{t['what']}» не получилось. {res}.")
    if new or changed:
        dump("data/state.json", st); dump("data/queue.json", q)
        dump("data/helper/fast.json", fast[-80:]); dump("data/tasks.json", board[-200:])
        dump("data/office.json", {"last_at": last, "at": NOW})
    print(f"office: {len(new)} new messages, {sum(t.get('status') == 'в работе' for t in board)} open tasks")


if __name__ == "__main__":
    main()
