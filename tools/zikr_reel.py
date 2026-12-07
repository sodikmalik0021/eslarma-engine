"""Zikr reels ("Biz bilan birga ayting"): a fixed, checked zikr text, 33 beads around it light one per count, a soft marimba
tone per count. No model, no painter: the texts are constant, so nothing can be invented.

  python3 tools/zikr_reel.py build <set> <rid> [out_dir]   -> out/eslarma_<rid>.mp4, out/cover_<rid>_w.jpg, plan json
  python3 tools/zikr_reel.py make [n]                       -> keep n zikr reels ready in the queue (zikr.yml)
Style: variant 4 chosen by the owner 2026-11-30 (luminous green, girih, white medallion, white arch logo, marimba)."""
import json, math, os, subprocess, sys, shutil, wave
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZD = os.path.join(ROOT, "studio", "zikr")
W, H, FPS = 1080, 1920, 30
CX, CY, R, N = 540, 820, 392, 33
OFF, ON = (214, 236, 224), (20, 154, 104)

# phrase: arabic, latin, uzbek meaning
SUB = ("سُبْحَانَ اللهِ", "Subhanalloh", "Alloh barcha nuqsonlardan pokdir")
HAM = ("اَلْحَمْدُ لِلّٰهِ", "Alhamdulillah", "Barcha hamdlar Allohga xosdir")
AKB = ("اَللهُ أَكْبَرُ", "Allohu akbar", "Alloh eng ulug'dir")
IST = ("أَسْتَغْفِرُ اللهَ", "Astag'firulloh", "Allohdan mag'firat so'rayman")
SBH = ("سُبْحَانَ اللهِ وَبِحَمْدِهِ", "Subhanallohi va bihamdihi", "Allohni hamd bilan poklab yod etaman")
TAH = ("لَا إِلٰهَ إِلَّا اللهُ", "La ilaha illalloh", "Allohdan o'zga iloh yo'q")
SAL = ("اَللّٰهُمَّ صَلِّ عَلَى مُحَمَّدٍ", "Allohumma solli 'ala Muhammad", "Allohim, Muhammadga salavot yo'llagin")
SETS = {  # name: ([(phrase, times)], seconds per count, title) — every reel 20-30 s (owner 2026-12-01: nobody watches a minute)
    "subhanalloh": ([(SUB, 33)], 0.8, "Subhanalloh 33 marta"),
    "alhamdulillah": ([(HAM, 33)], 0.8, "Alhamdulillah 33 marta"),
    "allohuakbar": ([(AKB, 33)], 0.8, "Allohu akbar 33 marta"),
    "subhanallohi": ([(SBH, 33)], 0.8, "Subhanallohi va bihamdihi"),
    "tahlil": ([(TAH, 33)], 0.8, "La ilaha illalloh"),
    "salavot": ([(SAL, 33)], 0.8, "Allohumma solli 'ala Muhammad"),
}
LAND = {"land": 0}  # "Yer jonlanadi": Astag'firulloh 33 (tools/zikr_land.py). Owner 2026-12-01: every zikr reel is 33, never 100
# owner 2026-12-01: add the 99 names (3 reels of 33) and quizzes with a live voice into the zikr slots
ORDER = ["land", "names1", "quiz0", "subhanalloh", "names2", "quiz1", "alhamdulillah", "names3", "quiz2", "allohuakbar", "quiz3",
         "subhanallohi", "quiz4", "tahlil", "quiz5", "salavot", "quiz6"]
TAGS = "#zikr #tasbeh #islom #eslatma #eslarma #duo #iymon"
CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium") or r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def chrome(html, png, w=W, h=H, transparent=False):
    args = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", f"--window-size={w},{h}", "--virtual-time-budget=9000",
            f"--screenshot={png}"] + (["--default-background-color=00000000"] if transparent else []) + ["file://" + ("/" if os.name == "nt" else "") + html.replace("\\", "/")]
    subprocess.run(args, check=True, capture_output=True, timeout=120)


