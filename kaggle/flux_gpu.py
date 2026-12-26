# FLUX.1-schnell on the free Kaggle GPU (2 x Tesla T4), 4-bit, one painter per GPU. Used when the free Hugging Face painter is
# out of its daily limit. Input: a JSON list [{"name","prompt","seed"}] (prompts already full: style + scene + rules). Output: out/<name>.jpg
import json, os, subprocess, time, threading
subprocess.run("pip install -q -U diffusers transformers accelerate safetensors bitsandbytes sentencepiece protobuf", shell=True)
import torch
from diffusers import FluxPipeline, FluxTransformer2DModel, BitsAndBytesConfig as DB
from transformers import T5EncoderModel, BitsAndBytesConfig as TB

REPO = "unsloth/FLUX.1-schnell"  # the same Apache-2.0 weights, without the login gate
ITEMS = json.load(open("/kaggle/working/src/" + [n for n in FILES if n.endswith(".json")][0], encoding="utf-8"))
OUT = "/kaggle/working/out"; os.makedirs(OUT, exist_ok=True)
W, H = 864, 1536
DT = torch.float16
t0 = time.time()


def load(d):
    tr = FluxTransformer2DModel.from_pretrained(REPO, subfolder="transformer", torch_dtype=DT,
                                                quantization_config=DB(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=DT), device_map={"": d})
    te = T5EncoderModel.from_pretrained(REPO, subfolder="text_encoder_2", torch_dtype=DT,
                                        quantization_config=TB(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=DT), device_map={"": d})
    p = FluxPipeline.from_pretrained(REPO, transformer=tr, text_encoder_2=te, torch_dtype=DT)
    p.to(f"cuda:{d}")
    p.vae.enable_tiling(); p.vae.enable_slicing(); p.set_progress_bar_config(disable=True)
    return p


n_gpu = max(1, torch.cuda.device_count())
PIPES = [load(d) for d in range(n_gpu)]
print(f"model ready {time.time() - t0:.0f}s on {n_gpu} gpu", flush=True)


def work(g):
    for i in range(g, len(ITEMS), n_gpu):
        it = ITEMS[i]
        t = time.time()
        try:
            im = PIPES[g](prompt=it["prompt"], num_inference_steps=8,  # 2026-12-26: 4 steps left soft, unfinished drawings
                          guidance_scale=0.0, width=W, height=H, max_sequence_length=256,
                          generator=torch.Generator(f"cuda:{g}").manual_seed(int(it.get("seed", 7)))).images[0]
            ex = im.getextrema()
            if all(hi < 8 for _, hi in ex):  # an all-black picture = fp16 overflow: never deliver it
                print(f"black {it['name']}", flush=True); continue
            w, h = im.size  # FLUX sometimes signs a corner: cut a thin border away
            im = im.crop((int(w * .04), int(h * .03), int(w * .96), int(h * .96))).resize((w, h))
            im.save(f"{OUT}/{it['name']}.jpg", quality=94)
            print(f"ok {it['name']} {time.time() - t:.0f}s", flush=True)
        except Exception as e:
            print(f"fail {it['name']}: {str(e)[:200]}", flush=True)
        finally:
            import gc; gc.collect(); torch.cuda.empty_cache()


th = [threading.Thread(target=work, args=(g,)) for g in range(n_gpu)]
[x.start() for x in th]; [x.join() for x in th]
print(f"done {len(os.listdir(OUT))} of {len(ITEMS)} in {time.time() - t0:.0f}s", flush=True)
