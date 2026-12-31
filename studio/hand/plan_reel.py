"""Plan one hand-made reel (owner 2026-12-31): cut the audio, time the words, and turn the per-phrase visuals of
studio/hand/specs.json ("vis": "a:<camera>" anatomy | "s:<mixkit id>[@start]" real footage | "t" text only) into a timeline.
    python plan_reel.py <id> <src.mp4> <transcript.json> <outdir>
Writes: data_<id>.js (words for the captions), a.wav, timeline.json, anat.json (anatomy shots only), frames.txt (anatomy frames at 24 fps)."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hand_reel import clips_of, remap, to_out, words_of
rid, src, tpath, out = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
sp = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "specs.json"), encoding="utf-8"))[rid]
tw = [w for s in json.load(open(tpath, encoding="utf-8"))["segments"] for w in s.get("words", [])]
phr = sp["phrases"]
vis = sp.get("vis", [ph[3] if len(ph) > 3 and ph[3] else "a:figure" for ph in phr])
assert len(vis) == len(phr), "one visual per phrase"
clips = clips_of(phr); m, _ = remap(clips)
fl = [f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.04,afade=t=out:st={b-a-.06:.3f}:d=0.06[a{k}]" for k, (a, b) in enumerate(clips)]
fl.append("".join(f"[a{k}]" for k in range(len(clips))) + f"concat=n={len(clips)}:v=0:a=1,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[ao]")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", ";".join(fl), "-map", "[ao]", f"{out}/a.wav"], check=True)
dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{out}/a.wav"]))
P = []
for ph in phr:
    ws = [[t, round(to_out(m, s), 3), round(to_out(m, e), 3)] for t, s, e in words_of(ph, tw)]
    P.append({"words": ws, "motif": "", "note": ph[4] if len(ph) > 4 else ""})
open(f"{out}/data_{rid}.js", "w", encoding="utf-8").write("window.DATA=" + json.dumps({"id": rid, "hook": sp["hook"], "dur": round(dur, 3), "phrases": P}, ensure_ascii=False) + ";")
total = dur + .35; starts = [0.0] + [p["words"][0][1] - .08 for p in P[1:]]; ends = starts[1:] + [total]
TL, shots = [], []
for v, a, b in zip(vis, starts, ends):
    if TL and TL[-1]["v"] == v and not v.startswith("s:"): TL[-1]["t1"] = round(b, 3); continue   # same camera goes on
    TL.append({"v": v, "t0": round(a, 3), "t1": round(b, 3)})
for s in TL:
    if s["v"].startswith("a:"): shots.append({"t0": s["t0"], "t1": s["t1"], "cam": s["v"][2:]})
json.dump({"dur": total, "tl": TL}, open(f"{out}/timeline.json", "w"), indent=1)
json.dump({"fps": 24, "dur": total, "shots": shots}, open(f"{out}/anat.json", "w"), indent=1)
fr = [f for f in range(int(total * 24) + 2) if any(s["t0"] <= f / 24 < s["t1"] for s in shots)]
open(f"{out}/frames.txt", "w").write(" ".join(map(str, fr)))
print(rid, round(total, 2), "s,", len(TL), "segments,", len(fr), "anatomy frames")
