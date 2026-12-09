"""Style scout (owner 2026-12-09: "our agents must improve by studying competitors - bashar.uz and other animated reels are much stronger").
Once a week (analyst.yml) it downloads up to 4 not yet studied reels from growth/competitor_links.json (the owner adds links with
"+ Добавить конкурента" on the site; the first ones are bashar.uz's most viewed reels), takes 6 frames of each, and the free Gemini
compares them with our own last covers. The concrete lessons go to growth/style_lessons.json: the painter (auto_reel.py) obeys them.

  python3 tools/style_scout.py
"""
import base64, glob, json, os, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = lambda p: os.path.join(ROOT, "growth", p)
KEY = os.environ.get("GEMINI_API_KEY", "")
ASK = ("You are the art director of @eslarma.uz, an Uzbek Islamic Instagram channel: short reels of a teacher's talk with AI paintings. "
       "You study the best ANIMATED reels of the whole world, any topic and any country, not only Islamic ones "
       "(owner 2026-12-09: our goal is VIEWS - competitors get 300 000 to 1 000 000 views, we get about 100 a day. Our style now: watercolor and ink sketches on white paper. If the competitors' drawing style, colours, motion, pacing or hooks are stronger, say exactly what to change in OUR style so we do not fall behind - style lessons are welcome. Never break: no faces, no Prophet or companions drawn) that should show the meaning of the words. The FIRST images are frames of a much more successful animated reel "
       "({views} views). The LAST images (if any) are our own recent covers. Study the competitor: art style, how people, faces and HANDS "
       "are drawn (and how they avoid broken hands), composition and camera, sizes and perspective, colours and light, what moves, "
       "how the picture shows the words, captions on the screen. Return ONLY JSON {\"lessons\": [5 to 7 short, concrete rules in English "
       "that our painter must follow to look as strong as the competitor, each under 30 words, no brand names]}.")


def ff():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def frames(mp4, out, n=6):
    F = ff()
    try:
        r = subprocess.run([F, "-i", mp4], capture_output=True, text=True).stderr
    except FileNotFoundError:
        print("no ffmpeg", flush=True); return []
    try:
        h, m, s = r.split("Duration: ")[1].split(",")[0].split(":"); dur = int(h) * 3600 + int(m) * 60 + float(s)
    except Exception:
        dur = 30
    got = []
    for k in range(n):
        p = f"{out}_{k}.jpg"
        subprocess.run([F, "-v", "error", "-y", "-ss", str(dur * (k + 0.5) / n), "-i", mp4, "-frames:v", "1", "-vf", "scale=360:-2", "-q:v", "5", p])
        if os.path.exists(p):
            got.append(p)
    return got


def gh_vision(text, jpgs):
    """free vision model of GitHub Models (the job's own token, permission models: read) when there is no Gemini key"""
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return None
    content = [{"type": "text", "text": text + " Answer with JSON only."}] + [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode(), "detail": "low"}} for p in jpgs]
    for m in ("openai/gpt-4.1-mini", "openai/gpt-4.1"):
        try:
            rq = urllib.request.Request("https://models.github.ai/inference/chat/completions", data=json.dumps(
                {"model": m, "messages": [{"role": "user", "content": content}], "temperature": 0, "response_format": {"type": "json_object"}}).encode(),
                headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
            with urllib.request.urlopen(rq, timeout=90) as r:
                raw = r.read().decode("utf-8", "replace")
            try:
                txt = json.loads(raw)["choices"][0]["message"]["content"]
            except Exception:
                print("gh vision answer:", raw[:300], flush=True); raise
            return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
        except Exception as e:
            print("gh vision", m, str(e)[:150], flush=True)
            time.sleep(5)
    return None


def gemini(parts):
    d = _gemini(parts) if KEY else None
    if d is None:  # owner 2026-12-09: 18 studies gave 0 lessons because Gemini never answered -> GitHub Models look instead
        import tempfile
        text = " ".join(p.get("text", "") for p in parts if "text" in p); jpgs = []
        for p in parts:
            if "inline_data" in p:
                f = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False); f.write(base64.b64decode(p["inline_data"]["data"])); f.close(); jpgs.append(f.name)
        return gh_vision(text, jpgs[:8])
    return d


