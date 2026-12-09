"""Paintings for the reels with FLUX.1-schnell (free, on Hugging Face). The program's director writes every picture
in detail (who, where, the exact pose, what the things show); this file only asks the painter and saves the result.

  generate([{"name": "p00", "prompt": "...", "seed": 1}, ...], out_dir) -> {name: jpg path}

HF_TOKEN (optional, a free Hugging Face account) gives a bigger daily limit than anonymous use."""
import json, os, sys, time, urllib.request

STYLE = ("Hand-painted storybook illustration, soft watercolor and gouache on textured paper, warm muted earthy palette, "
         "thin brown ink outlines, gentle natural light, detailed and calm, vertical composition. Uzbek men wear a small square black-and-white embroidered doppi skullcap, never a baseball cap.")
TAIL = " Correct human anatomy and natural proportions, every limb attached naturally, five fingers on each hand, the same hero face in every picture. No text, no letters, no words, no signature, no watermark, no logo."
SPACES = ["https://black-forest-labs-flux-1-schnell.hf.space"]
W, H = 864, 1536


class Limit(Exception):
    pass


def _req(url, data=None, timeout=60):
    h = {"Content-Type": "application/json", "User-Agent": "reel-engine"}
    if os.environ.get("HF_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["HF_TOKEN"]
    return urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h), timeout=timeout)


def one(prompt, seed, path):
    full = f"{STYLE} {prompt.strip()}{TAIL}"
    last = None
    for base in SPACES:
        try:
            eid = json.load(_req(f"{base}/gradio_api/call/infer", {"data": [full, int(seed) % 2147483647, False, W, H, 4]}))["event_id"]
            text = _req(f"{base}/gradio_api/call/infer/{eid}", timeout=240).read().decode("utf-8", "replace")
            if "event: complete" not in text:
                last = Limit(text[-200:])
                continue
            data = json.loads(text.split("event: complete", 1)[1].split("data:", 1)[1].strip().splitlines()[0])
            url = data[0]["url"]
            raw = _req(url, timeout=120).read()
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            w, h = im.size  # FLUX sometimes signs a corner: cut a thin border away
            im.crop((int(w * .04), int(h * .03), int(w * .96), int(h * .96))).resize((w, h)).save(path, quality=94)
            return path
        except Exception as e:
            last = e
    try:  # owner 2026-12-09: when Kaggle and Hugging Face are both busy, a third free FLUX painter, so a reel is never left without pictures
        import urllib.parse, urllib.error, io
        from PIL import Image
        q = urllib.parse.quote(full[:1800])
        for k in range(3):  # free use: one picture every 45 seconds
            try:
                raw = _req(f"https://image.pollinations.ai/prompt/{q}?width={W}&height={H}&seed={int(seed) % 2147483647}&model=flux&nologo=true&private=true", timeout=180).read()
                break
            except urllib.error.HTTPError as e:
                if e.code != 402 or k == 2:
                    raise
                time.sleep(47)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.size[0] >= 500:
            im.save(path, quality=94)
            return path
    except Exception as e:
        last = e
    raise last or Limit("no painter")


def generate(items, out):
    os.makedirs(out, exist_ok=True)
    got, fails = {}, 0
    for it in items:
        path = os.path.join(out, it["name"] + ".jpg")
        for k in range(3):
            try:
                one(it["prompt"], it.get("seed", 1) + k * 101, path)
                got[it["name"]] = path
                fails = 0
                print(f"painted {it['name']}", flush=True)
                break
            except Exception as e:
                print(f"paint {it['name']} try {k + 1}: {str(e)[:160]}", flush=True)
                time.sleep(15 * (k + 1))
        else:
            fails += 1
            if fails >= 3:  # the daily limit is used up: stop asking
                print("painter: limit reached, stopping", flush=True)
                break
    return got


if __name__ == "__main__":
    items = json.load(open(sys.argv[1]))
    print(json.dumps(generate(items, sys.argv[2])))
