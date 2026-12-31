"""Assemble a planned reel: anatomy frames, real footage (Mixkit, free licence) and text-only cards on the timeline,
then the caption frames and the voice on top.   python compose.py <plandir> <anat_frames_dir> <overlay_dir> <out.mp4>"""
import json, os, subprocess, sys, urllib.request
pl, af, ov, out = sys.argv[1:5]; T = json.load(open(f"{pl}/timeline.json")); os.makedirs("/tmp/seg", exist_ok=True)
FF = ["ffmpeg", "-y", "-loglevel", "error"]; ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", "30", "-an"]
V = "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1,fps=30"
def mixkit(i):
    p = f"/tmp/mk_{i}.mp4"
    if not os.path.exists(p):
        for q in ("1080", "720"):
            try: urllib.request.urlretrieve(f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4", p); break
            except Exception: pass
    return p
if not os.path.exists("/tmp/card.png"):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1080, 1920)); d = ImageDraw.Draw(im)
    for y in range(1920): k = y / 1919; d.line([(0, y), (1080, y)], fill=(int(150 + 40 * k), int(180 + 30 * k), int(225 + 15 * k)))
    im.save("/tmp/card.png")
segs = []
for n, s in enumerate(T["tl"]):
    d = s["t1"] - s["t0"]; o = f"/tmp/seg/{n:03d}.mp4"; v = s["v"]
    if v.startswith("a:"):
        frs = [f for f in range(int(s["t0"] * 24), int(s["t1"] * 24) + 2) if s["t0"] <= f / 24 < s["t1"] and os.path.exists(f"{af}/f{f:05d}.jpg")]
        with open("/tmp/l.txt", "w") as L:
            for f in frs: L.write(f"file '{af}/f{f:05d}.jpg'\nduration {1/24:.5f}\n")
            L.write(f"file '{af}/f{frs[-1]:05d}.jpg'\n")
        subprocess.run(FF + ["-f", "concat", "-safe", "0", "-i", "/tmp/l.txt", "-vf", V, "-t", f"{d:.3f}"] + ENC + [o], check=True)
    elif v.startswith("s:"):
        i, _, ss = v[2:].partition("@"); subprocess.run(FF + ["-stream_loop", "-1", "-ss", ss or "0", "-i", mixkit(i), "-vf", V + ",eq=saturation=1.05", "-t", f"{d:.3f}"] + ENC + [o], check=True)
    else:
        subprocess.run(FF + ["-loop", "1", "-i", "/tmp/card.png", "-vf", V, "-t", f"{d:.3f}"] + ENC + [o], check=True)
    segs.append(o)
open("/tmp/segs.txt", "w").write("".join(f"file '{p}'\n" for p in segs))
subprocess.run(FF + ["-f", "concat", "-safe", "0", "-i", "/tmp/segs.txt", "-c", "copy", "/tmp/bg.mp4"], check=True)
subprocess.run(FF + ["-i", "/tmp/bg.mp4", "-framerate", "30", "-i", f"{ov}/o%05d.png", "-i", f"{pl}/a.wav", "-filter_complex",
    "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "medium", "-tune", "film",
    "-profile:v", "high", "-b:v", "9M", "-maxrate", "12M", "-bufsize", "16M", "-g", "60", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
print("composed", out, subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out]).decode().strip())
