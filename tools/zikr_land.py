"""Zikr reel "Yer jonlanadi": Astag'firulloh 100 times, and with every count a dry Uzbek village comes back to life —
rain (Nuh 11), gardens (Nuh 12), rivers (Nuh 12), forgiveness. Owner's idea 2026-12-01. Texts: Quran (quran-simple) and the
Uzbek translation of Muhammad Sodiq Muhammad Yusuf (uz.sodik, written in Latin here); nothing is invented.

  python3 tools/zikr_land.py <rid> [out_dir]"""
import math, os, random, shutil, subprocess, sys, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
W, H, FPS, PACE, TOTAL = 1080, 1920, 30, 0.85, 100

AYAH = {
    10: ("فَقُلْتُ اسْتَغْفِرُوا رَبَّكُمْ إِنَّهُ كَانَ غَفَّارًا", "«Robbingizga istig'for ayting, albatta U gunohlarni ko'plab mag'firat qiluvchidir»", "Nuh surasi, 10-oyat"),
    11: ("يُرْسِلِ السَّمَاءَ عَلَيْكُمْ مِدْرَارًا", "«U Zot osmondan ustingizga ketma-ket (baraka yomg'irini) yuboradir»", "Nuh surasi, 11-oyat"),
    12: ("وَيَجْعَلْ لَكُمْ جَنَّاتٍ وَيَجْعَلْ لَكُمْ أَنْهَارًا", "«...va sizlarga bog'u rog'lar hamda anhorlarni beradir»", "Nuh surasi, 12-oyat"),
}
CARDS = [(1, 8, 10), (18, 30, 11), (42, 56, 12), (68, 76, 12)]   # counts during which an ayah card is shown
STEPS = [(25, "Yomg'ir"), (50, "Bog'lar"), (75, "Anhorlar"), (100, "Mag'firat")]


def mix(a, b, t):
    t = min(max(t, 0.0), 1.0)
    return "#%02x%02x%02x" % tuple(int(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (1, 3, 5))


def ramp(p, a, b):
    return min(max((p - a) / (b - a), 0.0), 1.0)


R = random.Random(7)
FLOWERS = []
for _ in range(420):  # fixed places: a flower that appeared stays where it is
    y = R.uniform(1060, 1900); x = R.uniform(20, 1060)
    FLOWERS.append((x, y, R.uniform(0.42, 0.98), R.choice(["#f4f1ea", "#f7d35c", "#e8879c", "#c9a3e6", "#ffffff", "#d94a3a"]), R.uniform(0.7, 1.3)))
GRASS = [(R.uniform(0, 1080), R.uniform(1000, 1920), R.uniform(0.25, 0.7)) for _ in range(260)]
TREES = [(150, 1065, 1.0), (930, 1075, 1.05), (60, 1330, 1.35), (1010, 1350, 1.4), (300, 1010, 0.6), (800, 1012, 0.62)]


def stream_path():
    return "M540,1215 C560,1330 470,1420 500,1540 C530,1650 420,1760 380,1930"


def tree(x, y, s, p, k):
    leaf = ramp(p, 0.35 + 0.03 * k, 0.6 + 0.03 * k); bloom = ramp(p, 0.55 + 0.02 * k, 0.8)
    trunk = "#6b4a33"
    br = (f'<path d="M{x},{y} L{x},{y - 120 * s}" stroke="{trunk}" stroke-width="{12 * s}" stroke-linecap="round"/>'
          f'<path d="M{x},{y - 70 * s} L{x - 55 * s},{y - 150 * s} M{x},{y - 95 * s} L{x + 60 * s},{y - 165 * s} M{x},{y - 120 * s} L{x - 10 * s},{y - 190 * s}" '
          f'stroke="{trunk}" stroke-width="{6 * s}" stroke-linecap="round" fill="none"/>')
    if leaf <= 0:
        return br
    g = ""
    rr = random.Random(k * 13)
    for j in range(16):
        cx, cy = x + rr.uniform(-80, 80) * s, y - rr.uniform(110, 210) * s
        r = rr.uniform(26, 42) * s * leaf
        g += f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r:.1f}" fill="{rr.choice(["#5f9e4f", "#6fae5a", "#7fbe66", "#4f8f45"])}" opacity="{0.92 * leaf:.2f}"/>'
    for j in range(int(26 * bloom)):
        cx, cy = x + rr.uniform(-85, 85) * s, y - rr.uniform(105, 215) * s
        g += f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{5.5 * s:.1f}" fill="{rr.choice(["#fbe3ea", "#f6c6d4", "#ffffff"])}"/>'
    return br + g


