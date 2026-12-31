"""Hand-made eslarma reel (owner 2026-12-31: one week of reels made by Claude instead of the program).

    python3 hand_reel.py <spec.json> <id> <src.mp4> <transcript.json> <things_dir> <out.mp4>

Style: bright white page, the hook sentence big in the first second, then kept at the top; karaoke captions
(the spoken word lights up); still 3D pictures picked by hand for each phrase (no motion, no faces);
a progress bar; a "send it to someone" card at the end. Only the chosen strongest part of the lecture is used.
"""
import json, os, re, subprocess, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
INK, GRAY, TEAL, GOLD, LIGHT = (29, 29, 31), (190, 190, 196), (36, 128, 112), (196, 146, 52), (238, 238, 241)
FD = "/usr/share/fonts/opentype/inter/"
_F = {}


def font(name, size):
    k = (name, size)
    if k not in _F: _F[k] = ImageFont.truetype(FD + name, size)
    return _F[k]


def ease(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3


def clips_of(phr):
    iv = sorted((max(0, a - .10), b + .18) for a, b, *_ in phr); out = []
    for a, b in iv:
        if out and a - out[-1][1] < .45: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def remap(clips):
    m, t = [], 0
    for a, b in clips: m.append((a, b, t)); t += b - a
    return m, t


def to_out(m, s):
    for a, b, o in m:
        if a - 1e-6 <= s <= b + 1e-6: return o + s - a
    best = min(m, key=lambda c: min(abs(s - c[0]), abs(s - c[1])))
    return best[2] + (0 if s < best[0] else best[1] - best[0])


def words_of(phrase, tw):
    a, b, text = phrase[0], phrase[1], phrase[2]
    src = [w for w in tw if a - .05 <= (w["s"] + w["e"]) / 2 <= b + .05]
    toks = text.split()
    if not src: src = [{"s": a, "e": b}]
    s0, s1 = src[0]["s"], src[-1]["e"]
    if len(src) == len(toks): return [(t, w["s"], w["e"]) for t, w in zip(toks, src)]
    L = [len(t) + 2 for t in toks]; tot = sum(L); out, c = [], 0
    # time follows the recogniser's word times, stretched over the hand-written words by length
    edges = [w["s"] for w in src] + [s1]; n = len(src)
    def at(fr):
        x = fr * n; i = min(n - 1, int(x)); return edges[i] + (x - i) * (src[i]["e"] - src[i]["s"])
    for t, l in zip(toks, L):
        out.append((t, at(c / tot), at((c + l) / tot))); c += l
    return out


def wrap(words, f, maxw):
    lines, cur = [], []
    for i, (t, *_ ) in enumerate(words):
        if cur and f.getlength(" ".join(words[j][0] for j in cur + [i])) > maxw: lines.append(cur); cur = []
        cur.append(i)
    if cur: lines.append(cur)
    return lines


def screens(words, f, maxw, per=2):
    """phrase words -> screens of at most `per` lines; a new screen starts after . ? ! so a sentence is read whole"""
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if w[0][-1] in ".?!" and i + 1 < len(words): groups.append(cur); cur = []
    if cur: groups.append(cur)
    out = []
    for g in groups:
        lines = wrap([words[i] for i in g], f, maxw); lines = [[g[j] for j in ln] for ln in lines]
        out += [sum(lines[i:i + per], []) for i in range(0, len(lines), per)]
    return out


def thing_img(d, name, size):
    im = Image.open(os.path.join(d, name + ".webp")).convert("RGBA").resize((size, size), Image.LANCZOS)
    a = np.array(im); al = a[..., 3].astype(np.float32)
    al = np.clip((al - 14) * 255 / 241, 0, 255)  # the near-invisible haze of the render made a grey box
    yy, xx = np.mgrid[0:size, 0:size]; edge = np.minimum.reduce([xx, yy, size - 1 - xx, size - 1 - yy]).astype(np.float32)
    a[..., 3] = (al * np.clip(edge / (size * .16), 0, 1) ** 1.5).astype(np.uint8)  # shadows fade out, no cut edge
    return Image.fromarray(a, "RGBA")


def plane(dr, x, y, s, col):
    dr.polygon([(x, y + s * .45), (x + s, y), (x + s * .62, y + s), (x + s * .45, y + s * .58)], fill=col)
    dr.polygon([(x + s * .45, y + s * .58), (x + s, y), (x + s * .5, y + s * .82)], fill=tuple(int(c * .8) for c in col))


def main(spec_path, rid, src, tpath, things, out):
    spec = json.load(open(spec_path, encoding="utf-8"))[rid]
    tw = [w for s in json.load(open(tpath, encoding="utf-8"))["segments"] for w in s.get("words", [])]
    phr = spec["phrases"]; clips = clips_of(phr); m, dur = remap(clips)
    work = out + ".d"; os.makedirs(work, exist_ok=True)
    # audio: only the chosen parts, soft joins, loudness for phones
    fl = [];
    for k, (a, b) in enumerate(clips):
        fl.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st={b - a - .06:.3f}:d=0.06[a{k}]")
    fl.append("".join(f"[a{k}]" for k in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[ao]")
    wav = os.path.join(work, "a.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", ";".join(fl), "-map", "[ao]", wav], check=True)
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav]))
    total = dur + 0.25

    hook = spec["hook"]
    P = []  # phrases on the output clock
    for ph in phr:
        ws = [(t, to_out(m, s), to_out(m, e)) for t, s, e in words_of(ph, tw)]
        P.append({"start": ws[0][1], "end": ws[-1][2], "words": ws, "thing": ph[3] if len(ph) > 3 else ""})
    INTRO = 1.25
    for p in P: p["start"] = max(p["start"], 0)
    timgs = {n: thing_img(things, n, 640) for n in {p["thing"] for p in P if p["thing"]}}

    hf_big, hf_top = font("InterDisplay-Black.otf", 104), font("InterDisplay-ExtraBold.otf", 66)

    def hook_layout(f, maxw):
        ws = [(t,) for t in hook.split()]; return [" ".join(ws[i][0] for i in ln) for ln in wrap(ws, f, maxw)]
    big_lines, top_lines = hook_layout(hf_big, 900), hook_layout(hf_top, 920)

    cap_cache = {}

    def caption_layer(p, t, has_thing):
        size = 84 if has_thing else 100; f = font("Inter-ExtraBold.otf", size); maxw = 930
        sc = screens(p["words"], f, maxw, 2 if has_thing else 3)
        cur = max((k for k, s in enumerate(sc) if t >= p["words"][s[0]][1] - .05), default=0)
        idx = sc[cur]; lines = wrap([p["words"][i] for i in idx], f, maxw); lines = [[idx[j] for j in ln] for ln in lines]
        lh = int(size * 1.28); top = (1385 if has_thing else 960) - lh * len(lines) / 2
        return f, lines, lh, top

    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-tune", "animation", "-profile:v", "high",
                            "-level", "4.2", "-pix_fmt", "yuv420p", "-b:v", "8M", "-maxrate", "12M", "-bufsize", "16M", "-g", "60",
                            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    N = int(total * FPS)
    for fi in range(N):
        t = fi / FPS
        im = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(im)
        k = ease((t - INTRO + .45) / .45)  # 0 = big hook in the middle, 1 = hook at the top
        # --- the hook
        if k < 1:
            f = hf_big; lh = 124; y0 = 960 - lh * len(big_lines) / 2
            a = 1 - k
            for i, ln in enumerate(big_lines):
                col = tuple(int(255 - (255 - c) * a) for c in INK)
                dr.text((W / 2, y0 + i * lh + lh / 2 - 60 * k), ln, font=f, fill=col, anchor="mm")
        if k > 0:
            f = hf_top; lh = 80; y0 = 140
            for i, ln in enumerate(top_lines):
                col = tuple(int(255 - (255 - c) * k) for c in INK)
                dr.text((W / 2, y0 + i * lh + lh / 2), ln, font=f, fill=col, anchor="mm")
            yb = y0 + lh * len(top_lines) + 22
            bw = 90 * k; dr.rounded_rectangle((W / 2 - bw, yb, W / 2 + bw, yb + 7), 4, fill=TEAL)
        # --- phrase, picture, captions
        if t >= INTRO - .2:
            i = max((j for j, p in enumerate(P) if t >= p["start"] - .08), default=0); p = P[i]
            th = p["thing"]
            if th:
                j = i
                while j and P[j - 1]["thing"] == th: j -= 1
                e = ease((t - max(P[j]["start"] - .08, INTRO - .2)) / .28)
                ti = timgs[th]
                if e < 1:
                    ti = ti.copy(); ti.putalpha(ti.getchannel("A").point(lambda v: int(v * e)))
                im.paste(ti, (W // 2 - 320, 470), ti)
            f, lines, lh, top = caption_layer(p, t, bool(th))
            sp = f.getlength(" ")
            for li, ln in enumerate(lines):
                txt = [p["words"][w][0] for w in ln]; Ls = [f.getlength(x) for x in txt]
                x = W / 2 - (sum(Ls) + sp * (len(Ls) - 1)) / 2; yc = top + li * lh + lh / 2
                for w, x_t, l in zip(ln, txt, Ls):
                    ws, we = p["words"][w][1], p["words"][w][2]
                    nxt = p["words"][w + 1][1] if w + 1 < len(p["words"]) else p["end"] + .35
                    if ws - .03 <= t < max(we, nxt - .02):
                        pad = 14; dr.rounded_rectangle((x - pad, yc - f.size * .62, x + l + pad, yc + f.size * .56), 18, fill=TEAL)
                        dr.text((x, yc), x_t, font=f, fill="white", anchor="lm")
                    else:
                        dr.text((x, yc), x_t, font=f, fill=INK if t >= ws else GRAY, anchor="lm")
                    x += l + sp
        # --- end card: ask to send it to someone
        ce = ease((t - (total - 2.9)) / .35)
        if ce > 0:
            f = font("Inter-Bold.otf", 46); txt = "Kerakli odamga yuboring"
            tl = f.getlength(txt); bw = tl + 150; x0, y0 = W / 2 - bw / 2, 1655 + 30 * (1 - ce)
            col = tuple(int(255 - (255 - c) * ce) for c in TEAL)
            dr.rounded_rectangle((x0, y0, x0 + bw, y0 + 96), 48, fill=col)
            plane(dr, x0 + 38, y0 + 28, 40, tuple(int(255 - (255 - c) * ce) for c in (255, 255, 255)) if ce < 1 else (255, 255, 255))
            dr.text((x0 + 100, y0 + 48), txt, font=f, fill="white", anchor="lm")
        # --- brand and progress
        dr.text((W / 2, 1800), "eslarma.uz", font=font("Inter-SemiBold.otf", 34), fill=(160, 160, 166), anchor="mm")
        dr.rounded_rectangle((60, 1858, W - 60, 1866), 4, fill=LIGHT)
        dr.rounded_rectangle((60, 1858, 60 + (W - 120) * min(1, t / dur), 1866), 4, fill=TEAL)
        enc.stdin.write(im.tobytes())
    enc.stdin.close(); enc.wait()
    if enc.returncode: raise SystemExit("encode failed")
    print(json.dumps({"id": rid, "duration": round(total, 2), "phrases": len(P)}))


if __name__ == "__main__":
    main(*sys.argv[1:7])
