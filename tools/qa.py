"""Quality gate for an auto reel: the owner's 9-point checklist (studio/README.md), automated.

  python3 tools/qa.py <src_name> <source_video>   -> data/qa/<id>.json, out/qa_<id>.jpg; prints PASS/FAIL
Exit code is always 0; read "pass" from the json. A reel is published automatically ONLY when every point is ok.
Vision review: Gemini (GEMINI_API_KEY) first, local ollama gemma3 (multimodal) as backup. If no reviewer answers,
point 1/2/4/5 stay unverified -> FAIL (never publish an unchecked reel).
"""
import base64, json, os, subprocess, sys, urllib.request
import gem

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def frame(video, t, w=270, h=480):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.2f}", "-i", video, "-frames:v", "1",
                        "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    a = np.frombuffer(r.stdout, dtype=np.uint8)
    return a.reshape(h, w, 3) if a.size == w * h * 3 else None


def font(size):
    for p in ("/usr/share/fonts/truetype/inter/Inter-Regular.ttf", "/usr/share/fonts/opentype/inter/Inter-Regular.otf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def sheet(video, shots, path):
    cols = 6
    rows = (len(shots) + cols - 1) // cols
    W, H, T = 270, 480, 70
    im = Image.new("RGB", (cols * W, rows * (H + T)), "white")
    d, f = ImageDraw.Draw(im), font(15)
    for k, (s, e, says) in enumerate(shots):
        fr = frame(video, (s + e) / 2)
        x, y = (k % cols) * W, (k // cols) * (H + T)
        if fr is not None:
            im.paste(Image.fromarray(fr), (x, y))
        txt = f"#{k + 1} {s:.1f}s: {says}"[:110]
        for j in range(3):
            d.text((x + 4, y + H + 3 + j * 21), txt[j * 37:(j + 1) * 37], fill="black", font=f)
    im.save(path, quality=82)
    return path


REVIEW = """You are the strict quality reviewer of eslarma.uz reels (Uzbek Islamic reminders; house style since 2026-12-09:
delicate watercolor and ink sketches on white paper, one clear subject in the middle, white paper around it, the edges fading into
the paper). The image is a contact sheet: one frame per shot; under each frame: shot number, time and the words spoken in that
shot. Judge ONLY what you see. Return ONLY JSON:
{"words_match": {"ok": bool, "bad_shots": [int], "note": str},      # each picture clearly shows what the words say
 "recognizable": {"ok": bool, "bad_shots": [int], "note": str},     # every object instantly recognizable at phone size
 "people": {"ok": bool, "bad_shots": [int], "note": str},           # NO face drawn (no eyes/nose/mouth); every hand has five fingers; no broken bodies
 "style": {"ok": bool, "bad_shots": [int], "note": str},            # every frame the same watercolor-sketch-on-white-paper look; no photo, 3D, glossy or obvious AI look
 "perspective": {"ok": bool, "bad_shots": [int], "note": str},   # sizes plausible, nothing cut off or floating
 "score": int}                                                       # 1-10 overall; 7+ = good enough to publish
White paper around the subject is the style, not an empty frame. Be strict: a random object unrelated to the words, a visible
face, a hand with a wrong number of fingers, a melted or broken drawing is NOT ok. If the words are about the Prophet (Payg'ambar,
Rasululloh, sallallohu alayhi vasallam), ANY person, hand or figure in those frames makes "people" NOT ok.
Publishing a bad reel hurts the account more than skipping a day."""


def gh_vision_model(text, img, model):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return None
    content = [{"type": "text", "text": text + " Answer with JSON only."},
               {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(img, "rb").read()).decode(), "detail": "high"}}]
    rq = urllib.request.Request("https://models.github.ai/inference/chat/completions", data=json.dumps(
        {"model": model, "messages": [{"role": "user", "content": content}], "temperature": 0.1, "response_format": {"type": "json_object"}}).encode(),
        headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(rq, timeout=150) as r:
            txt = json.loads(r.read().decode("utf-8", "replace"))["choices"][0]["message"]["content"]
        return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
    except Exception as e:
        print("github reviewer", model, str(e)[:150])
        return None


def review(img_path, n_shots=0):
    b64 = base64.b64encode(open(img_path, "rb").read()).decode()
    key = gem.key()
    if key:
        from auto_reel import MODELS
        body = json.dumps({"contents": [{"parts": [{"text": REVIEW}, {"inline_data": {"mime_type": "image/jpeg", "data": b64}}]}],
                           "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}).encode()
        import time
        strong = [x for x in MODELS if "lite" not in x]
        # free Gemini often answers 503 for a while: keep trying the strong models (~35 min) before using a lite one
        for attempt in range(3):
            for m in (strong if attempt < 2 else MODELS):
                try:
                    req = gem.req(m, body)
                    with urllib.request.urlopen(req, timeout=60) as r:
                        d = json.loads(r.read())
                    return json.loads(d["candidates"][0]["content"]["parts"][0]["text"]), m
                except Exception as e:
                    print("reviewer failed", m, str(e)[:150])
            if attempt < 2:
                time.sleep(75)
    try:  # owner 2026-12-09: before the weak local model, the free GitHub vision model (gpt-4.1) judges the reel
        for m in ("openai/gpt-4.1", "openai/gpt-4.1-mini"):
            d = gh_vision_model(REVIEW, img_path, m)
            if isinstance(d, dict) and isinstance(d.get("words_match"), dict):
                return d, "github:" + m
    except Exception as e:
        print("github reviewer failed", str(e)[:150])
    try:
        model = os.environ.get("LOCAL_MODEL", "gemma3:4b")
        body = json.dumps({"model": model, "prompt": REVIEW, "images": [b64], "format": "json", "stream": False,
                           "options": {"temperature": 0.1, "num_ctx": 8192, "num_predict": 900}}).encode()
        # 2026-12-26: the local model sometimes answers with broken JSON or lists shots that do not exist (1..55 of 24):
        # such an answer is not a verdict, ask again. No valid answer = not checked = the reel is not published.
        for k in range(3):
            try:
                b2 = json.loads(body); b2["options"].update(seed=11 + k, temperature=0.1 + 0.1 * k)
                req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(b2).encode(), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=500) as r:
                    d = json.loads(json.loads(r.read())["response"])
                bad = [x for v in d.values() if isinstance(v, dict) for x in (v.get("bad_shots") or [])]
                if n_shots and any(not isinstance(x, int) or x < 0 or x > n_shots for x in bad):
                    print("local reviewer: impossible shot numbers, asking again"); continue
                return d, "local:" + model
            except Exception as e:
                print("local reviewer failed", str(e)[:150])
    except Exception as e:
        print("local reviewer failed", str(e)[:150])
    return None, None


SUBS = """You are a native Uzbek editor. Below are the on-screen subtitles of a short Islamic reel, one per line as
"<index>: text". Each line must be correct, natural STANDARD Uzbek in Latin script (o', g', sh, ch), with no dialect or
Turkish/Kazakh spelling, no broken or invented words; Arabic quotes must be a correct Latin transliteration.
Return ONLY JSON {"bad": [indexes of lines that are not correct standard Uzbek], "note": "short reason"}. Be strict."""


def sub_review(subs):
    """Strong model only (Gemini non-lite, then GitHub gpt-4.1). None = nobody answered -> point 7 fails."""
    key = gem.key()
    text = "\n".join(f"{k}: {v}" for k, v in sorted(subs.items(), key=lambda x: int(x[0])))
    if not key:
        return _gh_subs(text)
    from auto_reel import MODELS
    body = json.dumps({"contents": [{"parts": [{"text": SUBS + "\n\n" + text}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}).encode()
    import time
    for attempt in range(3):  # 2026-12-11: flash was out of quota all day and every reel stopped here -> the 3rd round also asks lite
        for m in ([x for x in MODELS if "lite" not in x] if attempt < 2 else MODELS):
            try:
                req = gem.req(m, body)
                with urllib.request.urlopen(req, timeout=60) as r:
                    d = json.loads(json.loads(r.read())["candidates"][0]["content"]["parts"][0]["text"])
                if isinstance(d.get("bad"), list):
                    return d
            except Exception as e:
                print("subtitle reviewer failed", m, str(e)[:120])
        time.sleep(75)
    return _gh_subs(text)


def _gh_subs(text):
    """owner 2026-12-09: reels were stopped only because no strong editor answered; the free GitHub gpt-4.1 reads the subtitles too"""
    try:
        from auto_reel import gh_text
        d, m = gh_text(SUBS + "\n\n" + text)
        if isinstance(d, dict) and isinstance(d.get("bad"), list):
            print("subtitle reviewer:", m)
            return d
    except Exception as e:
        print("github subtitle reviewer failed", str(e)[:150])
    return None


def md5_audio(p):
    import hashlib
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:a", "-c", "copy", "-f", "data", "-"], capture_output=True)
    return hashlib.md5(r.stdout).hexdigest(), len(r.stdout)


def text_evidence(t, subs):
    """the subtitles are what is really said: two independent Uzbek recognisers agree and the editor changed little"""
    import difflib
    from stt import norm
    segs = t["segments"]
    if t.get("model") != "kotib+rubai" or not segs:
        return False, "no two-model transcript"
    low = [i for i, s in enumerate(segs) if s.get("agree", 0) < 0.6]
    far = [i for i, s in enumerate(segs) if difflib.SequenceMatcher(None, " ".join(map(norm, s["text"].split())),
                                                                    " ".join(map(norm, subs.get(str(i), "").split()))).ratio() < 0.72]
    ok = t.get("agreement", 0) >= 0.88 and len(low) <= 0.1 * len(segs) and len(far) <= 0.15 * len(segs)
    return ok, f"recognisers agree {t.get('agreement', 0):.0%}, unclear lines {low or '-'}, rewritten lines {far or '-'}"


def main(src, source):
    from auto_reel import paths, uz_clean
    rid, tpath, ppath = paths(src)
    out = os.path.join(ROOT, "out", f"eslarma_{rid}.mp4")
    plan = json.load(open(ppath, encoding="utf-8"))
    rp = json.load(open(os.path.join(ROOT, "studio", f"plan_auto_{rid}.json"), encoding="utf-8"))
    dur = float(plan["duration"])
    scenes = rp["scenes"]
    says = {round(float(s["start"]), 2): s.get("says", "") for s in plan["shots"]}
    shots = [(float(s["start"]), float(s["end"]), says.get(round(float(s["start"]), 2), "")) for s in scenes]
    res = {}

    def put(n, name, ok, note=""):
        res[str(n)] = {"name": name, "ok": bool(ok), "note": note}

    os.makedirs(os.path.join(ROOT, "data/qa"), exist_ok=True)
    img = sheet(out, shots, os.path.join(ROOT, "out", f"qa_{rid}.jpg"))
    rv, rmodel = review(img, len(shots))
    flags = plan.get("quality_flags", [])
    if rv:
        g = lambda k: rv.get(k) if isinstance(rv.get(k), dict) else {"ok": False, "note": "no answer"}
        score = int(rv.get("score") or 0)
        # a weak judge (lite / local) is trusted only together with the objective CLIP check of every painting
        strong = rmodel and not rmodel.startswith("local:") and "lite" not in rmodel
        c = plan.get("clip") or {}
        clip_ok = c.get("min", 0) >= 0.20 and c.get("mean", 0) >= 0.26
        if not c and plan.get("meanings"):  # drawn scenes (no paintings): the planner's own meaning check is the objective part
            # pictures the director rebuilt are not "unclear": only phrases whose MEANING stayed unclear count
            clip_ok = len([u for u in plan.get("unclear") or [] if u.get("why") == "meaning unclear"]) <= 0.3 * len(plan["meanings"])
        bad1 = g("words_match").get("bad_shots") or []
        # owner 2026-12-26: lectures stopped for 2 weeks because the strong judge (Gemini) and CLIP were unavailable and
        # "art not checked" alone failed every reel. The local vision judge (gemma3:12b) now counts when it is sure (>= 9/10).
        local_ok = bool(rmodel) and str(rmodel).startswith("local:") and score >= 9
        hard_flags = [f for f in flags if ("fallback" in f or "repetitive" in f) and "art not checked" not in f]
        put(1, "words = picture", g("words_match").get("ok") and score >= 8 and len(bad1) <= 1 and (strong or clip_ok or local_ok)
            and not hard_flags,
            f"{g('words_match').get('note', '')} score {score}/10 ({rmodel}); bad shots {bad1}; clip {c}; flags {flags}")
        put(3, "perspective", g("perspective").get("ok"), f"{g('perspective').get('note', '')} bad {g('perspective').get('bad_shots')}")
        put(2, "recognizable", g("recognizable").get("ok"), f"{g('recognizable').get('note', '')} bad {g('recognizable').get('bad_shots')}")
        put(4, "people", g("people").get("ok"), f"{g('people').get('note', '')} bad {g('people').get('bad_shots')}")
        put(5, "style", g("style").get("ok"), f"{g('style').get('note', '')} bad {g('style').get('bad_shots')}")
    else:
        for n, name in ((1, "words = picture"), (3, "perspective"), (2, "recognizable"), (4, "people"), (5, "style")):
            put(n, name, False, "no vision reviewer answered - unverified")
    # 6 motion: each shot must change between its start and end; no blank frames
    still, blank = [], []
    for k, (s, e, _) in enumerate(shots):
        f0, f1 = frame(out, s + 0.25, 108, 192), frame(out, max(s + 0.3, e - 0.25), 108, 192)
        if f0 is None or f1 is None:
            blank.append(k + 1); continue
        if f0.std() < 6:
            blank.append(k + 1)
        if np.abs(f0.astype(int) - f1.astype(int)).mean() < 1.2:
            still.append(k + 1)
    lens = [e - s for s, e, _ in shots]
    # owner 2026-12-26: pictures are completely still (camera_on=0), so "a shot must move" may not fail the reel any more;
    # blank frames and too long shots still do
    from auto_reel import settings
    if str(settings().get("camera_on", "1")) == "0":
        still = []
    put(6, "motion", not still and not blank and max(lens) <= 6.5,
        f"still shots {still or '-'}; blank {blank or '-'}; longest shot {max(lens):.1f}s")
    subs = plan.get("subtitles", {})
    nseg = len(json.load(open(tpath, encoding="utf-8"))["segments"])
    badsub = [k for k, v in subs.items() if not uz_clean(v)]
    uncorr = [f for f in flags if f.startswith("subtitle")]
    sr = sub_review(subs)  # a strong editor when one answers ...
    ev_ok, ev = text_evidence(json.load(open(tpath, encoding="utf-8")), subs)  # ... otherwise measured evidence
    lang_ok = (not sr.get("bad") or (ev_ok and len(sr["bad"]) <= 0.1 * max(1, nseg))) if sr is not None else ev_ok
    put(7, "subtitles", len(subs) == nseg and not badsub and not uncorr and plan.get("hook") and lang_ok,
        f"{len(subs)}/{nseg} segments; non-Latin {badsub or '-'}; not corrected {len(uncorr)}; editor: {sr.get('bad') if sr else 'no answer'} "
        f"{(sr or {}).get('note', '')[:120]}; {ev}")
    a, b = md5_audio(out), md5_audio(source)
    vlen = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                capture_output=True, text=True).stdout or 0)
    def _len(stream):  # the reel lasts as long as the SPEECH: a source whose picture runs on in silence (0099) is not a fault
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration", "-of", "csv=p=0", source],
                           capture_output=True, text=True).stdout.strip().strip(",")
        try:
            return float(r)
        except ValueError:
            return 0.0
    slen = _len("a:0") or _len("v:0")
    put(8, "audio", a == b and a[1] > 0 and abs(vlen - slen) < 0.6, f"md5 {'same' if a == b else 'DIFFERENT'}, {vlen:.1f}s of source {slen:.1f}s")
    cap = plan.get("caption", "")
    put(9, "caption/hashtags/comment/cover", "#eslarma" in cap and cap.count("#") >= 4 and 0 < len(plan.get("comment", "")) <= 290
        and len(cap) < 2200, "cover 800 ms (hook frame); story is posted after the reel (non-fatal)")
    ok = all(v["ok"] for v in res.values())
    rep = {"src": src, "pass": ok, "items": dict(sorted(res.items(), key=lambda x: int(x[0]))), "reviewer": rmodel,
           "flags": flags, "sheet": f"out/qa_{rid}.jpg"}
    json.dump(rep, open(os.path.join(ROOT, "data/qa", f"{rid}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("QA", "PASS" if ok else "FAIL")
    for n, v in rep["items"].items():
        print(f" {n}. {'OK ' if v['ok'] else 'NO '} {v['name']}: {v['note']}")
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"pass={'1' if ok else '0'}\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
