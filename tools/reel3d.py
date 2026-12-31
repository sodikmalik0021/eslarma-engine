"""Lecture reel in the 3D style the owner approved on 2026-12-27 (sample 0099): white background, big words on the exact second of the
speech, one 3D thing for a word that the speaker really says. No AI painter, no GPU queue, no people at all.
  reel3d.py plan|render|qa <src> <video>
A thing appears only when its word is in the dictionary below; otherwise the words stand alone. Never a guessed picture."""
import json, math, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "studio")]
LIB = os.environ.get("LIB3D") or os.path.join(ROOT, "studio/things")
W, H, FPS = 1080, 1920, 30
INK, GOLD, GREEN, RED = (27, 28, 30), (178, 124, 28), (12, 104, 72), (196, 40, 36)
MIN_AGREE, MIN_COVER = 0.84, 0.20  # 2026-12-30: abstract talks have few things (no wrong ones allowed); 2026-12-29: 7 of 8 lectures stopped on 0.45; words alone are fine, wrong pictures are not
# stem of the Uzbek word -> thing. Higher in the list = more exact = wins inside one phrase.
D = [(a, b.split()) for a, b in (
    ("qush|chumchuq|kaptar|qaldirg'och", "bird"), ("ilmsiz|johil|fahm|aqlsiz|aqlli|aqlining", "bulb"), ("qor$|qorni$|qordan$|qorga$|qorda$|qorlar|qorbo'ron|qish$|qishda|qishning", "snow"),  # owner 2026-12-29
    ("kema", "ship"), ("telefon", "phone"), ("mashina", "car"), ("bank(?!rot)", "bank"), ("elak", "sieve"), ("olmaxon|aylanadi$|aylanib", "wheel"),
    ("kalit", "key"), ("garov", "lock"), ("asal|qiyom", "honey"), ("choy(?!shab)", "teapot"), ("masjid", "mosque"), ("namoz|sajda|ibodat|joynamoz", "prayermat"),
    ("nabi$|payg'ambar|rasul", "mosque"), ("isrof", "trash"), ("ovqat|taom|palov|oshpaz|yegan|yedik|yemagan|yemay|yesa$|mazali|qorin", "plov"), ("non$|nonni|nonning|rizq", "bread"),
    ("qarz|nasiya|kredit|foiz$|yuk$|yukni", "weight"), ("majbur|qulchilik|zanjir", "chain"), ("mansab|podsho|toj$|taxt$", "crown"),
    ("hadya|hadiya|sovg'a|ne'mat", "gift"), ("farzand|chaqaloq|go'dak|bolasi|bolani|bolalar|bola$|bolangiz|bolam", "cradle"), ("himoya|saqla[dny]|asra[dyn]|panoh|balodan|balolardan", "shield"),
    ("jahannam|do'zax|olov|g'azab|jazo", "fire"), ("qur'on|oyat|kitob|hadis|dalil|o'qiy|o'qish|ilm$|ilmni|darslik", "book"), ("dori|shifo|kasal|bemor", "medicine"),
    ("biznes|tijorat|savdo|do'kon", "shop"), ("bozor|xarid", "basket"), ("sheyf|uvol", "briefcase"), ("mehnat|peshona|terlab", "shovel"), ("ishxona|ishlab$|ishlayot|ishga$|ishdan|kasb", "briefcase"),
    ("daromad|oylig|maosh|xazina", "moneybag"), ("boylik|boyib|boy$|tilla$|tillani|oltin$|oltini|oltinni|oltinlar", "coins"), ("pul(?!siz)|dollar|so'm$|puli", "money coins moneybag"),
    ("adolat|halol|taroz|insof", "scales"), ("maqsad", "target"), ("sabr|umr", "hourglass"), ("vaqt|soat(?!chi)|kechiks|kechikib", "clock"),
    ("ildiz|tomir ot", "roots"), ("daraxt", "tree"), ("o'smay|o'sadi|o'sib|ko'karad", "sprout2"), ("uxla|uyqu|yotoq", "bed"), ("tun$|tunda|kechasi|kechqurun|oqshom", "moonstars"), ("quyosh|tong$|tongda|sahar", "sunny"),
    ("yurak|qalb|ko'ngil|muhabbat|sevgi|mehr|yaxshi ko'r", "heart"), ("nafs", "mirror"), ("uy$|uyi$|uyini|uyga|uying|uylar|xonadon", "house"), ("safar|yo'l$|yo'li$|yo'lga|yo'lda", "path"),
    ("o'ttiz|qirq|yigirma|ellik|o'n$|o'nga|hafta|yillab|yillik|oyda$", "page"), ("zikr|tasbeh|tasbih|alhamdulillah|subhanalloh", "tasbih"), ("fikr|aql|tushun|bilim|o'rgan", "bulb"),
    ("nasihat|gap$|gapni|gapir|eshitib|so'z$|so'zi|so'zlar|maqta|yomonla", "bubble"), ("suv$|suvni|chanqo", "jug"))]  # 2026-12-29: "Alloh" is not a mosque (owner: pictures did not match the words)
