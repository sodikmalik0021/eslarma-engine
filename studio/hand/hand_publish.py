"""After hand_reel.py: mark a hand-made reel ready in the private data (priv/). Only items paused for the hand-made week.

    python3 hand_publish.py <specs.json> <id> <duration>
"""
import json, os, sys
from datetime import datetime, timezone

P = "priv/data"
FOOT = "\n\n📌 Buni kerakli odamga yuboring.\n\n🎙 @abdulloh.domla\n\n#islom #eslatma #abdullohdomla #eslarma #nasihat #iymon"


def main(specs, rid, dur):
    sp = json.load(open(specs, encoding="utf-8"))[rid]
    q = json.load(open(f"{P}/queue.json", encoding="utf-8")); src = f"src_{rid}.mp4"
    it = next((i for i in q if i.get("video_asset") == src), None)
    if not it or it.get("status") != "claude_week" or it.get("ig_media_id"):
        raise SystemExit(f"{src}: not a paused hand-made item ({it and it.get('status')}) - nothing changed")
    pp = f"{P}/plans/{rid}.json"
    plan = json.load(open(pp, encoding="utf-8")) if os.path.exists(pp) else {}
    plan["program_caption"] = plan.get("program_caption") or plan.get("caption", "")
    plan.update(caption=sp["caption"] + FOOT, hook=sp["hook"], style="hand-made by Claude 2026-12-31")
    json.dump(plan, open(pp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.makedirs(f"{P}/qa", exist_ok=True)
    json.dump({"pass": True, "by": "claude-hand", "duration": float(dur), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
              open(f"{P}/qa/{rid}.json", "w"), indent=1)
    it.update(status="ready", hand_made=True, last_error=None, publish_started=None)
    json.dump(q, open(f"{P}/queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("ready", src)


if __name__ == "__main__":
    main(*sys.argv[1:4])