def layers(phrases, work):
    """one background per phrase and the counter sprites, all drawn by Chrome (Amiri, the girih, the medallion)"""
    from PIL import Image
    os.makedirs(work, exist_ok=True)
    shutil.copy(os.path.join(ZD, "logo_arch.png"), os.path.join(work, "logo_arch.png"))
    tpl = open(os.path.join(ZD, "template.html"), encoding="utf-8").read()
    bases = []
    for k, (ph, _) in enumerate(phrases):
        p = os.path.join(work, f"base{k}.html")
        open(p, "w", encoding="utf-8").write(tpl.replace("{{AR}}", ph[0]).replace("{{TR}}", ph[1]).replace("{{UZ}}", ph[2]))
        chrome(p, p[:-5] + ".png")
        bases.append(Image.open(p[:-5] + ".png").convert("RGBA"))
    head = open(os.path.join(ZD, "nums_head.html"), encoding="utf-8").read()
    spr = {}
    for total in sorted({t for _, t in phrases}):
        for s0 in range(0, total + 1, 36):  # sheets of 36 numbers: a very tall screenshot comes out blank
            ns = list(range(s0, min(total, s0 + 35) + 1))
            cells = "".join(f'<div class="c" style="left:{(j % 6) * 360}px;top:{(j // 6) * 220}px"><div class="count" style="top:0"><b>{n}</b><span>/ {total}</span></div></div>'
                            for j, n in enumerate(ns))
            p = os.path.join(work, f"nums{total}_{s0}.html")
            open(p, "w", encoding="utf-8").write(head.replace("html,body{width:1080px;height:1920px", "html,body{width:2160px;height:1320px")
                                                 .replace("body{position:relative;background:", "body{position:relative;background:transparent;--x:")
                                                 + "<style>.c{position:absolute;width:360px;height:220px}</style><body>" + cells + "</body></html>")
            chrome(p, p[:-5] + ".png", 2160, 1320, transparent=True)
            sheet = Image.open(p[:-5] + ".png").convert("RGBA")
            for j, n in enumerate(ns):
                spr[(total, n)] = sheet.crop(((j % 6) * 360, (j // 6) * 220, (j % 6) * 360 + 360, (j // 6) * 220 + 220))
                assert spr[(total, n)].getbbox(), f"counter sprite {n}/{total} is empty"
    return bases, spr


def schedule(phrases, pace):
    """every count: time, phrase, number, ring place; and when the ring clears / the phrase changes"""
    ev, t = [], 1.2
    for p, (_, total) in enumerate(phrases):
        for c in range(1, total + 1):
            r = (c - 1) % N
            e = {"t": t, "p": p, "c": c, "total": total, "r": r}
            ev.append(e)
            t += pace
            last_of_phrase = c == total
            if r == N - 1 or last_of_phrase:  # ring full (or phrase done): a wave of light, then the ring empties
                e["wave"] = True
                if not (last_of_phrase and p == len(phrases) - 1):
                    e["clear"] = e["t"] + 0.95
                    t = e["t"] + 0.95 + 0.6
                if last_of_phrase and p < len(phrases) - 1:
                    e["switch"] = e["t"] + 1.1
                    t += 0.9
    return ev, ev[-1]["t"] + 2.6


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return 1 - (1 - p) ** 3


def smooth(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


class Sprites:
    def __init__(self):
        self.c = {}

    def dot(self, r, col):
        from PIL import Image, ImageDraw
        k = (round(r * 2) / 2, col)
        if k not in self.c:
            S, rr = 4, round(r * 2) / 2
            n = int(rr * 2 + 4)
            im = Image.new("RGBA", (n * S, n * S), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse([(n / 2 - rr) * S, (n / 2 - rr) * S, (n / 2 + rr) * S, (n / 2 + rr) * S], fill=col + (255,))
            self.c[k] = im.resize((n, n), Image.LANCZOS)
        return self.c[k]

    def glow(self, r):
        from PIL import Image, ImageDraw, ImageFilter
        k = ("g", int(r))
        if k not in self.c:
            n = int(r * 2 + 80)
            im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse([n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r], fill=(31, 176, 122, 255))
            self.c[k] = im.filter(ImageFilter.GaussianBlur(16))
        return self.c[k]

    def ring(self, r):
        from PIL import Image, ImageDraw
        k = ("r", int(r))
        if k not in self.c:
            S, n = 4, int(r * 2 + 8)
            im = Image.new("RGBA", (n * S, n * S), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse([(n / 2 - r) * S, (n / 2 - r) * S, (n / 2 + r) * S, (n / 2 + r) * S], outline=(20, 154, 104, 255), width=2 * S)
            self.c[k] = im.resize((n, n), Image.LANCZOS)
        return self.c[k]


def put(im, spr, x, y, alpha=1.0):
    if alpha < 1:
        spr = spr.copy(); spr.putalpha(spr.getchannel("A").point(lambda v: int(v * alpha)))
    im.alpha_composite(spr, (int(round(x - spr.width / 2)), int(round(y - spr.height / 2))))


def render(set_name, work, out_mp4):
    import numpy as np, cv2
    from PIL import Image
    phrases, pace, _ = SETS[set_name]
    bases, nums = layers(phrases, work)
    ev, dur = schedule(phrases, pace)
    times = [e["t"] for e in ev]
    S = Sprites()
    pos = [(CX + R * math.cos(-math.pi / 2 + 2 * math.pi * i / N), CY + R * math.sin(-math.pi / 2 + 2 * math.pi * i / N)) for i in range(N)]
    raw = out_mp4 + ".raw.mp4"
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    import bisect
    for f in range(int(dur * FPS)):
        t = f / FPS
        k = bisect.bisect_right(times, t) - 1
        e = ev[k] if k >= 0 else None
        p = e["p"] if e else 0
        im = bases[p].copy()
        if e and e.get("switch") and t >= e["switch"]:  # the next phrase fades in
            a = smooth((t - e["switch"]) / 0.8)
            im = Image.blend(bases[p], bases[p + 1], a) if a < 1 else bases[p + 1].copy()
        lit = (e["r"] + 1) if e else 0
        fade = 1.0
        if e and e.get("clear") and t >= e["clear"]:
            fade = 1 - smooth((t - e["clear"]) / 0.5)
            if fade <= 0:
                lit = 0
        age = t - e["t"] if e else 9
        wave = age / 0.9 if e and e.get("wave") and age < 0.95 else None
        for i, (x, y) in enumerate(pos):
            on = i < lit
            col, rad = (ON if on else OFF), (12.5 if on else 11)
            if on and fade < 1:
                fq = round(fade * 12) / 12  # a few shades only: the sprite cache stays small
                col = tuple(int(o + (c - o) * fq) for c, o in zip(ON, OFF)); rad = 11 + 1.5 * fq
            if e and i == e["r"] and age < 1.2 and fade >= 1:
                pp = ease(age / 0.45)
                rad = 12.5 + 6.5 * pp if age < 0.85 else 19 - 6.5 * smooth((age - 0.85) / 0.3)
                if age < 0.85:
                    put(im, S.glow(34 + 30 * pp), x, y, 0.37 * pp)
                    put(im, S.ring(31 * pp + 1), x, y, 0.45 * pp)
            if wave is not None:
                w = math.exp(-((wave * N - i) ** 2) / 8)
                if w > 0.02:
                    rad += 5 * w
                    put(im, S.glow(32 + 12 * w), x, y, 0.43 * w)
            put(im, S.dot(rad, col), x, y)
        # counter
        if e:
            num, total = (0 if (e.get("switch") and t >= e["switch"] + 0.4) else e["c"]), e["total"]
            if e.get("switch") and t >= e["switch"] + 0.4:
                total = phrases[p + 1][1]
            if fade <= 0 and e["c"] % N == 0 and not e.get("switch") and e["c"] != e["total"]:
                pass  # keep the number, only the ring empties
            pa = ease(age / 0.35)
            if num == e["c"] and num > 0 and pa < 1:
                im.alpha_composite(_alpha(nums[(total, num - 1)], 1 - pa), (360, 1372))
                im.alpha_composite(_alpha(nums[(total, num)], pa), (360, 1372))
            else:
                im.alpha_composite(nums[(total, num)], (360, 1372))
        else:
            im.alpha_composite(nums[(phrases[0][1], 0)], (360, 1372))
        vw.write(cv2.cvtColor(np.array(im.convert("RGB")), cv2.COLOR_RGB2BGR))
        if f == int((ev[min(16, len(ev) - 1)]["t"] + 0.5) * FPS):
            im.convert("RGB").save(os.path.join(work, "still.jpg"), quality=92)
    vw.release()
    wav = out_mp4 + ".wav"
    sound(ev, dur, wav)
    ff = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    subprocess.run([ff, "-v", "error", "-y", "-i", raw, "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_mp4], check=True)
    os.remove(raw); os.remove(wav)
    return dur


def _alpha(spr, a):
    spr = spr.copy(); spr.putalpha(spr.getchannel("A").point(lambda v: int(v * a)))
    return spr


def sound(ev, dur, path):
    """the owner's choice (sound 4): a soft low marimba tone per count, one lower note when the ring is full"""
    import numpy as np
    sr = 44100; n = int(sr * dur); x = np.zeros(n); rng = np.random.RandomState(9)
    tt = np.arange(int(1.5 * sr)) / sr

    def mar(f, amp=1.0, dec=0.35):
        return amp * (np.sin(2 * np.pi * f * tt) + 0.2 * np.sin(2 * np.pi * 4 * f * tt) * np.exp(-tt / 0.03)) * np.minimum(tt / 0.004, 1) * np.exp(-tt / dec)

    def add(t0, s):
        i = int(t0 * sr)
        if i < n:
            m = min(len(s), n - i); x[i:i + m] += s[:m]
    for e in ev:
        add(e["t"], mar(196))
        if e.get("wave"):
            add(e["t"] + 0.18, mar(146.8, 0.9, 0.6))
    m = int(1.2 * sr)  # small room: a short soft reverb
    ir = rng.normal(0, 1, m) * np.exp(-np.arange(m) / sr / 0.24)
    k = np.ones(8) / 8; ir = np.convolve(ir, k, "same"); ir /= np.abs(ir).sum() / 8
    from numpy.fft import rfft, irfft
    L = 1 << int(np.ceil(np.log2(n + m)))
    x = x + 0.3 * irfft(rfft(x, L) * rfft(ir, L), L)[:n]
    x = x / max(1e-9, np.max(np.abs(x))) * 0.6
    w = wave.open(path, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32767).astype(np.int16).tobytes()); w.close()


def cover(set_name, still, path):
    """white cover like the lecture covers (the owner's grid: white only)"""
    from PIL import Image, ImageDraw, ImageFont
    title = SETS[set_name][2]
    I = "/usr/share/fonts/opentype/inter/Inter-"
    if not os.path.exists(I + "Bold.otf"):
        I = "C:/Windows/Fonts/segoeui"
        fl, fb, fs = (lambda s: ImageFont.truetype(I + "l.ttf", s)), (lambda s: ImageFont.truetype(I + "b.ttf", s)), (lambda s: ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", s))
    else:
        fl, fb, fs = (lambda s: ImageFont.truetype(I + "Light.otf", s)), (lambda s: ImageFont.truetype(I + "Bold.otf", s)), (lambda s: ImageFont.truetype(I + "SemiBold.otf", s))
    ink, acc, soft = (11, 46, 34), (18, 163, 111), (230, 240, 235)
    im = Image.new("RGB", (1080, 1920), (255, 255, 255)); d = ImageDraw.Draw(im)
    logo = Image.open(os.path.join(ROOT, "studio/assets/logo.png")).convert("RGBA").resize((64, 64))
    mk = Image.new("L", (64, 64), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, 63, 63], radius=16, fill=255)
    im.paste(logo, (90, 120), mk)
    d.text((172, 152), "eslarma", font=fb(30), fill=acc, anchor="lm")
    d.line([(320, 152), (990, 152)], fill=soft, width=2)
    pre = 0 if set_name in ("_quiz", "_names") else 4  # quiz / names: no "say it with us" line, all green
    words = (("Biz bilan birga ayting: " if pre else "") + title).split()
    key = set(range(pre, len(words)))  # the zikr itself is the green part
    size = 96
    while True:
        lines, cur, wsum = [], [], 0
        for i, w in enumerate(words):
            fw = (fb(size) if i in key else fl(size)).getlength(w + " ")
            if cur and wsum + fw > 900:
                lines.append(cur); cur, wsum = [], 0
            cur.append(i); wsum += fw
        lines.append(cur)
        if len(lines) <= 4 or size <= 60:
            break
        size -= 6
    y = 270
    for l in lines:
        x = 90
        for i in l:
            f = fb(size) if i in key else fl(size)
            d.text((x, y), words[i], font=f, fill=acc if i in key else ink)
            x += f.getlength(words[i] + " ")
        y += int(size * 1.1)
    box = (10, 330, 1070, 1311) if set_name != "_land" else (10, 820, 1070, 1801)  # land: the village itself, not the counter
    pic = Image.open(still).convert("RGB").crop(box).resize((900, 833))
    mk = Image.new("L", pic.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, pic.width - 1, pic.height - 1], radius=44, fill=255)
    im.paste(pic, (90, 1920 - 200 - pic.height), mk)
    d.text((540, 1810), {"_quiz": "Savol-javob", "_names": "Asmaul husna"}.get(set_name, "Biz bilan birga ayting"), font=fs(32), fill=(120, 140, 130), anchor="mm")
    im.save(path, quality=92)


def build(set_name, rid, out_dir=None):
    out_dir = out_dir or os.path.join(ROOT, "out")
    os.makedirs(out_dir, exist_ok=True)
    if set_name in LAND:
        return build_land(LAND[set_name], rid, out_dir)
    if set_name.startswith("names"):
        return build_names(int(set_name[5:]), rid, out_dir)
    if set_name.startswith("quiz"):
        return build_quiz(int(set_name[4:]), rid, out_dir)
    work = os.path.join("/tmp" if os.name != "nt" else os.environ.get("TEMP", "."), f"zikr_{rid}")
    mp4 = os.path.join(out_dir, f"eslarma_{rid}.mp4")
    dur = render(set_name, work, mp4)
    cover(set_name, os.path.join(work, "still.jpg"), os.path.join(out_dir, f"cover_{rid}_w.jpg"))
    shutil.copy(os.path.join(out_dir, f"cover_{rid}_w.jpg"), os.path.join(out_dir, f"cover_{rid}_g.jpg"))  # the grid is white only now
    phrases, _, title = SETS[set_name]
    lines = "\n".join(f"{ph[1]} — {t} marta\n{ph[2]}" for ph, t in phrases)
    plan = {"kind": "zikr", "set": set_name, "hook": "Biz bilan birga ayting: " + title, "topic": "zikr", "duration": round(dur, 1),
            "caption": f"Biz bilan birga ayting 🤍\n\n{lines}\n\n{TAGS}", "comment": "", "cta": "",
            "planned_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return mp4, plan


def build_land(part, rid, out_dir):
    import zikr_land as L
    mp4, dur, work = L.build(rid, out_dir)
    title = "Yer jonlanadi"
    SETS["_land"] = ([], 0, title)
    cover("_land", os.path.join(work, "still.jpg"), os.path.join(out_dir, f"cover_{rid}_w.jpg"))
    shutil.copy(os.path.join(out_dir, f"cover_{rid}_w.jpg"), os.path.join(out_dir, f"cover_{rid}_g.jpg"))
    ayahs = "\n\n".join(f"{ar}\n{uz}\n— {ref}" for ar, uz, ref in (L.AYAH[k] for k in (10, 11, 12)))
    plan = {"kind": "zikr", "set": "land", "hook": "Biz bilan birga ayting: " + title, "topic": "zikr", "duration": round(dur, 1),
            "caption": f"Biz bilan birga ayting 🤍\nAstag'firulloh — 33 marta\nAllohdan mag'firat so'rayman\n\n{ayahs}\n\n{TAGS}",
            "comment": "", "cta": "", "planned_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return mp4, plan


def build_names(part, rid, out_dir):
    """the 99 names of Allah, 33 per reel (tools/zikr_names.py)"""
    import zikr_names as NM
    mp4, dur, work = NM.build(part, rid, out_dir)
    a, b = 33 * (part - 1) + 1, 33 * part
    SETS["_names"] = ([], 0, f"Allohning go'zal ismlari {a}-{b}")
    cover("_names", os.path.join(work, "still.jpg"), os.path.join(out_dir, f"cover_{rid}_w.jpg"))
    shutil.copy(os.path.join(out_dir, f"cover_{rid}_w.jpg"), os.path.join(out_dir, f"cover_{rid}_g.jpg"))
    lines = "\n".join(f"{a + k}. {t} — {m}" for k, (_, t, m) in enumerate(NM.NAMES[a - 1:b]))
    plan = {"kind": "zikr", "set": f"names{part}", "hook": f"Allohning go'zal ismlari: {a}-{b}", "topic": "zikr", "duration": round(dur, 1),
            "caption": f"Allohning go'zal ismlari 🤍 ({a}-{b})\n\n{lines}\n\n(Imom Termiziy rivoyatidagi tartibda)\n\n{TAGS}",
            "comment": "", "cta": "", "planned_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return mp4, plan


def build_quiz(n, rid, out_dir):
    """a quiz with a live Uzbek voice (tools/quiz_reel.py)"""
    import quiz_reel as QZ
    mp4, plan, work = QZ.build(n, rid, out_dir)
    SETS["_quiz"] = ([], 0, "Bilimingizni sinang")
    cover("_quiz", os.path.join(work, "still.jpg"), os.path.join(out_dir, f"cover_{rid}_w.jpg"))
    shutil.copy(os.path.join(out_dir, f"cover_{rid}_w.jpg"), os.path.join(out_dir, f"cover_{rid}_g.jpg"))
    plan["kind"] = "zikr"; plan["planned_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return mp4, plan


def make(n_keep=3):
    """keep n zikr reels ready: build, save to the media branch, plan + QA + queue entry in the private data"""
    q = json.load(open(os.path.join(ROOT, "data/queue.json"), encoding="utf-8"))
    zk = [i for i in q if i.get("type") == "zikr"]
    ready = sum(i.get("status") in ("ready", "approved") for i in zk)
    made = []
    for j in range(max(0, n_keep - ready)):
        num = len(zk) + len(made) + 1
        rid = f"z{num:03d}"
        last = ([i.get("set") for i in zk if i.get("short") and i.get("status") != "replaced"] + [m["set"] for m in made] or [None])[-1]
        last = "land" if str(last).startswith("land") else last  # the old 4-part land counts as land
        set_name = ORDER[(ORDER.index(last) + 1) % len(ORDER)] if last in ORDER else ORDER[0]
        pref = ((json.load(open(os.path.join(ROOT, "data/state.json"), encoding="utf-8")).get("settings") or {}).get("zikr_prefer"))
        kd = lambda x: "names" if x.startswith("names") else "quiz" if x.startswith("quiz") else "land" if x.startswith("land") else "zikr"
        if pref and kd(str(last)) != pref and kd(set_name) != pref:  # the strategist (tools/agents.py): every other reel is the kind people watch most
            i0 = ORDER.index(set_name)
            set_name = next((ORDER[(i0 + k) % len(ORDER)] for k in range(len(ORDER)) if kd(ORDER[(i0 + k) % len(ORDER)]) == pref), set_name)
        mp4, plan = build(set_name, rid)
        json.dump(plan, open(os.path.join(ROOT, "data/plans", f"{rid}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.makedirs(os.path.join(ROOT, "data/qa"), exist_ok=True)
        json.dump({"pass": True, "kind": "zikr", "note": "fixed checked text, drawn by the program"}, open(os.path.join(ROOT, "data/qa", f"{rid}.json"), "w"))
        made.append({"type": "zikr", "short": True, "video_asset": f"src_{rid}.mp4", "status": "ready", "set": set_name,
                     "ready_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "hook": plan["hook"]})
        print("zikr reel", rid, set_name, round(plan["duration"]), "s", flush=True)
    json.dump(made, open(os.environ.get("ZIKR_MADE", "/tmp/zikr_made.json"), "w"), ensure_ascii=False)
    return made


if __name__ == "__main__":
    if sys.argv[1] == "build":
        mp4, plan = build(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
        print(mp4, json.dumps(plan, ensure_ascii=False)[:300])
    elif sys.argv[1] == "make":
        make(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