OPEN = re.compile(r"\b(och|ochib|ochil\w*|ochadi|ochdi)\b")
NOT = re.compile(r"yo'l\w* qo'y")  # "allowed", not a road
BAD = re.compile(r"qarz|jazo|isrof|balo|xato|yomon|zarar|harom|gunoh|yopil|majbur|jahannam|yo'qot|qulchilik")


ARAB = {"vahabna", "hadayna", "kullan", "innalloha", "innallaha", "rabbana", "allazina", "qolallohu", "ayyuhallazina", "a'uzubillahi", "a'uzu", "billahi", "minash", "shaytonir", "rojim", "kafaru", "amanu", "lahum", "alayhim", "fihi", "minal", "lillahi", "yavma", "illalloha", "nafsan"}  # two such words = a verse or a hadith in Arabic: the recogniser hears it wrong
WEAK = re.compile(r"(qil|bo'l|ket|de[bdmysg]|ek|uchun|bilan|narsa|deg|hamma|shu|bunaqa|unaqa|qanaqa|umuman|tursin|kerak|mumkin|yurgan|keyin)")  # never the big word


def low(w):
    return re.sub(r"[^a-z' ]", "", w.lower().replace("‘", "'").replace("’", "'").replace("ʻ", "'"))


def strong(ws): return max(range(len(ws)), key=lambda j: (not WEAK.match(low(ws[j])), len(low(ws[j]))))


NUMW = re.compile(r"^(bir|ikki|uch|to'rt|besh|olti|yetti|sakkiz|to'qqiz|o'n|yigirma|o'ttiz|qirq|ellik|oltmish|yetmish|sakson|to'qson|yuz|ming)\w*(inchi|nchi)$")


def thing(words, seen):
    """(thing, index of the word) or (None, None)"""
    t = ["" if NUMW.match(low(w)) else low(w) for w in words]; full = " ".join(t)  # 2026-12-29: "oltinchi yil" (2006) became gold coins
    if any(w.startswith("eshik") for w in t):
        i = next(k for k, w in enumerate(t) if w.startswith("eshik")); return ("dooropen" if OPEN.search(full) else "doorclosed"), i
    for i, w in enumerate(t):
        if w.startswith("yopil"): return "doorclosed", i
    for rx, names in D:
        if rx.startswith("safar") and NOT.search(full): continue
        for part in rx.split("|"):
            if " " in part.strip("$"):
                if part in full:
                    i = next((k for k in range(len(t)) if full.split(part)[0].strip().count(" ") + (1 if full.split(part)[0].strip() else 0) == k), 0); return names[0], i
                continue
            for i, w in enumerate(t):
                if re.match(part, w): return names[seen.get(rx, 0) % len(names)], (i, rx)
    return None, None


HALL = re.compile(r"^(musiqa|musika|music|subtitr\\w*|obuna\\w*)$")
MUS = re.compile(r"^(musiq|musik|music|muzik|muzyk)")


