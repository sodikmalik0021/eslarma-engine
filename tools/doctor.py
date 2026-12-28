"""The program's own technical helper ("doctor"), every hour, no Claude needed.
It checks what the owner cares about: are reels coming out, is there stock, do the workflows run, is the Instagram key there.
What it can repair itself, it repairs (starts the zikr / production workflows, retries stuck reels).
What it cannot, it reports in Russian as a GitHub issue in this repo: GitHub sends the owner an email and a phone notice.
When everything is fine again it closes the issue by itself."""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)
REPO = os.environ.get("GH_REPO", "sodikmalik0021/eslarma-engine")
TITLE = "⚠️ eslarma: программа нашла неполадку"


def gh(*a, check=False):
    r = subprocess.run(["gh", *a], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


def ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


def main():
    q = json.load(open("data/queue.json", encoding="utf-8"))
    problems, fixed = [], []
    # 1. are reels coming out?
    pub = [ts(i.get("published_at")) for i in q if i.get("published_at")]
    last = max([p for p in pub if p], default=None)
    if not last or NOW - last > timedelta(hours=14):  # 3 a day: the longest normal gap is the night 20:00 -> 09:00 = 13 h
        h = int((NOW - last).total_seconds() // 3600) if last else 0
        problems.append(f"Ролики не выходят уже {h} ч (последний: {last:%d.%m %H:%M} UTC)." if last else "Нет ни одного опубликованного ролика.")
    # 2. can it publish at all?
    if not os.environ.get("COMPOSIO_API_KEY"):
        problems.append("Нет ключа публикации в Instagram (секрет COMPOSIO_API_KEY в хранилище eslarma-engine). "
                        "Его может вставить только владелец: Settings → Secrets and variables → Actions → New repository secret.")
    # 3. stock: lectures and zikr
    lec = sum(i.get("status") in ("ready", "approved") and i.get("type") != "zikr" for i in q)
    zk = sum(i.get("status") in ("ready", "approved") and i.get("type") == "zikr" for i in q)
    if zk < 2:
        if not gh("run", "list", "-w", "zikr.yml", "-L", "3", "--json", "status", "-q", '.[]|select(.status!="completed").status'):
            gh("workflow", "run", "zikr.yml"); fixed.append("Зикр-роликов мало — запустил их изготовление.")
    if lec == 0:
        held = [i for i in q if i.get("status") == "needs_owner" and i.get("type") != "zikr" and i.get("video_asset")]
        if held and not gh("run", "list", "-w", "produce.yml", "-L", "3", "--json", "status", "-q", '.[]|select(.status!="completed").status'):
            for i in held:
                if i.get("rounds", 0) >= 2:
                    i["rounds"] = 0
            json.dump(q, open("data/queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            gh("workflow", "run", "produce.yml", "-f", "force=1"); fixed.append(f"Готовых лекций нет — отправил {len(held)} застрявших лекций на переделку.")
        problems.append(f"Готовых лекций: {lec}, застряло лекций: {len(held)}.") if not held else None
    # 4. workflows that keep failing in the last 12 h
    for wf in ("beat.yml", "produce.yml", "zikr.yml"):
        runs = json.loads(gh("run", "list", "-w", wf, "-L", "12", "--json", "conclusion,createdAt") or "[]")
        recent = [r for r in runs if ts(r["createdAt"]) and NOW - ts(r["createdAt"]) < timedelta(hours=12) and r["conclusion"] in ("failure", "success")]
        bad = sum(r["conclusion"] == "failure" for r in recent)
        if recent and bad >= 3 and bad == len(recent):
            problems.append(f"Задача {wf} падает каждый раз ({bad} раз за 12 ч).")
    return problems, fixed


def report(problems, fixed):
    issues = json.loads(gh("issue", "list", "--state", "open", "--search", "eslarma: программа нашла неполадку in:title", "--json", "number") or "[]")
    num = issues[0]["number"] if issues else None
    body = ("**Что не так:**\n" + "\n".join(f"- {p}" for p in problems) if problems else "") + \
           ("\n\n**Что программа исправила сама:**\n" + "\n".join(f"- {f}" for f in fixed) if fixed else "") + \
           f"\n\n_Проверка: {NOW:%d.%m.%Y %H:%M} UTC. Следующая — через час._"
    if problems:
        state_file = "data/doctor.json"
        old = json.load(open(state_file)) if os.path.exists(state_file) else {}
        sig = "|".join(sorted(p.split("(")[0] for p in problems))
        if not num:
            gh("issue", "create", "--title", TITLE, "--body", body)
        elif old.get("sig") != sig:  # a new kind of problem: tell again
            gh("issue", "comment", str(num), "--body", body)
        json.dump({"sig": sig, "at": NOW.isoformat()}, open(state_file, "w"))
    elif num:
        gh("issue", "close", str(num), "--comment", "✅ Всё снова работает. " + " ".join(fixed))
        if os.path.exists("data/doctor.json"):
            os.remove("data/doctor.json")
    print(body)


if __name__ == "__main__":
    p, f = main()
    report([x for x in p if x], f)
    for mod in ("sources", "watch"):  # owner 2026-12-28: find new lessons by itself, warn BEFORE a publication fails
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            __import__(mod).main()
        except Exception as e:
            print(mod, "failed:", e)
    try:  # owner 2026-12-26: the office really works - owner's tasks are routed, done and verified by fact
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import office
        office.main()
    except Exception as e:
        print("office tasks failed:", e)
    try:  # the office: every agent's state for the site (tools/agents.py)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import agents
        agents.main(f)
    except Exception as e:
        print("office update failed:", e)