def _gemini(parts):
    body = json.dumps({"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}}).encode()
    for m in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        for _ in range(2):
            try:
                rq = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=body,
                                            headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
                with urllib.request.urlopen(rq, timeout=120) as r:
                    return json.loads(json.loads(r.read())["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as e:
                print("gemini", m, str(e)[:150], flush=True); time.sleep(20)
    return None


def img(p):
    return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(p, "rb").read()).decode()}}


def main():
    links = json.load(open(G("competitor_links.json"))) if os.path.exists(G("competitor_links.json")) else []
    seen = json.load(open(G("style_seen.json"))) if os.path.exists(G("style_seen.json")) else {}
    L = json.load(open(G("style_lessons.json"))) if os.path.exists(G("style_lessons.json")) else {"lessons": [], "studied": []}
    todo = [u if isinstance(u, str) else u.get("url") for u in links]
    todo = [u for u in todo if u and u not in seen][:4]
    # frames already saved in the repo (growth/scout_frames/<reel>_<views>/*.jpg): studied once each
    folders = [d for d in sorted(glob.glob(G("scout_frames/*"))) if os.path.isdir(d) and "frames:" + os.path.basename(d) not in seen][:4]
    if not todo and not folders:
        print("style scout: nothing new to study"); return
    views = {(u.get("url") if isinstance(u, dict) else u): (u.get("views") if isinstance(u, dict) else None) for u in links}
    ours = sorted(glob.glob(G("thumbs/*.jpg")), key=os.path.getmtime)[-3:]
    for extra in ([], ["--break-system-packages"], ["--user", "--break-system-packages"]):  # the runner's Python refuses plain pip
        if subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--upgrade", "yt-dlp", "imageio-ffmpeg"] + extra).returncode == 0:
            break
    new = []
    for k, u in enumerate(todo):
        mp4 = f"/tmp/scout{k}.mp4"
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "-f", "mp4/best", "-o", mp4, u], capture_output=True, text=True, timeout=300)
        if not os.path.exists(mp4):  # Instagram often wants a login from GitHub: try again another day (frames folders still work)
            print("could not download", u, r.stderr[-200:], flush=True); continue
        seen[u] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        fr = frames(mp4, f"/tmp/scout{k}")
        if not fr:
            continue
        d = gemini([{"text": ASK.replace("{views}", str(views.get(u) or "many"))}] + [img(p) for p in fr] + [img(p) for p in ours])
        got = [str(x)[:240] for x in (d or {}).get("lessons", []) if str(x).strip()]
        print(u, "->", len(got), "lessons", flush=True)
        at = seen[u]
        if not got:
            seen.pop(u, None)  # the free model was busy: next time
        new += got
        L["studied"] = (L.get("studied", []) + [{"url": u, "at": at, "lessons": got}])[-30:]
        time.sleep(5)
    for d in folders:
        fr = sorted(glob.glob(os.path.join(d, "*.jpg")))[:6]
        key = "frames:" + os.path.basename(d)
        seen[key] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not fr:
            continue
        res = gemini([{"text": ASK.replace("{views}", os.path.basename(d).rsplit("_", 1)[-1])}] + [img(p) for p in fr] + [img(p) for p in ours[:2]])
        got = [str(x)[:240] for x in (res or {}).get("lessons", []) if str(x).strip()]
        print(key, "->", len(got), "lessons", flush=True)
        if not got:
            seen.pop(key, None)  # the free model was busy: next time
        new += got
        L["studied"] = (L.get("studied", []) + [{"url": key, "at": seen.get(key), "lessons": got}])[-30:]
        time.sleep(8)
    if new:
        merged = gemini([{"text": "Merge these rules for an AI painter into at most 12 short, non-repeating, concrete rules in English "
                                   "(keep the most useful; hands, faces, sizes, composition, motion, colour, showing the meaning). "
                                   "Return ONLY JSON {\"lessons\": [...]}.\n" + json.dumps(L.get("lessons", []) + new, ensure_ascii=False)}])
        L["lessons"] = [str(x)[:240] for x in (merged or {}).get("lessons", [])][:12] or (L.get("lessons", []) + new)[-12:]
        L["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    json.dump(L, open(G("style_lessons.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(seen, open(G("style_seen.json"), "w"), ensure_ascii=False, indent=1)
    print("style scout: lessons now", len(L.get("lessons", [])))


if __name__ == "__main__":
    main()