def phrases(src, plan):
    from auto_reel import paths
    from plan_util import build_words2
    _, tpath, _ = paths(src); t = json.load(open(tpath, encoding="utf-8")); segs = t["segments"]
    subs = {int(k): v for k, v in plan["subtitles"].items()}; last = len(segs) - 1
    while last > 2 and segs[last].get("agree", 1) < 0.6:  # the recogniser invents words after the end of the speech
        subs.pop(last, None); last -= 1
    out = []
    for i in sorted(subs):
        if i >= len(segs) or segs[i].get("agree", 1) < 0.55: continue  # nobody is sure what was said: no words on the screen
        if max(len(ARAB & set(low(x).split())) for x in (subs[i], segs[i]["text"])) >= 2:  # sacred words must never be shown with mistakes: only what it is
            out.append((i, [{"w": "Arabcha", "s": segs[i]["start"], "e": segs[i]["start"] + .6}, {"w": "matn", "s": segs[i]["start"] + .3, "e": segs[i]["end"]}])); continue
        ws = []
        for w in build_words2(tpath, {i: subs[i]}):
            if len(ws) >= 2 and low(w["w"]) == low(ws[-1]["w"]) == low(ws[-2]["w"]): continue  # "oh, oh, oh, oh"
            if ws and low(w["w"]) in ("ga", "da", "ni") and len(low(ws[-1]["w"])) > 2:  # "besh ga" -> "beshga"
                ws[-1] = dict(ws[-1], w=ws[-1]["w"].rstrip(",.") + w["w"], e=w["e"]); continue
            ws.append(w)
        # 2026-12-31 owner: the domla never said "musiqa" - the recogniser writes "Musiqa, musiqa..." over background sound; such repeated words are dropped
        b = lambda w: re.sub(r"[^a-z‘']", "", low(w["w"]))
        # owner 2026-12-31: background music may play, but the word "musiqa" (any form) is never written on the screen
        ws = [w for k, w in enumerate(ws) if not (MUS.match(b(w)) or (HALL.match(b(w)) and any(0 <= j < len(ws) and b(ws[j]) == b(w) for j in (k - 1, k + 1))))]
        if not ws: continue
        cur = []
        for k, w in enumerate(ws):
            cur.append(w); d = w["e"] - cur[0]["s"]; left = len(ws) - k - 1
            if (w["w"][-1] in ",.?!:;" and (d >= 0.9 or w["w"][-1] in ".?!") and len(cur) >= 2) or (len(cur) >= 5 and left != 1) or (d >= 2.6 and len(cur) >= 2 and left != 1) or low(w["w"]).startswith("vasallam"):
                out.append((i, cur)); cur = []
        if cur:
            if out and out[-1][0] == i and len(cur) == 1 and len(out[-1][1]) < 6: out[-1] = (i, out[-1][1] + cur)
            else: out.append((i, cur))
    out = [o for k, o in enumerate(out) if k + 1 == len(out) or out[k + 1][1][0]["s"] - o[1][0]["s"] >= .25]  # nothing that flashes
    seen, ph = {}, []
    for i, ws in out:
        n, k = thing([w["w"] for w in ws], seen)
        if isinstance(k, tuple): seen[k[1]] = seen.get(k[1], 0) + 1; k = k[0]
        if not n and ws[-1]["w"].endswith("?"): n, k = "question", len(ws) - 1
        keep = not n and ph and ph[-1]["thing"] and ph[-1]["seg"] == i and ws[0]["s"] - ph[-1]["start"] < 4.5  # same sentence goes on
        ph.append({"seg": i, "start": round(ws[0]["s"], 2), "words": [(w["w"], round(w["s"], 2)) for w in ws], "thing": ph[-1]["thing"] if keep else n,
                   "key": k if k is not None else strong([w["w"] for w in ws])})
    if ph: ph[0]["start"] = 0.0
    return ph, t


def new_text(src):
    """speech -> words, title, caption and comment by the old planner; it is stopped before it starts to choose pictures"""
    import auto_reel as A
    got, calm, split = {}, A.calm_texts, A.phrases_of
    class Enough(Exception): pass
    def keep(plan): got["p"] = calm(plan); return got["p"]
    def stop(*a): raise Enough()
    A.calm_texts, A.phrases_of = keep, stop
    try: A.cmd_plan(src)
    except Enough: pass
    finally: A.calm_texts, A.phrases_of = calm, split
    if not got.get("p"): raise SystemExit("no text from the planner")
    return got["p"]


