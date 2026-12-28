#!/usr/bin/env bash
# 2026-12-28: pull ONLY main - a plain pull also downloaded the big videos/media branches and hung for 10 min
# Engine entry points. Code is here (public); all content lives in the private repository checked out into ./priv.
#   run.sh setup | beat | produce
# Stage output goes to priv/data/logs (private), the public log shows only step names and results.
set -uo pipefail
cd "$(dirname "$0")"
P=priv
pg() { git -C $P "$@"; }

save() { # save "<message>" paths... : commit to the private repo, survive concurrent pushes
  local m="$1"; shift
  pg add -A "$@" 2>/dev/null
  pg diff --cached --quiet && return 0
  pg commit -qm "$m"
  for k in 1 2 3 4 5; do pg pull -q --rebase origin main && pg push -q origin HEAD:main && return 0; pg rebase --abort 2>/dev/null; sleep $((k * 4)); done
  echo "save failed"; return 1
}
fresh() { pg pull -q --rebase origin main || { pg rebase --abort 2>/dev/null; pg fetch -q origin main && pg reset -q --hard FETCH_HEAD; }; }
count() { python3 -c "import json,sys;q=json.load(open('data/queue.json'));print(sum(i.get('status') in sys.argv[1:] for i in q))" "$@"; }

setup() {
  [ -d $P/data ] || { echo "private data not checked out"; exit 1; }
  ln -sfn $P/data data; ln -sfn $P/growth growth; mkdir -p data/logs out
  pg config user.name "eslarma-bot"; pg config user.email "eslarma-bot@users.noreply.github.com"
  # jobs change data/*.json at the same time: merge them by meaning instead of stopping on a conflict (lost reels, 2026-12-07)
  mkdir -p $P/.git/info; grep -qs "merge=jsondata" $P/.git/info/attributes || echo "data/*.json merge=jsondata" >> $P/.git/info/attributes
  # 2026-12-27: two jobs wrote the time into data/tick at once -> conflict -> the save failed and a due reel was not published
  grep -qs "merge=keepmine" $P/.git/info/attributes || printf "data/tick merge=keepmine\ndata/logs/* merge=keepmine\ndata/panel/* merge=keepmine\n" >> $P/.git/info/attributes
  pg config merge.keepmine.name "keep mine"; pg config merge.keepmine.driver true
  pg config merge.jsondata.name "eslarma json"; pg config merge.jsondata.driver "python3 $PWD/tools/merge_json.py %O %A %B"
  C=$(python3 -c "import json;print(json.load(open('data/state.json')).get('owner_chat_id') or '')"); [ -n "$C" ] && echo "::add-mask::$C"
  return 0
}

beat() { # publish what is due: the private repo's own Actions minutes ran out (2026-12-07), so the public engine runs its tick
  [ -n "${COMPOSIO_API_KEY:-}" ] || { echo "no publishing key in this job: the clock job publishes"; return 0; }
  fresh; date -u +%FT%TZ > data/tick; save "tick" data
  if [ -n "${COMPOSIO_API_KEY:-}" ]; then (cd $P && timeout -k 20 25m bash tools/tick.sh) || echo "publisher tick failed"; else echo "COMPOSIO_API_KEY is not set: nothing published"; fi
}