def poplar(x, y, h, p):
    c = mix("#9b8a6c", "#5f9a55", ramp(p, 0.4, 0.65))
    return f'<ellipse cx="{x}" cy="{y - h / 2}" rx="{h * 0.12:.0f}" ry="{h / 2:.0f}" fill="{c}"/><rect x="{x - 3}" y="{y - 8}" width="6" height="10" fill="#6b4a33"/>'


def scene(n):
    p = n / TOTAL
    rain = ramp(p, 0.08, 0.16) * (1 - ramp(p, 0.34, 0.42))
    clear = ramp(p, 0.36, 0.55)
    s_top = mix(mix("#d8c19a", "#8e939c", rain), "#86bfe3", clear)
    s_bot = mix(mix("#efe0c2", "#b9bcc1", rain), "#e4f2f6", clear)
    gold = ramp(p, 0.94, 1.0)
    ground = mix("#c9a877", "#8cc06a", ramp(p, 0.3, 0.6))
    green_r = 40 + 1500 * ramp(p, 0.22, 0.62) ** 1.3
    cracks = 1 - ramp(p, 0.2, 0.45)
    water = ramp(p, 0.06, 0.3)
    flow = ramp(p, 0.3, 0.75)
    o = [f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{s_top}"/><stop offset="1" stop-color="{s_bot}"/></linearGradient>'
         f'<radialGradient id="sun"><stop offset="0" stop-color="#fff6d8" stop-opacity="{0.9 * clear:.2f}"/><stop offset="1" stop-color="#fff6d8" stop-opacity="0"/></radialGradient>'
         f'<radialGradient id="grn" cx="540" cy="1190" r="{green_r:.0f}" gradientUnits="userSpaceOnUse"><stop offset="0.55" stop-color="#8cc06a"/><stop offset="1" stop-color="#8cc06a" stop-opacity="0"/></radialGradient>'
         '<filter id="soft"><feGaussianBlur stdDeviation="6"/></filter><filter id="cl"><feGaussianBlur stdDeviation="9"/></filter></defs>',
         f'<rect width="1080" height="1920" fill="url(#sky)"/>',
         f'<circle cx="820" cy="760" r="{260 + 80 * gold:.0f}" fill="url(#sun)"/><circle cx="820" cy="760" r="46" fill="#fff3c4" opacity="{clear:.2f}"/>']
    # mountains + far hills
    o.append(f'<path d="M0,900 L120,800 L230,860 L360,760 L470,850 L600,740 L720,830 L850,770 L960,840 L1080,790 L1080,1000 L0,1000Z" fill="{mix("#b9a58a", "#8fa7b8", clear)}"/>')
    o.append(f'<path d="M0,960 C200,900 400,950 540,930 C700,905 880,950 1080,925 L1080,1010 L0,1010Z" fill="{mix("#b8976a", "#7fae68", ramp(p, 0.35, 0.65))}"/>')
    # far village: flat-roof mud houses and poplar rows
    for i, x in enumerate(range(80, 1080, 95)):
        o.append(poplar(x + (i % 3) * 12, 1000, 70 + (i * 37) % 40, p))
    mc = mix("#c9ab82", "#d8c7a8", clear)  # a far mosque with a minaret: the village is Uzbek
    o.append(f'<rect x="586" y="890" width="22" height="118" fill="{mc}"/><rect x="580" y="884" width="34" height="10" fill="#b89a74"/>'
             f'<path d="M586,884 Q597,860 608,884Z" fill="{mix("#8fb3a9", "#4f9e93", clear)}"/>'
             f'<rect x="620" y="960" width="90" height="48" fill="{mc}"/><path d="M630,962 Q665,912 700,962Z" fill="{mix("#8fb3a9", "#4f9e93", clear)}"/>')
    for x in (230, 330, 760, 860):
        o.append(f'<rect x="{x}" y="975" width="70" height="32" fill="#d9c09a"/><rect x="{x - 4}" y="970" width="78" height="7" fill="#b89a74"/><rect x="{x + 28}" y="988" width="12" height="19" fill="#8a6a4c"/>')
    # ground, cracks, green spreading from the pond
    o.append(f'<rect y="1000" width="1080" height="920" fill="{ground}"/>')
    o.append(f'<rect y="1000" width="1080" height="920" fill="url(#grn)"/>')
    if cracks > 0:
        rc = random.Random(3)
        d = ""
        for _ in range(40):
            x, y = rc.uniform(0, 1080), rc.uniform(1040, 1900)
            d += f"M{x:.0f},{y:.0f} l{rc.uniform(-40, 40):.0f},{rc.uniform(-8, 12):.0f} l{rc.uniform(-30, 30):.0f},{rc.uniform(-6, 10):.0f} "
        o.append(f'<path d="{d}" stroke="#9b7b52" stroke-width="3" fill="none" opacity="{cracks:.2f}"/>')
    for x, y, t in GRASS:
        a = ramp(p, t, t + 0.12)
        if a > 0:
            o.append(f'<path d="M{x:.0f},{y:.0f} l-6,-{22 * a:.0f} M{x:.0f},{y:.0f} l2,-{28 * a:.0f} M{x:.0f},{y:.0f} l8,-{20 * a:.0f}" stroke="#5f9e4f" stroke-width="3" stroke-linecap="round"/>')
    # the stream (anhor) grows out of the hovuz
    if flow > 0:
        L = 900
        o.append(f'<path d="{stream_path()}" stroke="#7fb9d9" stroke-width="{34 + 10 * flow:.0f}" fill="none" stroke-linecap="round" stroke-dasharray="{L * flow:.0f} 2000"/>')
        o.append(f'<path d="{stream_path()}" stroke="#b9e0f2" stroke-width="8" fill="none" stroke-linecap="round" stroke-dasharray="{L * flow:.0f} 2000" opacity=".7"/>')
    # hovuz with stone rim
    o.append('<ellipse cx="540" cy="1195" rx="250" ry="72" fill="#a8a196"/><ellipse cx="540" cy="1190" rx="226" ry="60" fill="#6e5a46"/>')
    if water > 0:
        o.append(f'<ellipse cx="540" cy="1190" rx="{226 * (0.55 + 0.45 * water):.0f}" ry="{60 * (0.55 + 0.45 * water):.0f}" fill="#6fb0d6" opacity="{0.4 + 0.6 * water:.2f}"/>'
                 f'<ellipse cx="500" cy="1180" rx="{90 * water:.0f}" ry="{10 * water:.0f}" fill="#d6eef8" opacity=".6"/>')
    # trees: bare, then leaves, then apricot blossom
    for k, (x, y, s) in enumerate(TREES):
        o.append(tree(x, y, s, p, k))
    for x, y, t, c, s in FLOWERS:
        a = ramp(p, t, t + 0.05)
        if a > 0 and math.hypot(x - 540, (y - 1190) * 1.6) < green_r * 1.1 and not (abs(y - 1190) < 80 and abs(x - 540) < 270):
            r = 6 * s * a
            o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r:.1f}" fill="{c}"/><circle cx="{x:.0f}" cy="{y:.0f}" r="{r * 0.35:.1f}" fill="#f3c03c"/>')
    if p > 0.8:  # birds return
        for i, (x, y) in enumerate([(300, 820), (340, 805), (380, 830), (700, 700), (735, 690)]):
            o.append(f'<path d="M{x},{y} q10,-10 20,0 q10,-10 20,0" stroke="#4a4038" stroke-width="3" fill="none" opacity="{ramp(p, 0.8, 0.9):.2f}"/>')
    if rain > 0:  # heavy clouds over the village
        for cx, cy, r in ((200, 820, 110), (330, 800, 130), (520, 815, 125), (700, 805, 140), (880, 820, 115)):
            o.append(f'<g filter="url(#cl)" opacity="{0.9 * rain:.2f}"><ellipse cx="{cx}" cy="{cy}" rx="{r * 1.3}" ry="{r * 0.55}" fill="#8f949c"/>'
                     f'<circle cx="{cx - r * 0.4}" cy="{cy - r * 0.25}" r="{r * 0.5}" fill="#a3a8af"/><circle cx="{cx + r * 0.3}" cy="{cy - r * 0.35}" r="{r * 0.6}" fill="#9a9fa6"/></g>')
    return "".join(o)