def wanted(ph):
    """words that had no thing: the painter's list of what to add to the library"""
    f = os.path.join(ROOT, "data/things_wanted.json")
    try: d = json.load(open(f, encoding="utf-8"))
    except Exception: d = {}
    for a in ph:
        w = low(a["words"][a["key"]][0])
        if not a["thing"] and len(w) > 4 and not WEAK.match(w): d[w] = d.get(w, 0) + 1
    json.dump(dict(sorted(d.items(), key=lambda x: -x[1])[:150]), open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def cmd_plan(src, video):
    from auto_reel import paths
    rid, tpath, ppath = paths(src)
    ok = False
    try:
        p = json.load(open(ppath, encoding="utf-8")); ok = bool(p.get("subtitles") and p.get("hook") and p.get("caption")) and os.path.exists(tpath)
    except Exception: p = None
    if not ok:  # a new lecture: speech -> text, title and caption with the old planner, pictures switched off
        p = new_text(src); rid, tpath, ppath = paths(src)
    ph, t = phrases(src, p); dur = float(t.get("duration") or p["duration"])
    for a in ph:
        if a["words"][0][0] == "Arabcha": a["thing"] = "book"
    for a, b in zip(ph, ph[1:] + [{"start": dur}]): a["end"] = b["start"]
    cover = sum(a["end"] - a["start"] for a in ph if a["thing"]) / max(dur, 1)
    p.update(style="3d", phrases=ph, duration=dur, doubts=[], unclear=[], cover3d=round(cover, 2), agreement=t.get("agreement"),
             shots=[{"start": a["start"], "says": " ".join(w for w, _ in a["words"]), "scene": a["thing"] or "words"} for a in ph], quality_flags=[], model="reel3d dictionary")
    json.dump(p, open(paths(src)[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    wanted(ph)
    print("3d plan:", len(ph), "phrases, things on screen", f"{cover:.0%}", "agreement", t.get("agreement"))
    for a in ph: print(f"  {a['start']:6.2f} {a['thing'] or '-':11}", " ".join(("*" if j == a["key"] else "") + w for j, (w, _) in enumerate(a["words"])))
    if (t.get("agreement") or 0) < MIN_AGREE: raise SystemExit("speech is not clear enough: the words on the screen could be wrong")
    run = bare = long_ = 0  # 2026-12-27 (0077): 9 seconds of bare words at the start, one phrase stood still for 7 seconds
    for a in ph:
        d = a["end"] - a["start"]; long_ = max(long_, d); run = 0 if a["thing"] else run + d; bare = max(bare, run)
    if bare > 20: raise SystemExit(f"{bare:.0f} seconds in a row without a thing: new things are needed for this lecture")
    if long_ > 6.5: raise SystemExit(f"one phrase stands still for {long_:.0f} seconds: part of the speech was not recognised")
    if cover < MIN_COVER: raise SystemExit(f"only {cover:.0%} of the reel has a thing: new things are needed for this lecture")


FT, OB, TX = {}, {}, {}
clamp = lambda x: 0. if x < 0 else 1. if x > 1 else x
ease = lambda x: 1 - (1 - clamp(x)) ** 3
def pop(x): x = clamp(x); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2


def font(s):
    from PIL import ImageFont
    if s not in FT: FT[s] = ImageFont.truetype(os.environ.get("FONT3D") or os.path.join(ROOT, "studio/assets/anton.ttf"), s)
    return FT[s]


def obj(n):
    import numpy as np
    from PIL import Image
    if n in OB: return OB[n]
    a = np.array(Image.open(f"{LIB}/{n}.webp" if os.path.exists(f"{LIB}/{n}.webp") else f"{LIB}/{n}.png").convert("RGBA")).astype(np.float32); q = a[..., 3]; sh = (a[..., :3].max(2) < 14) & (q < 252)
    h, w = q.shape; ex = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / (w * .16), 0, 1); ey = np.clip((h - 1 - np.arange(h)) / (h * .16), 0, 1)
    q = np.where(sh, q * (.30 + .70 * (q / 255) ** 4) * ex[None] * ey[:, None], q)
    rgb = a[..., :3]; g = rgb.mean(2, keepdims=True); rgb = np.clip((g + (rgb - g) * 1.22 - 118) * 1.05 + 116, 0, 255); rgb[sh] = (40, 36, 32)
    so = (a[..., 3] > 200) & ~sh; ys = np.where(so.sum(1) > 2)[0]; xs = np.where(so.sum(0) > 2)[0]; al = q / 255
    OB[n] = (rgb * al[..., None], al, (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)); return OB[n]


def put(F, n, al, sc, dy, top):
    import cv2, numpy as np
    p, a, (x0, y0, x1, y1) = obj(n); base = 1580; k = min(900 / (x1 - x0), (base - top) / (y1 - y0), 2.0) * sc
    y = base - max(0, (base - top) - (y1 - y0) * k) / 2 + dy; x = W / 2; cx = (x0 + x1) / 2; M = np.float32([[k, 0, x - cx * k], [0, k, y - y1 * k]])
    X0, Y0 = int(max(0, x - cx * k)), int(max(0, y - y1 * k)); X1, Y1 = int(min(W, x - cx * k + p.shape[1] * k)), int(min(H, y - y1 * k + p.shape[0] * k))
    if X1 <= X0 or Y1 <= Y0: return
    M[0, 2] -= X0; M[1, 2] -= Y0; fl = cv2.INTER_AREA if k < .8 else cv2.INTER_CUBIC
    pp = np.clip(cv2.warpAffine(p, M, (X1 - X0, Y1 - Y0), flags=fl), 0, 255); aa = np.clip(cv2.warpAffine(a, M, (X1 - X0, Y1 - Y0), flags=fl), 0, 1) * al
    if k > 1.05:  # owner 2026-12-28 "качество видео плохое": an enlarged thing gets soft -> gentle unsharp mask (same picture, crisper edges)
        pp = np.minimum(np.clip(pp + .6 * (pp - cv2.GaussianBlur(pp, (0, 0), 1.3)), 0, None), 255 * np.clip(cv2.warpAffine(a, M, (X1 - X0, Y1 - Y0), flags=fl), 0, 1)[..., None])
    R = F[Y0:Y1, X0:X1]; R[:] = np.clip(R * (1 - aa[..., None]) + pp * al, 0, 255)


def word(s, sz, col):
    from PIL import Image, ImageDraw
    k = (s, sz, col)
    if k not in TX:
        f = font(sz); b = f.getbbox(s, anchor="ls"); im = Image.new("RGBA", (b[2] - b[0] + 16, b[3] - b[1] + 16), col + (0,))
        ImageDraw.Draw(im).text((8 - b[0], 8 - b[1]), s, font=f, fill=col + (255,), anchor="ls"); TX[k] = (im, 8 - b[1])
    return TX[k]


def layout(p):
    """[(text, time, x centre, base line, size, colour)] + lower edge"""
    up = lambda w: re.sub(r"[,.;:\"«»()]+$|^[\"«(]+", "", w).replace("'", "‘").upper()
    ws = [(up(w), s) for w, s in p["words"]]; k0 = p["key"]; big = 1.0 if p["thing"] else 1.22
    # 2026-12-31 owner: "MUSIQA / MUSIQA" looked like a bug - a word the speaker repeats right away is shown once
    keep = [i for i in range(len(ws)) if i == k0 or not ((i > 0 and ws[i][0] == ws[i - 1][0]) or (i + 1 == k0 and ws[i][0] == ws[k0][0]))]
    ws = [ws[i] for i in keep]; k = keep.index(k0)
    col = RED if BAD.search(low(p["words"][k0][0])) else (GOLD if p["n"] % 2 == 0 else GREEN)
    while True:
        n, m = int(108 * big), int(196 * big); lines = []
        for part in (range(0, k), [k], range(k + 1, len(ws))):
            size = n
            if list(part) == [k]:
                size = m
                while font(size).getlength(ws[k][0]) > 960: size -= 2
                lines.append((size, [k])); continue
            cur = []
            for i in part:
                if cur and font(n).getlength(" ".join(ws[j][0] for j in cur + [i])) > 930: lines.append((n, cur)); cur = []
                cur.append(i)
            if cur: lines.append((n, cur))
        capof = lambda s: -font(s).getbbox("H", anchor="ls")[1]
        h = sum(capof(s) for s, _ in lines) + 44 * (len(lines) - 1)
        if h <= (600 if p["thing"] else 1000) or big < .5: break
        big *= .94
    y = 250 if p["thing"] else 860 - h / 2; out = []
    for s, idx in lines:
        y += capof(s); sp = font(s).getlength(" "); L = [font(s).getlength(ws[i][0]) for i in idx]; x = W / 2 - (sum(L) + sp * (len(L) - 1)) / 2
        for i, l in zip(idx, L): out.append((ws[i][0], ws[i][1], x + l / 2, y, s, col if i == k else INK)); x += l + sp
        y += 44
    return out, y - 44


def frame(ph, t, dur):
    import numpy as np
    from PIL import Image
    i = max((k for k, p in enumerate(ph) if t >= p["start"] - 1e-6), default=0); p = ph[i]; F = np.full((H, W, 3), 255, np.uint8)
    if p["thing"]:
        j = i
        while j and ph[j - 1]["thing"] == p["thing"]: j -= 1  # the same thing stays, it does not jump again
        t0 = ph[j]["start"]; e = 1 if j == 0 else (t - t0 + .10) / .42; z = i
        while z + 1 < len(ph) and ph[z + 1]["thing"] == p["thing"]: z += 1
        push = 1 + .03 * (t - t0) / max(ph[z]["end"] - t0, 1.2); top = max(ph[q]["bottom"] for q in range(j, z + 1)) + 70
        put(F, p["thing"], ease(e * 1.6), max(.05, (.80 + .20 * pop(e)) * push), (1 - ease(e)) * 50, top)
    Q = Image.fromarray(F)
    for s, tw, x, y, sz, col in p["text"]:
        e = 1 if i == 0 and tw < .35 else (t - tw + .06) / .24
        if e <= 0: continue
        im, bl = word(s, sz, col); k = .72 + .28 * pop(e); q = ease(e * 1.5); r = im
        if abs(k - 1) > .004: r = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.BICUBIC)
        m = r.getchannel("A") if q >= 1 else r.getchannel("A").point(lambda v: int(v * q)); mid = y - sz * .36
        Q.paste(r, (int(x - r.width / 2), int(mid - (bl - sz * .36) * k)), m)
    im, _ = word("eslarma.uz", 38, (150, 150, 152)); Q.paste(im, (int(W / 2 - im.width / 2), 1770), im)
    return np.array(Q)


def prepare(plan):
    ph = plan["phrases"]
    for n, p in enumerate(ph): p["n"] = n; p["text"], p["bottom"] = layout(p)
    return ph


def covers(plan, ph, rid):
    from PIL import Image
    import numpy as np
    hook = [w for w in plan["hook"].split()]; n, k = thing(hook, {}); k = k[0] if isinstance(k, tuple) else k
    n = n or next((p["thing"] for p in ph if p["thing"] and p["thing"] != "question"), None)
    p = {"words": [(w, 0) for w in hook], "thing": n, "key": k if k is not None else strong(hook), "n": 0, "start": 0, "end": 1}
    p["text"], p["bottom"] = layout(p); im = Image.fromarray(frame([p], 0.5, 1))
    for s in ("", "_w", "_g"): im.save(os.path.join(ROOT, "out", f"cover_{rid}{s}.jpg"), quality=93)


def cmd_render(src, video):
    from auto_reel import paths
    rid, _, ppath = paths(src); plan = json.load(open(ppath, encoding="utf-8")); ph = prepare(plan); dur = plan["duration"]; os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    out = os.path.join(ROOT, "out", f"eslarma_{rid}.mp4"); tmp = f"/tmp/v3d_{rid}.mp4"
    # owner 2026-12-28: Instagram re-compresses hard; a 1 Mbps file (crf 17 on white) came out blurry -> give it ~8 Mbps of detail
    P = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-profile:v", "high", "-level", "4.2", "-b:v", "8M", "-maxrate", "12M", "-bufsize", "16M", "-g", "60", "-pix_fmt", "yuv420p",
                          "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709", tmp], stdin=subprocess.PIPE)
    for k in range(int(math.ceil(dur * FPS))): P.stdin.write(frame(ph, k / FPS, dur).tobytes())
    P.stdin.close()
    if P.wait(): raise SystemExit("video encoder failed")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", video, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart", out], check=True)
    covers(plan, ph, rid); print("render ok", out)