produce() { # make ONE reel and put it into the stock
  fresh
  S=$(python3 - <<'EOF'
import json
q = json.load(open("data/queue.json"))
for i in q:  # only one production runs at a time, so anything left "in_progress" by the engine is an orphan of a crashed run
    if i.get("engine") and i.get("status") == "in_progress":
        i["orphans"] = i.get("orphans", 0) + 1
        i["status"] = "downloaded" if i["orphans"] < 3 else "needs_owner"
def rank(i):  # 2026-12-26: clear speech first, failed ones later: one unclear recording blocked all the others for days
    try:
        a = json.load(open(f"data/transcripts/{i['video_asset']}.best.json")).get("agreement", 0)
    except Exception:
        a = 0.9  # not transcribed yet
    return (a < 0.88, i.get("auto_tries", 0))
it = min((i for i in q if i.get("status") == "downloaded" and i.get("video_asset")), key=rank, default=None)
if not it:  # nothing new: give the reels that were set aside one more round (other pictures, newer program)
    it = next((i for i in q if i.get("status") == "needs_owner" and i.get("video_asset") and not i.get("publish_started") and i.get("rounds", 0) < 2), None)
    if it:
        it["rounds"] = it.get("rounds", 0) + 1; it["auto_tries"] = 1; it["orphans"] = 0
if it:
    it["status"] = "in_progress"; it["engine"] = True
    json.dump(q, open("data/queue.json", "w"), ensure_ascii=False, indent=1); print(it["video_asset"])
EOF
)
  [ -z "$S" ] && { echo "no source videos"; return 0; }
  ID=${S#src_}; ID=${ID%.mp4}; LOG=data/logs/$ID.log; : > $LOG
  save "engine: $S in_progress" data || true
  fail() { echo "stage failed: $1"; tail -c 60000 $LOG > /tmp/l; pg checkout -q -- data/queue.json 2>/dev/null
    fresh; cp /tmp/l $LOG  # 2026-12-17: fresh() could reset the private repo and wipe the log -> empty logs, causes unknown
    python3 tools/route.py fail "$S" "$1" >> /dev/null 2>&1; save "engine: return $S" data; return 1; }
  pg fetch -q --depth 1 origin refs/heads/videos && pg show "FETCH_HEAD:$S" > /tmp/$S && [ -s /tmp/$S ] || {
    fail "исходное видео"  # nothing to work with: trying again cannot help, set it aside for good
    python3 - "$S" <<'EOF'
import json, sys
q = json.load(open("data/queue.json"))
for i in q:
    if i.get("video_asset") == sys.argv[1] and i.get("status") != "published":
        i.update(status="no_source", rounds=9)
json.dump(q, open("data/queue.json", "w"), ensure_ascii=False, indent=1)
EOF
    save "engine: $S has no source video" data; return 1; }
  E3=$(python3 -c "import json;print(int((json.load(open('data/state.json')).get('settings') or {}).get('engine3d','1')!='0'))")
  for st in "plan:план:80m" "render:рендер:285m" "check:проверка звука:15m" "qa:чек-лист качества:40m"; do
    IFS=: read -r a name lim <<< "$st"; echo "== $a $(date +%H:%M)"
    if [ $a = qa ]; then C="python3 tools/qa.py $S /tmp/$S"; else C="python3 tools/auto_reel.py $a $S /tmp/$S"; fi
    [ "$E3" = 1 ] && [ $a != check ] && C="python3 tools/reel3d.py $a $S /tmp/$S"
    timeout $lim $C >> $LOG 2>&1 || { fail "$name"; return 1; }
  done
  rm -rf /tmp/media; pg worktree prune
  pg fetch -q --depth 1 origin refs/heads/media && pg worktree add -q --detach /tmp/media FETCH_HEAD || { fail "сохранение видео"; return 1; }
  mkdir -p /tmp/media/out; cp out/eslarma_$ID.mp4 /tmp/media/out/; cp out/qa_$ID.jpg out/cover_$ID.jpg out/cover_${ID}_w.jpg out/cover_${ID}_g.jpg /tmp/media/out/ 2>/dev/null
  (cd /tmp/media && git add -A out && git commit -qm "media: eslarma_$ID (engine)" && git push -q origin HEAD:refs/heads/media) || { fail "сохранение видео"; return 1; }
  save "engine: plan + QA $ID" data || true
  fresh
  python3 tools/route.py ok "$S" out/eslarma_$ID.mp4 1 >> $LOG 2>&1
  [ "$E3" = 1 ] || timeout 10m python3 tools/auto_reel.py learn "$S" /tmp/$S >> $LOG 2>&1 || true  # self-review: the program learns from its own mistakes
  save "engine: route $S" data
  echo "finished; ready: $(count ready)"
}

cycle() { # beat.yml: keep the stock full, wake the publisher
# GitHub's own cron often skips runs (doctor/helper/analyst stood still for hours, 2026-12-08): the beat, woken every 10 min, starts the late ones
wake() { local t age; t=$(gh run list -w "$1" -L 1 --json createdAt -q '.[0].createdAt' 2>/dev/null)
  age=$(python3 -c "import sys,datetime as d;t=sys.argv[1];print(99999 if not t else int((d.datetime.now(d.timezone.utc)-d.datetime.fromisoformat(t.replace('Z','+00:00'))).total_seconds()//60))" "$t")
  if [ "$age" -ge "$2" ]; then gh workflow run "$1" > /dev/null 2>&1 && echo "woke $1 (last run $age min ago)"; fi; return 0; }
wake doctor.yml 65; wake helper.yml 35; wake analyst.yml 360
# keep everything alive with nobody around (owner 2026-12-09: it must run like a clock without Claude):
# Supabase pauses a free project after 7 quiet days (then the site and the 10-minute alarm stop) -> a request to it every hour;
# GitHub switches off the schedules of a repo after 60 days without commits -> a tiny commit here every 20 days.
if [ "$(date -u +%M)" -lt 10 ]; then
  curl -s -o /dev/null -m 20 "https://akwwwlifaohkrtdnrekc.supabase.co/rest/v1/" -H "apikey: sb_publishable_B5Os-lN4DIr-boNf_4Jl6w_Ftvni6ji" || true
  for w in beat produce zikr doctor helper analyst; do gh api -X PUT "repos/$GH_REPO/actions/workflows/$w.yml/enable" > /dev/null 2>&1 || true; done
  last=$(date -d "$(cat .keepalive 2>/dev/null)" +%s 2>/dev/null || echo 0); [ -z "$last" ] && last=0
  if [ $(( $(date +%s) - last )) -gt 1728000 ]; then
    date -u +%FT%TZ > .keepalive; git -c user.name=eslarma -c user.email=eslarma@users.noreply.github.com add .keepalive \
      && git -c user.name=eslarma -c user.email=eslarma@users.noreply.github.com commit -qm "keepalive" && git push -q origin HEAD:main && echo "keepalive commit" || echo "keepalive failed"
  fi
fi
N=$(python3 -c "import json;q=json.load(open('data/queue.json'));c=lambda s:sum(i.get('status')==s and i.get('type')!='zikr' for i in q);print(int(c('ready')+c('approved')+c('awaiting_approval')<6 and (c('downloaded')>0 or any(i.get('status')=='needs_owner' and i.get('video_asset') and not i.get('publish_started') and i.get('rounds',0)<2 for i in q))))")
if [ "$N" = 1 ] && [ -z "$(gh run list -w produce.yml -L 6 --json status -q '.[]|select(.status!="completed").status')" ]; then gh workflow run produce.yml; fi
Z=$(python3 -c "import json;q=json.load(open('data/queue.json'));print(int(sum(i.get('type')=='zikr' and i.get('status') in ('ready','approved') for i in q)<2))")
if [ "$Z" = 1 ] && [ -z "$(gh run list -w zikr.yml -L 3 --json status -q '.[]|select(.status!="completed").status')" ]; then gh workflow run zikr.yml; fi  # zikr stock low

W=$(python3 - <<'EOF'
import json, sys
sys.path.insert(0, "tools"); import slots
from datetime import datetime
st, q = json.load(open("data/state.json")), json.load(open("data/queue.json"))
now, w = datetime.now(slots.TZ), -1
for x in sorted(set((st.get("slots") or slots.DEFAULT) + slots.zikr_slots(st))):
    h, m = map(int, x.split(":")); d = (now.replace(hour=h, minute=m, second=20, microsecond=0) - now).total_seconds()
    if 0 < d <= 100 * 60: w = int(d)
if w < 0 and slots.due_slot(q, st) and any(i.get("status") == "ready" for i in q): w = 0   # a missed slot (lecture or zikr)
if w < 0 and any(i.get("status") == "approved" for i in q): w = 0   # a reel already on its way but not out yet (e.g. a bad key was fixed): try again now
if w < 0:  # otherwise look at Telegram about once an hour
    try: last = datetime.fromisoformat(open("data/tick").read().strip().replace("Z", "+00:00"))
    except Exception: last = None
    if not last or (now - last).total_seconds() > 3300: w = 0
print(w)
EOF
)
if [ "$W" -ge 0 ]; then sleep "$W"; bash run.sh beat; fi

}

need() {
python3 -c "import json;q=json.load(open('data/queue.json'));c=lambda s:sum(i.get('status')==s and i.get('type')!='zikr' for i in q);print(int(c('ready')+c('approved')+c('awaiting_approval')<6 and (c('downloaded')>0 or any(i.get('status')=='needs_owner' and i.get('video_asset') and not i.get('publish_started') and i.get('rounds',0)<2 for i in q))))"
}

machine() { # packages and models
sudo rm -rf /usr/share/dotnet /usr/local/lib/android /opt/ghc /opt/hostedtoolcache/CodeQL /usr/local/share/boost || true
sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg librsvg2-bin fonts-inter > /dev/null
pip install --quiet "opencv-python-headless<5" numpy pillow faster-whisper

# 3D style (owner 2026-12-27): the pictures are ready things, the local model is needed only for the text of a NEW lecture
python3 - <<'EOF' && return 0
import json, os, sys
st = json.load(open("data/state.json")).get("settings") or {}
q = [i for i in json.load(open("data/queue.json")) if i.get("status") == "downloaded" and i.get("video_asset")]
ready = lambda i: os.path.exists(f"data/plans/{i['video_asset'][4:-4]}.json")
sys.exit(0 if st.get("engine3d", "1") != "0" and q and all(ready(i) for i in q) else 1)
EOF
curl -fsSL https://ollama.com/install.sh | sh > /dev/null 2>&1
sudo systemctl stop ollama 2>/dev/null || true
nohup env OLLAMA_MODELS=$HOME/.ollama/models ollama serve > /tmp/ollama.log 2>&1 &
for i in $(seq 1 30); do curl -s 127.0.0.1:11434 > /dev/null && break; sleep 2; done
for k in 1 2 3; do ollama pull $LOCAL_MODEL > /dev/null 2>&1 && break; sleep 20; done

}

make() { # produce.yml: whole job
  setup || return 1
  [ "${FORCE:-}" = 1 ] || [ "$(need)" = 1 ] || { echo "stock is full"; return 0; }
  machine; produce; rm -f /tmp/took; [ -n "$S" ] && touch /tmp/took; return 0
}

next() { # tell the publisher, then queue the following reel here: the beat would still see this run as active
  setup; beat
  if [ -f /tmp/took ] && [ "$(need)" = 1 ]; then gh workflow run produce.yml || true; fi
}

zikr() { # zikr.yml: keep 3 "say the zikr with us" reels ready (fixed texts, no model)
  setup || return 1; fresh
  sudo apt-get update -qq && sudo apt-get install -y -qq ffmpeg fonts-inter > /dev/null; pip install --quiet "opencv-python-headless<5" numpy pillow edge-tts
  ZIKR_MADE=/tmp/zm.json python3 tools/zikr_reel.py make "${1:-3}" || return 1
  [ -s /tmp/zm.json ] && [ "$(cat /tmp/zm.json)" != "[]" ] || { echo "stock of zikr reels is full"; return 0; }
  rm -rf /tmp/media; pg worktree prune
  pg fetch -q --depth 1 origin refs/heads/media && pg worktree add -q --detach /tmp/media FETCH_HEAD || return 1
  mkdir -p /tmp/media/out; cp out/eslarma_z*.mp4 out/cover_z*.jpg /tmp/media/out/
  (cd /tmp/media && git add -A out && git commit -qm "media: zikr reels" && git push -q origin HEAD:refs/heads/media) || return 1
  fresh
  python3 - <<'EOF2'
import json
q = json.load(open("data/queue.json")); new = json.load(open("/tmp/zm.json"))
have = {i.get("video_asset") for i in q}
q += [i for i in new if i["video_asset"] not in have]
json.dump(q, open("data/queue.json", "w"), ensure_ascii=False, indent=1)
EOF2
  save "zikr: $(python3 -c "import json;print(' '.join(i['video_asset'] for i in json.load(open('/tmp/zm.json'))))")" data
}

"$@"