PART = None  # 1..4: the reel is cut into 4 short parts of 25 counts (owner: nobody watches a minute)


def ui(n):
    p = n / TOTAL
    card = next((c for a, b, c in CARDS if a <= n <= b), None)
    bar = "".join(f'<div class="ms" style="left:{880 * v / 100 - 60}px"><i class="{"on" if n >= v else ""}"></i><span>{t}</span></div>' for v, t in STEPS)
    c = ""
    if card:
        ar, uz, ref = AYAH[card]
        c = f'<div class="card"><div class="car">{ar}</div><div class="cuz">{uz}</div><div class="cref">{ref}</div></div>'
    end = ""
    if n == TOTAL:
        end = ('<div class="end"><b>100 marta.</b><div>Payg\'ambarimiz <span style="font-family:Amiri">ﷺ</span> kuniga yuz marta Allohga tavba qilar edilar.</div>'
               '<small>Imom Muslim rivoyati</small></div>')
    return (f'<div class="k">BIZ BILAN BIRGA AYTING</div><div class="ar">أَسْتَغْفِرُ اللهَ</div><div class="tr">Astag\'firulloh · Allohdan mag\'firat so\'rayman</div>'
            f'<div class="cnt"><b>{n}</b><span>/ 100</span></div><div class="bar"><div class="fill" style="width:{880 * p:.0f}px"></div>{bar}</div>{c}{end}'
            + (f'<div class="part">{PART}-qism · 4</div>' if PART else '') + '<img class="logo" src="logo_arch.png">')