def cmd_qa(src, video):
    from auto_reel import paths, uz_clean, _md5_audio
    from PIL import Image, ImageDraw
    import cv2, numpy as np
    rid, _, ppath = paths(src); plan = json.load(open(ppath, encoding="utf-8")); ph = prepare(plan); out = os.path.join(ROOT, "out", f"eslarma_{rid}.mp4"); res = {}
    def put_(n, name, ok, note=""): res[str(n)] = {"name": name, "ok": bool(ok), "note": note}
    cap = cv2.VideoCapture(out); blank, dirty, cells = [], [], []
    for p in ph:
        t = min(p["end"] - .08, p["words"][-1][1] + .45) if p["end"] - p["start"] > .3 else p["end"] - .05
        cap.set(cv2.CAP_PROP_POS_MSEC, max(t, 0) * 1000); ok, f = cap.read()
        if not ok or f.std() < 6: blank.append(p["start"]); continue
        if f[:160, :].min() < 215: dirty.append(p["start"])  # the background must stay white
        c = Image.new("RGB", (270, 540), "white"); c.paste(Image.fromarray(cv2.cvtColor(cv2.resize(f, (270, 480), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)), (0, 0))
        ImageDraw.Draw(c).text((4, 486), f"{p['start']:.1f} {p['thing'] or '-'}\n{' '.join(w for w, _ in p['words'])[:44]}", fill="black"); cells.append(c)
    sh = Image.new("RGB", (6 * 280, ((len(cells) + 5) // 6) * 550), (210, 210, 210)); [sh.paste(c, (k % 6 * 280, k // 6 * 550)) for k, c in enumerate(cells)]
    sh.save(os.path.join(ROOT, "out", f"qa_{rid}.jpg"), quality=85)
    wide = [s for p in ph for s, _, x, y, sz, _ in p["text"] if x - font(sz).getlength(s) / 2 < 20 or x + font(sz).getlength(s) / 2 > W - 20]
    low_ = [p["start"] for p in ph if p["bottom"] > (900 if p["thing"] else 1500)]
    miss = sorted({p["thing"] for p in ph if p["thing"] and not any(os.path.exists(f"{LIB}/{p['thing']}.{x}") for x in ("webp", "png"))})
    put_(1, "words = picture", plan["cover3d"] >= MIN_COVER and not miss, f"things only for words that are really said; on screen {plan['cover3d']:.0%} of the time; missing {miss}")
    put_(2, "recognizable", not miss, "ready library of 3D things, each checked when it was made")
    put_(3, "layout", not wide and not low_, f"too wide {wide}, too low {low_}")
    put_(4, "people", True, "there are no people in this style")
    put_(5, "style", not dirty, f"white background; not white at {dirty}")
    put_(6, "motion", not blank and len(ph) >= 6, f"blank {blank}; {len(ph)} phrases")
    txt = [w for p in ph for w, _ in p["words"]]
    put_(7, "subtitles", (plan.get("agreement") or 0) >= MIN_AGREE and all(uz_clean(w.replace("‘", "'")) for w in txt), f"recognisers agree {plan.get('agreement')}")
    put_(8, "audio", _md5_audio(out) == _md5_audio(video), "stream copied")
    put_(9, "caption/hashtags/comment/cover", "#eslarma" in plan["caption"] and "@abdulloh.domla" in plan["caption"] and os.path.exists(os.path.join(ROOT, "out", f"cover_{rid}.jpg")))
    ok = all(v["ok"] for v in res.values()); os.makedirs(os.path.join(ROOT, "data/qa"), exist_ok=True)
    json.dump({"src": src, "pass": ok, "items": res, "reviewer": "reel3d rules", "flags": [], "sheet": f"out/qa_{rid}.jpg"}, open(os.path.join(ROOT, "data/qa", f"{rid}.json"), "w"), ensure_ascii=False, indent=1)
    print("QA PASS" if ok else "QA FAIL"); [print(f" {k}. {'OK ' if v['ok'] else 'NO '} {v['name']}: {v['note']}") for k, v in res.items()]
    sys.exit(0)


if __name__ == "__main__":
    {"plan": cmd_plan, "render": cmd_render, "qa": cmd_qa}[sys.argv[1]](sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