CSS = """<link href="https://fonts.googleapis.com/css2?family=Amiri&family=Manrope:wght@500;600;700&display=block" rel="stylesheet"><style>
*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;font-family:Manrope}
svg{position:absolute;inset:0}
.k{position:absolute;top:118px;width:100%;text-align:center;font:700 24px Manrope;letter-spacing:.4em;color:#1f3a2c;opacity:.75}
.ar{position:absolute;top:175px;width:100%;text-align:center;font:400 120px/1.5 Amiri;color:#10301f;direction:rtl}
.tr{position:absolute;top:385px;width:100%;text-align:center;font:600 30px Manrope;color:#1f3a2c}
.cnt{position:absolute;top:430px;width:100%;display:flex;justify-content:center;align-items:baseline;gap:12px;font-family:Amiri;color:#10301f}
.cnt b{font-weight:400;font-size:110px;line-height:1.2}.cnt span{font-size:40px;opacity:.75}
.bar{position:absolute;top:585px;left:100px;width:880px;height:8px;border-radius:4px;background:rgba(255,255,255,.55)}
.fill{height:8px;border-radius:4px;background:#149a68}
.ms{position:absolute;top:-8px;width:120px;text-align:center}.ms i{display:block;margin:0 auto;width:24px;height:24px;border-radius:50%;background:#fff;border:3px solid #cfe9dc}
.ms i.on{background:#149a68;border-color:#e9f6ef}.ms span{display:block;margin-top:8px;font:700 21px Manrope;color:#1f3a2c;letter-spacing:.03em}
.card{position:absolute;top:690px;left:90px;width:900px;padding:30px 40px;border-radius:30px;background:rgba(255,255,255,.93);box-shadow:0 20px 50px rgba(20,40,30,.18);text-align:center}
.car{font:400 56px/1.6 Amiri;color:#10301f;direction:rtl}.cuz{font:600 30px/1.35 Manrope;color:#1f3a2c;margin-top:6px}.cref{font:700 20px Manrope;letter-spacing:.15em;color:#149a68;margin-top:12px;text-transform:uppercase}
.end{position:absolute;top:680px;left:90px;width:900px;padding:40px;border-radius:30px;background:rgba(255,255,255,.93);text-align:center;color:#10301f}
.end b{display:block;font:400 76px Amiri}.end div{font:600 32px/1.4 Manrope;margin-top:8px}.end small{display:block;margin-top:14px;font:700 20px Manrope;letter-spacing:.15em;color:#149a68;text-transform:uppercase}
.part{position:absolute;top:650px;width:100%;text-align:center;font:700 22px Manrope;letter-spacing:.25em;color:#1f3a2c;opacity:.7}
.logo{position:absolute;left:50%;top:1760px;height:80px;transform:translateX(-50%);filter:drop-shadow(0 3px 8px rgba(0,0,0,.35))}
</style>"""


def page(n):
    return f'<!doctype html><html><head><meta charset="utf-8">{CSS}</head><body><svg width="1080" height="1920" viewBox="0 0 1080 1920">{scene(n)}</svg>{ui(n)}</body></html>'


def render_states(work, n0=0, n1=TOTAL):
    import zikr_reel as Z
    os.makedirs(work, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "studio", "zikr", "logo_arch.png"), os.path.join(work, "logo_arch.png"))
    for n in range(n0, n1 + 1):
        p = os.path.join(work, f"s{n:03d}.html")
        open(p, "w", encoding="utf-8").write(page(n))
        Z.chrome(p, p[:-5] + ".png")
    print("states rendered", flush=True)


def build(rid, out_dir, part=None):
    import cv2
    import zikr_reel as Z
    global PART
    PART = part
    n0, n1 = (25 * (part - 1), 25 * part) if part else (0, TOTAL)
    work = os.path.join("/tmp" if os.name != "nt" else os.environ.get("TEMP", "."), f"land_{rid}")
    render_states(work, n0, n1)
    times = [1.2 + PACE * k for k in range(n1 - n0)]
    dur = times[-1] + (4.5 if n1 == TOTAL else 2.2)
    st = {}

    def S(n):
        if n not in st:
            st.clear() if len(st) > 3 else None
            st[n] = cv2.imread(os.path.join(work, f"s{n:03d}.png")).astype(np.float32)
        return st[n]
    rng = np.random.RandomState(5)
    drops = [(rng.uniform(0, W), rng.uniform(-H, H), rng.uniform(26, 40)) for _ in range(260)]
    raw = os.path.join(work, "raw.mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for f in range(int(dur * FPS)):
        t = f / FPS
        k = sum(t >= x for x in times)
        last = times[k - 1] if k else 0
        n = n0 + k
        a = min(max((t - last) / 0.45, 0), 1) if k else 1
        fr = S(n) if a >= 1 or k == 0 else S(n - 1) * (1 - a) + S(n) * a
        z = 1.0 + 0.05 * t / dur  # a slow push in over the whole reel
        fr = cv2.resize(fr, None, fx=z, fy=z, interpolation=cv2.INTER_LINEAR)
        y0, x0 = (fr.shape[0] - H) // 2, (fr.shape[1] - W) // 2
        fr = fr[y0:y0 + H, x0:x0 + W].copy()
        p = n / TOTAL
        rain = min(max((p - 0.08) / 0.08, 0), 1) * (1 - min(max((p - 0.34) / 0.08, 0), 1))
        if rain > 0.02:
            for (x, y, v) in drops:
                yy = (y + t * v * 60) % (2 * H) - 200
                xx = (x - yy * 0.08) % W
                if 640 < yy < H and 10 < xx < W - 10:  # never wrap a drop across the frame
                    cv2.line(fr, (int(xx), int(yy)), (int(xx - 6), int(yy + 34)), (235, 230, 225), 2, cv2.LINE_AA)
            fr = fr * (1 - 0.0) if rain < 0 else fr
        vw.write(np.clip(fr, 0, 255).astype(np.uint8))
        if f == int((dur - 1.0) * FPS):
            cv2.imwrite(os.path.join(work, "still.jpg"), np.clip(fr, 0, 255).astype(np.uint8))
    vw.release()
    ev = [{"t": x, "wave": (n0 + k + 1) in (25, 50, 75, 100)} for k, x in enumerate(times)]
    wav = os.path.join(work, "a.wav")
    Z.sound(ev, dur, wav)
    os.makedirs(out_dir, exist_ok=True)
    mp4 = os.path.join(out_dir, f"eslarma_{rid}.mp4")
    ff = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
    subprocess.run([ff, "-v", "error", "-y", "-i", raw, "-i", wav, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4], check=True)
    shutil.copy(os.path.join(work, f"s{TOTAL:03d}.png"), os.path.join(work, "still.jpg")) if False else None
    return mp4, dur, work


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out"), int(sys.argv[3]) if len(sys.argv) > 3 else None))
