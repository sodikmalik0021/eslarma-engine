"""Fully automatic reel maker for eslarma.uz (runs on GitHub Actions, no Claude needed).

  python3 tools/auto_reel.py plan   <src_name>   -> data/plans/<id>.json   (Gemini: shots, subtitles, caption)
  python3 tools/auto_reel.py render <src_name>   -> out/eslarma_<id>.mp4   (studio/compose.py + animate.py)
  python3 tools/auto_reel.py check  <src_name>   -> exit 1 if the video fails automatic checks

Env: GEMINI_API_KEY (free key from aistudio.google.com), optional GEMINI_MODEL.
"""
import re
import json, os, subprocess, sys, time, urllib.error, urllib.request, hashlib
import gem

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "studio"))
MODELS = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-3.8-flash", "gemini-flash-latest", "gemini-flash-lite-latest"] if m]

RULES = """You are the director of the Instagram account eslarma.uz: short Uzbek Islamic reels made from the audio of a
speaker (Abdulloh domla). The original audio is kept; you design the ANIMATION that plays over it, plus subtitles and caption.

ABSOLUTE RULES
1. THE PICTURE MUST MATCH THE SPEAKER'S WORDS AT EVERY MOMENT. Each shot shows literally what is being said right then,
   recognizable at a glance (he says "mashina" -> a car; "do'kon/biznes" -> shop; "Payg'ambarimiz" -> green_dome; hadith -> quran).
2. One central metaphor for the whole reel (e.g. a house = marriage; a path = life), returning in the first and last shots.
3. Cut on key words: a new shot starts at the timestamp of the key word (use the word timestamps given). Shots 1.2–5 s long.
   Typically 12–25 shots per minute. First shot starts at 0.0.
4. Never draw the Prophet, companions or any face; people are small simple figures (actors: man / woman only).
5. Use ONLY the settings, props, slots, depths, cameras and particles from the CATALOG. Max 4 props and 2 actors per shot.
   Don't stack two props in the same slot+depth. Labels are short UPPERCASE Uzbek words (max 12 chars) or empty.
6. "text" (on-screen words) only for numbers or a key word, max 3 words. Usually empty.
7. Subtitles: rewrite every transcript segment into correct Uzbek LATIN (o', g', sh, ch, ng; Arabic phrases transliterated
   in Latin), same meaning and word order as spoken, no additions. Keep segment indexes.
8. hook: max 7 words, a question or surprising claim that makes people stay (Uzbek). cta: "".
9. caption: hook line + 2 short summary lines + "\\n\\n🎙 @abdulloh.domla" + 5–8 hashtags incl #islom #eslatma #abdullohdomla #eslarma.
   No begging: no questions to the audience, no "subscribe / comment / send". comment: one short sincere Uzbek dua, <=200 chars.

Return ONLY JSON:
{"hook": str, "cta": str, "caption": str, "comment": str, "metaphor": str,
 "subtitles": {"<segment index>": "corrected Uzbek Latin text", ...},
 "shots": [{"start": float, "says": "words spoken in this shot", "setting": str, "camera": str,
            "props": [{"name": str, "slot": str, "depth": str, "label": str, "size": float}],
            "actors": [{"kind": "man|woman", "action": "stand|walk_in|walk_away", "slot": str, "back": bool}],
            "text": str, "particles": str, "car": bool}]}"""


def local_llm(prompt, num_predict=2500, temperature=0.3):
    """Open model running on the GitHub runner itself (ollama). Free, no limits, no external queue.
    Small calls only: a 4B model on CPU truncates/loops on one huge JSON (run 45244437110 died at char 16931)."""
    model = os.environ.get("LOCAL_MODEL", "gemma3:12b")
    body = json.dumps({"model": model, "prompt": prompt, "format": "json", "stream": False,
                       "options": {"temperature": temperature, "num_ctx": 8192, "num_predict": num_predict,
                                   "repeat_penalty": 1.15}}).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        d = json.loads(r.read())
    return json.loads(d["response"]), "local:" + model


def remote_llm(prompt, num_predict=2500, strong=False):
    """the owner's strong free model (key lives in Supabase); None when it is not connected"""
    try:
        c = json.load(open(os.path.join(ROOT, "data/llm.json"), encoding="utf-8"))
    except Exception:
        return None, None
    for k in range(3):
        try:
            r = urllib.request.Request(c["url"], data=json.dumps({"prompt": prompt, "max": num_predict, "strong": strong}).encode(),
                                       headers={"Content-Type": "application/json", "x-token": c["token"]})
            with urllib.request.urlopen(r, timeout=400 if strong else 150) as x:
                d = json.load(x)
            t = d["text"]
            return json.loads(t[t.index("{"):t.rindex("}") + 1]), "cloud:" + d.get("model", "?")
        except urllib.error.HTTPError as e:
            print(f"cloud model: HTTP {e.code} (try {k + 1})", flush=True)
            if e.code in (401, 404):  # not connected
                return None, None  # 503 = busy / quota for a moment: wait and try again below
        except Exception as e:
            print("cloud model:", str(e)[:120])
        time.sleep(25 * (k + 1))
    return None, None


def ask(prompt, check, num_predict=2500, strong=False):
    """strong=True: the director's thinking. Owner 2026-12-09: ChatGPT (gpt-4.1, free on GitHub Models) is the chief and thinks first;
    then the owner's cloud model, Gemini, the local model"""
    if strong:
        try:
            r, m = gh_text(prompt)
            if r is not None and check(r):
                return r, m
        except Exception as e:
            print("chief model failed:", str(e)[:150], flush=True)
    r, m = remote_llm(prompt, num_predict, strong)
    try:
        if r and check(r):
            return r, m
    except Exception:
        pass
    return ask_free(prompt, check, num_predict, strong)


def ask_free(prompt, check, num_predict=2500, strong=False):
    """Gemini first if it answers (much stronger), else the local model twice. Returns (result, model) or (None, None)."""
    if gem.key():
        try:  # free tier is overloaded in bursts (run 45250587695: 503 in plan, answered 20 min later in QA) -> 2 rounds
            res, m = gemini(prompt, tries=2)
            if check(res):
                return res, m
            print("gemini: bad shape", str(res)[:200])
        except BaseException as e:  # gemini() raises SystemExit
            print("gemini failed:", str(e)[:200])
    if os.environ.get("USE_LOCAL_LLM", "1") == "1":
        for temp in (0.3, 0.15):
            try:
                res, m = local_llm(prompt, num_predict, temp)
                if check(res):
                    return res, m
                print("local model: bad shape", str(res)[:200])
            except Exception as e:
                print("local model failed:", str(e)[:200])
    return None, None


def gemini(prompt, tries=3):
    key = gem.key()
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}}).encode()
    last = None
    import time
    for attempt in range(tries):  # free tier is often busy (503) -> retry with backoff
        for m in MODELS:
            try:
                req = gem.req(m, body)
                with urllib.request.urlopen(req, timeout=180) as r:
                    d = json.loads(r.read())
                return json.loads(d["candidates"][0]["content"]["parts"][0]["text"]), m
            except Exception as e:
                last = e
                print("model failed", m, str(getattr(e, "code", "")), str(e)[:200])
        if attempt + 1 < tries:
            time.sleep(60 * (attempt + 1))
    raise SystemExit(f"Gemini failed: {last}")


# ---- free fallback planner (used when Gemini is overloaded): Uzbek keyword -> scene ----
KEYMAP = [
    (("nikoh", "uylan", "to'y", "kelin", "kuyov", "oila", "xotin", "er-xotin", "turmush"), {"setting": "outdoor_day", "props": [{"name": "wedding_house", "slot": "center", "depth": "mid"}], "particles": "petals"}),
    (("payg'ambar", "rasululloh", "sallallohu", "madina", "nabiy"), {"setting": "mosque_night", "props": [{"name": "green_dome", "slot": "center", "depth": "mid"}], "particles": "stars"}),
    (("qur'on", "oyat", "hadis", "kitob", "aytadilar", "rivoyat"), {"setting": "room_night", "props": [{"name": "quran", "slot": "center", "depth": "mid"}, {"name": "rays", "slot": "center", "depth": "mid"}]}),
    (("namoz", "masjid", "sajda", "jamoat", "azon"), {"setting": "outdoor_day", "props": [{"name": "mosque", "slot": "center", "depth": "mid"}], "actors": [{"kind": "man", "action": "walk_in", "slot": "center"}]}),
    (("alloh", "rabb", "duo", "rahmat", "jannat"), {"setting": "outdoor_sunset", "props": [{"name": "rays", "slot": "center", "depth": "mid"}], "particles": "birds"}),
    (("pul", "boylik", "boy", "mol", "dunyo", "savdo", "biznes", "tijorat"), {"setting": "outdoor_day", "props": [{"name": "shop", "slot": "center", "depth": "mid", "label": "BIZNES"}, {"name": "money", "slot": "left", "depth": "near"}]}),
    (("qarz",), {"setting": "room_day", "props": [{"name": "debt", "slot": "center", "depth": "mid"}]}),
    (("mashina", "avtomobil"), {"setting": "street", "car": True}),
    (("o'qi", "ilm", "talaba", "institut", "maktab", "domla", "ustoz"), {"setting": "outdoor_day", "props": [{"name": "school", "slot": "center", "depth": "mid"}], "actors": [{"kind": "man", "action": "walk_in", "slot": "center"}]}),
    (("vaqt", "soat", "umr", "yosh", "yil", "kech"), {"setting": "room_day", "props": [{"name": "calendar", "slot": "left", "depth": "mid"}, {"name": "hourglass", "slot": "right", "depth": "mid"}]}),
    (("sabr", "kut", "bardosh"), {"setting": "outdoor_day", "props": [{"name": "plant", "slot": "center", "depth": "mid"}, {"name": "hourglass", "slot": "right", "depth": "mid"}]}),
    (("shukr", "ne'mat", "non", "rizq", "dasturxon"), {"setting": "room_day", "props": [{"name": "dastarxon", "slot": "center", "depth": "near"}], "actors": [{"kind": "man", "action": "stand", "slot": "left"}, {"kind": "woman", "action": "stand", "slot": "right"}]}),
    (("ota", "ona", "farzand", "bola", "uy"), {"setting": "outdoor_day", "props": [{"name": "house", "slot": "center", "depth": "mid"}], "actors": [{"kind": "man", "action": "stand", "slot": "left"}, {"kind": "woman", "action": "stand", "slot": "right"}]}),
    (("g'azab", "jahl", "asab", "urish"), {"setting": "room_day", "props": [{"name": "anger", "slot": "center", "depth": "mid"}, {"name": "lightning", "slot": "right", "depth": "far"}]}),
    (("gunoh", "harom", "shayton", "xato"), {"setting": "outdoor_day", "props": [{"name": "thorns", "slot": "center", "depth": "mid"}, {"name": "warning", "slot": "right", "depth": "far"}]}),
    (("telefon", "internet", "instagram"), {"setting": "room_day", "props": [{"name": "phone", "slot": "center", "depth": "mid"}]}),
    (("yo'l", "safar", "hayot", "qadam"), {"setting": "meadow", "props": [{"name": "signpost", "slot": "right", "depth": "mid"}], "actors": [{"kind": "man", "action": "walk_away", "slot": "center"}]}),
    (("qalb", "yurak", "muhabbat", "sevgi", "iymon"), {"setting": "outdoor_sunset", "props": [{"name": "heart", "slot": "center", "depth": "mid"}], "particles": "petals"}),
    (("ish", "mehnat", "kasb"), {"setting": "outdoor_day", "props": [{"name": "workshop", "slot": "center", "depth": "mid"}], "actors": [{"kind": "man", "action": "stand", "slot": "left"}]}),
    (("hadya", "sovg'a"), {"setting": "room_day", "props": [{"name": "gift", "slot": "center", "depth": "mid"}]}),
]
DEFAULTS = [{"setting": "outdoor_day", "props": [{"name": "tree", "slot": "right", "depth": "mid"}], "actors": [{"kind": "man", "action": "walk_away", "slot": "center"}], "particles": "birds"},
            {"setting": "village", "props": [], "actors": [{"kind": "man", "action": "stand", "slot": "center"}]},
            {"setting": "meadow", "props": [{"name": "plant", "slot": "center", "depth": "mid"}], "particles": "leaves"}]


def fallback_plan(t):
    words = [w for s in t["segments"] for w in s.get("words", [])]
    shots, last, d = [], -9.0, 0
    for w in words:
        lw = w["w"].lower().strip(" ,.?!«»\"")
        for keys, scene in KEYMAP:
            if any(lw.startswith(k) for k in keys):
                if w["s"] - last >= 2.2 and (not shots or shots[-1].get("_k") != keys[0]):
                    shots.append(dict(scene, start=round(w["s"], 2), _k=keys[0], camera=("push", "right", "left", "pull")[len(shots) % 4]))
                    last = w["s"]
                break
    dur = t.get("duration") or t["segments"][-1]["end"]
    full, cur = [], 0.0  # fill gaps > 6 s with neutral scenes
    for sh in sorted(shots, key=lambda x: x["start"]) + [{"start": dur}]:
        while sh["start"] - cur > 6:
            cur += 3.5
            full.append(dict(DEFAULTS[d % 3], start=round(cur, 2), camera="push")); d += 1
        if sh["start"] < dur:
            full.append(sh); cur = sh["start"]
    if not full or full[0]["start"] > 0:
        full.insert(0, dict(full[0] if full else DEFAULTS[0], start=0.0))
    first = t["segments"][0]["text"].strip()
    hook = " ".join(first.split()[:6]).rstrip(",.") + "?"
    cap = f"{hook}\n\n{first}\n\n🎙 @abdulloh.domla\n\n#islom #eslatma #abdullohdomla #eslarma #nasihat #iymon"
    return {"hook": hook, "cta": "", "caption": cap,
            "comment": DUA, "subtitles": {}, "shots": full, "fallback": True}


def paths(src):
    rid = src.split("_")[-1].split(".")[0]
    best = os.path.join(ROOT, "data/transcripts", src + ".best.json")  # tools/stt.py (Uzbek models); planner, render and QA share it
    return rid, best if os.path.exists(best) else os.path.join(ROOT, "data/transcripts", src + ".json"), os.path.join(ROOT, "data/plans", rid + ".json")


UZ_FIX = str.maketrans({"ş": "sh", "Ş": "Sh", "ç": "ch", "Ç": "Ch", "ə": "a", "Ə": "A", "ı": "i", "İ": "I", "ü": "u", "Ü": "U",
                        "ö": "o", "Ö": "O", "ğ": "g'", "Ğ": "G'", "ʻ": "'", "ʼ": "'", "‘": "'", "’": "'", "`": "'"})
UZ_OK = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 '\",.?!-—:;()«»…")


def uz_latin(t):
    """Force subtitles into the Uzbek Latin alphabet (whisper mixes in Turkish/Azeri letters: ş, ç, ə, ı)."""
    t = str(t).translate(UZ_FIX)
    return " ".join(t.split())


def uz_clean(t):
    return bool(t) and all(c in UZ_OK for c in t)


META_RULES = """You are the director of the Instagram account eslarma.uz: short Uzbek Islamic reels made from the audio of
Abdulloh domla. Read the speech (whisper transcript, may contain errors and dialect spelling) and return ONLY JSON:
{"topic": one lowercase word (e.g. tarbiya, shukr, baraka, nikoh, sabr, rizq, namoz),
 "metaphor": ONE simple visual world that carries the whole reel (e.g. "a garden where a small sapling grows" = patience),
 "hook": max 6 words, Uzbek Latin, a question or surprising claim from the strongest idea,
 "caption": hook line + 2 short summary lines of what the speaker said + "\\n\\n🎙 @abdulloh.domla" + 5-8 hashtags incl #islom #eslatma #abdullohdomla #eslarma.
   then one short question to the viewer ending with 👇 and the line "📌 Buni kerakli odamga yuboring." (owner 2026-12-03:
   every reel with 1500-4200 views had both; reach fell after they were removed). Never "subscribe" or "like".
 "comment": one short sincere Uzbek dua on the topic, max 200 chars, no requests to the viewers}
GROWTH (owner 2026-12-26, our real numbers: lectures median 185 views, zikr 21; winners 1500-4300 views were about
everyday pain: children and family, time without baraka, complaining instead of shukr, debt, wealth/dunyo):
 - the hook names the viewer's everyday problem directly, as the domla's own strongest sentence ("Nima uchun farzandlar balo bo'ladi?");
 - never a generic hook ("Islomda ...", "Bilasizmi ..."); concrete, personal, a little shocking, max 6 words;
 - the caption's first line repeats the pain in 1 line, the question to the viewer is about his own life (comments grow reach).
All text in correct Uzbek LATIN (o', g', sh, ch). Never invent facts the speaker did not say."""

CHUNK_RULES = """You are the director of eslarma.uz reels (2.5D watercolor storybook animation over the speaker's original audio).
Plan the shots for ONE PART of the speech and correct its subtitles. Return ONLY JSON:
{"subtitles": {"<segment index>": "corrected text", ...},
 "shots": [{"start": float, "says": "words spoken in this shot", "setting": str, "camera": str,
            "props": [{"name": str, "slot": str, "depth": str, "label": str}],
            "actors": [{"kind": "man|woman", "action": "stand|walk_in|walk_away", "slot": str, "back": bool}],
            "text": str, "particles": str, "car": bool}]}
RULES
1. The picture must match the words at that exact second: a new shot starts at the timestamp of the key word.
   Concrete words get the literal object (bola -> child/family, namoz -> prayer_mat/mosque, Qur'on -> quran, Payg'ambar -> green_dome).
2. Stay inside the reel's ONE metaphor world; vary camera (push, pull, left, right); never the same camera twice in a row.
3. Shots 1.5-4 s long; first shot of this part starts exactly at PART START. Max 3 props and 2 actors per shot; no faces ever.
4. Use ONLY names from the CATALOG. Labels: short UPPERCASE Uzbek (max 12 chars) or "". "text" usually "".
5. Subtitles: rewrite EVERY listed segment into correct Uzbek LATIN (o', g', sh, ch, ng; only a-z letters and '),
   same meaning and word order as spoken, no additions; Arabic phrases transliterated in Latin."""


SUB_RULES = """Rewrite ONE sentence of an Uzbek Islamic talk (whisper transcript of a dialect speaker, with Turkish/Kazakh-looking
spelling) into correct standard Uzbek LATIN. Keep the same meaning and word order, add nothing. Use only Latin letters,
o' g' sh ch ng and the apostrophe. Arabic phrases: transliterate in Latin. Return ONLY JSON {"text": "..."}.
Example: "Balamgi bir mətda aytdim" -> {"text": "Bolamga bir marta aytdim"}"""


def _seg_lines(t, idx):
    out = []
    for i in idx:
        s = t["segments"][i]
        ws = " ".join(f"{w['w'].strip()}@{w['s']:.2f}" for w in s.get("words", []))
        out.append(f"[{i}] {s['start']:.2f}-{s['end']:.2f}: {s['text'].strip()}\n    words: {ws}")
    return "\n".join(out)


def _growth_notes():
    """What the analytics loop learned (growth/learned.json, written by tools/competitors.py) -> prompt lines."""
    try:
        g = json.load(open(os.path.join(ROOT, "growth/learned.json"), encoding="utf-8"))
        return "\nWHAT WORKS ON THIS ACCOUNT (use it):\n" + "\n".join("- " + x for x in g.get("prompt_notes", [])[:8])
    except Exception:
        return ""


TEXT_RULES = """You are a native Uzbek editor. Below is a talk by Abdulloh domla as heard by an Uzbek speech recogniser (mostly right).
Where a second recogniser heard it differently, its version is shown after "||": choose the one that makes sense in context.
Make MINIMAL corrections: spelling, capitals, punctuation, obviously misheard words, dialect -> correct standard Uzbek Latin
(o', g', sh, ch; straight apostrophe). Keep every meaning and the word order, add nothing, never paraphrase.
Arabic quotes: correct Latin transliteration. Return ONLY JSON {"subtitles": {"0": "...", "1": "...", ...}} with every index."""

PICK_RULES = """You are the art director of eslarma.uz reels. For every phrase choose the ONE scene whose picture shows the MEANING line
of that phrase (what the speaker MEANS, not a single word of it) at that moment, in the context of the whole speech (not just a similar word). A concrete thing that is named gets its literal scene.
Religious meanings: "dunyo" (as opposed to oxirat, qalb, ibodat) = worldly wealth -> money; "bu dunyoda" = in this life -> calendar_day or two_paths; never a globe.
"yo'l" = way of life; "nur" = guidance; "qalb / dil" = inner heart; "ne'mat" = blessing; "balo" = trial or misfortune; "nafs" = desires; "rizq" = provision.
A phrase whose ROLE is a quoted wrong view or irony must never be shown as if it were true: show the mistake as a mistake
(the wrong road, thorns, a question, the person going the wrong way) or the speaker's correction. A hint is shown by what it points to.
If no scene fits, use "none". Neighbouring phrases of the same idea may share a scene, but do not use one scene more than 3 times.
Scenes with a child or family only when the speech is about children or family. "label": "".
Return ONLY JSON {"scenes": [{"i": 0, "scene": "name", "label": ""}, ...]} for ALL phrases."""
PIC_RULES = """You are the art director of eslarma.uz reels (Uzbek Islamic talks). For EVERY phrase write the ONE picture that shows
exactly what the speaker says in that phrase, in the context of the whole speech. The viewer must see the spoken words.
- Concrete things named in the phrase are painted literally (pul -> gold coins, daraxt -> tree, uy -> house, yomg'ir -> rain, masjid -> mosque).
- Abstract ideas become ONE clear symbolic object or place that means the same (sabr -> small sapling in dry soil, umr -> hourglass, gunoh -> dark thorns).
- People may be drawn (an Uzbek man in a chapan and white skullcap, women in long hijab), but the face never: turned away or hidden; in a talk about the Prophet no people at all.
- Uzbek setting: clay houses, courtyards with grape vines, blue-tiled domes, bazaars, teapots and piyola, plov, ikat fabric, Rishtan pottery.
- Show a calm WIDE scene that contains the object (street, courtyard, room, road, landscape), like a page of an animated storybook, not a macro close-up.
- No text, letters, books with pages, screens, crosses or churches. 8-25 English words per picture, one subject, simple.
Return ONLY JSON {"pics": [{"i": 0, "pic": "..."}, ...] for ALL phrases, "cover": "one picture for the whole speech"}."""
PEOPLE = re.compile(r"\b(man|men|woman|women|person|people|boy|girl|child|children|kid|father|mother|son|daughter|family|crowd|figure|silhouette|hand|hands|worshipper|pilgrims?|farmer|imam|he|she)\b", re.I)


def pic_ok(v):
    v = " ".join(str(v or "").split())
    return 4 <= len(v.split()) <= 40 and not any(b in v.lower() + " " for b in BANNED)


STORY_RULES = """Listen to this Uzbek Islamic talk like an experienced human listener who knows Uzbek, its dialects and how a domla speaks.
First understand the WHOLE talk, then each part of it. A speaker often:
- QUOTES a wrong view of ignorant people (johil odamlar) in order to refute it. Example: "Berilgan narsa yaxshi, berilmagani yomon" said
  as "this is how ignorant people think" — the speaker does NOT agree; his own point is the opposite.
- asks a RHETORICAL question (he does not wait for an answer), uses IRONY (says the opposite of what he means), uses a HINT or a proverb
  (the literal words point to a different idea), tells an EXAMPLE or a short STORY, gives a hadith / ayah, ends with a DUA.
Return ONLY JSON {"main_idea_ru": "the one main idea of the talk, Russian",
 "parts": [{"from": first phrase index, "to": last phrase index,
            "role": "own_view | quoted_wrong_view | quoted_right_view | rhetorical_question | irony | hint | example | story | hadith_or_ayah | dua",
            "point_ru": "what the speaker wants the listener to understand with this part, Russian"}]} covering ALL phrases."""
ROLE_RU = {"own_view": "the speaker's own view", "quoted_wrong_view": "a WRONG view of others that the speaker quotes in order to refute it",
           "quoted_right_view": "a quoted right view", "rhetorical_question": "a rhetorical question", "irony": "irony: he means the opposite",
           "hint": "a hint: the words point to another idea", "example": "an example", "story": "a short story", "hadith_or_ayah": "a hadith or ayah",
           "dua": "a dua"}


MEANING_RULES = """You are an Uzbek native speaker and an Islamic scholar's editor. A reel is cut from a talk of Abdulloh domla.
For EVERY phrase write what the speaker MEANS at that moment, inside the whole speech: the idea, not a word-by-word translation.
Uzbek idioms and religious words carry their own meaning: "ko'rpangga qarab oyoq uzat" = live within your means;
"beling chiqadi" = the burden will break you; "ko'zi to'ymaydi" = never satisfied; "qo'li ochiq" = generous; "boshi berk ko'cha" = a dead end;
"dunyo kechib yuradi" = lives only for worldly cares; "g'am" = worry/grief;
"va'da berib xilof qiladi" = breaks his promise; "yolg'on gapiradi" = tells lies; "qarz" = debt; "nafs" = desires; "rizq" = provision;
"qalb/dil" = inner heart; "yo'l" often = way of life; "nur" = guidance; "balo" = trial; "oxirat" = the hereafter.
Use the SPEECH ANALYSIS: if a phrase is a quoted wrong view, irony or a hint, write what the SPEAKER means by it
(e.g. "так думают невежды: ..., а это неправильно"), never the literal words as if they were his opinion.
Write the meaning in RUSSIAN, 3-15 words. "sure": how sure you are that you understood the meaning (0.0-1.0); below 0.7 if the
phrase is unclear, cut off, dialect or can be read two ways.
Return ONLY JSON {"meanings": [{"i": 0, "meaning_ru": "...", "sure": 0.9}, ...]} for ALL phrases."""

VERIFY_RULES = """You check pictures of an Uzbek Islamic reel. For every line: does the PICTURE clearly show the MEANING of the phrase,
so that a viewer who hears the words would say "yes, that is it"? A picture of a different idea, or only of a side word, is "no".
Return ONLY JSON {"checks": [{"i": 0, "fits": true}, ...]} for ALL lines."""


def owner_meanings():
    """phrases whose meaning the owner explained (bot: a reply to a question) -> {normalised uzbek phrase: russian meaning}"""
    try:
        return {norm(x["uz"]): x["ru"] for x in json.load(open(os.path.join(ROOT, "data/meanings.json"), encoding="utf-8")) if x.get("uz") and x.get("ru")}
    except Exception:
        return {}


def norm(t):
    return " ".join("".join(c for c in str(t).lower() if c.isalnum() or c in " '").split())


# Words that must be SEEN when they are said (the free model forgets them): Uzbek word start -> what the picture has to contain,
# and a ready composition when it does not. Also: one part may not fill the reel (max 2 shots with the same main part).
LITERAL = [
    (("iphone", "ayfon", "telefon", "smartfon"), ("phone",), {"setting": "card", "props": [{"name": "phone", "slot": "center", "depth": "mid"}, {"name": "coins", "slot": "left", "depth": "near"}]}),
    (("mashina", "avtomobil"), ("car", "car_street"), {"setting": "village", "props": [{"name": "car", "state": "left", "slot": "right", "depth": "mid"}, {"name": "person", "state": "man-stand-right", "slot": "left", "depth": "mid"}]}),
    (("ko'rpa",), ("short_blanket",), {"setting": "room_day", "props": [{"name": "short_blanket", "slot": "center", "depth": "mid"}]}),
    (("bank",), ("bank",), {"setting": "village", "props": [{"name": "bank", "slot": "center", "depth": "mid"}, {"name": "person", "state": "man-walk-left", "slot": "right", "depth": "mid"}]}),
    (("magazin", "do'kon", "bozor", "sotuvchi", "savdo", "tijorat"), ("stall", "shop"), {"setting": "village", "props": [{"name": "stall", "slot": "center", "depth": "mid"}, {"name": "person", "state": "man-talk-left", "slot": "right", "depth": "mid"}]}),
    (("namoz",), ("prayer",), None),
    (("janoza", "mayyit"), ("janoza",), None),
    (("qabr", "o'lim", "vafot"), ("grave",), None),
    (("yolg'on",), ("lie",), None),
    (("shoshil", "sakra", "yugur"), ("person",), {"setting": "village", "props": [{"name": "person", "state": "man-walk-right", "slot": "left", "depth": "mid"}]}),
    (("ota-ona", "onang", "otang", "ota-onasi", "onasi", "otasi"), ("person", "family_home", "father_son"), {"setting": "village", "props": [{"name": "tapchan", "slot": "center", "depth": "mid"}, {"name": "person", "state": "oldman-sit-right", "slot": "left", "depth": "mid"}, {"name": "person", "state": "woman-stand-left", "slot": "right", "depth": "mid"}]}),
]
LIBRARY_LIT = {"prayer", "janoza", "grave", "lie", "family_home", "father_son", "car_street", "shop"}


def literal_fix(ph, dshot, scenelib):
    """make the named things visible, and stop one part from filling the whole reel"""
    used, fixed = {}, []
    for i in range(len(ph)):
        words = [w.strip(".,?!:;«»\"()").lower() for w in ph[i]["text"].replace("’", "'").split()]
        d = dshot.get(i) or {}
        names = {q.get("name") for q in d.get("props", []) if isinstance(q, dict)} | {d.get("scene")}
        for keys, need, comp in LITERAL:
            if keys[0] == "shoshil" and (any(w.startswith("sabr") for w in words) or d.get("scene") in scenelib.SCENES):
                continue  # "sabr qil, shoshilma" is about patience: keep the picture that shows patience
            if any(w.startswith(k) for w in words for k in keys) and not (names & set(need)):
                if comp:
                    dshot[i] = dict(comp, see="literal: " + "/".join(keys[:1]), type="medium", scene="")
                elif need[0] in scenelib.SCENES:
                    dshot[i] = {"scene": need[0], "see": "literal", "props": [], "actors": []}
                fixed.append(i)
                break
        d = dshot.get(i) or {}
        main = (d.get("props") or [{}])[0].get("name") if d.get("props") else d.get("scene")
        if main and main not in LIBRARY_LIT and main != "person":
            used[main] = used.get(main, 0) + 1
            if used[main] > 2:  # the same picture a third time: show the person and his situation instead
                debt = any(w.startswith(("qarz", "nasiya", "kredit", "to'la")) for w in words)
                alts = ([{"name": "bank", "slot": "center", "depth": "mid"}, {"name": "person", "state": "man-walk-left", "slot": "right", "depth": "mid"}],
                        [{"name": "person", "state": "man-carry-right", "slot": "center", "depth": "mid"}],
                        [{"name": "stall", "slot": "center", "depth": "mid"}, {"name": "person", "state": "man-talk-left", "slot": "right", "depth": "mid"}]) if debt else                        ([{"name": "person", "state": "man-walk-right", "slot": "left", "depth": "mid"}],
                        [{"name": "person", "state": "man-stand-back", "slot": "center", "depth": "mid"}, {"name": "tree", "slot": "right", "depth": "far"}],
                        [{"name": "person", "state": "man-talk-right", "slot": "left", "depth": "mid"}, {"name": "person", "state": "man-talk-left", "slot": "right", "depth": "mid"}])
                k = used[main] % len(alts)
                dshot[i] = {"scene": "", "setting": "village", "see": "variety", "props": alts[k], "actors": []}
                fixed.append(i)
    return fixed


PAINTER_RULES = """You are the director of eslarma.uz reels (talks of Abdulloh domla, Uzbek, Islamic). A painter (FLUX) will paint ONE
picture for every shot. The painter knows NOTHING about the talk: he paints only what you write. So write each picture so exactly and
concretely that the viewer, seeing it while the words sound, understands the MEANING of these words at once.
For each shot you get: the spoken words (Uzbek), their meaning (Russian), what the viewer must see, the role of the words.

HOUSE STYLE (owner 2026-12-09, approved samples; the style words are added by the program, do NOT write them yourself):
a delicate watercolor and ink sketch on a plain pure white background — ONE clear subject in the middle, large and easy to recognise
on a phone, nothing painted behind it, the edges fade into the white. Viewers must not be able to tell it was made by AI. So every picture is simple, calm and natural:
- ONE subject, 2-5 concrete things, nothing crowded. A still life or a place is often the most beautiful answer
  (a dastarkhan with plov, round non bread, a blue-white teapot and pomegranates; Madinah's green dome; a sapling in dry soil).
- Mix pictures with people and pictures of only things, places, nature and light.
- Light colours and daylight (morning, noon, golden evening). Night only as a soft blue wash with warm lamps, never black.
- Never a dark, gloomy, glossy, photographic or 3D look; never a dense full-frame background.

Write each "prompt" in English, 40-65 words (the painter stops reading after that), in this order:
 1. framing: wide / medium / close-up of a thing (change it between neighbouring shots);
 2. the subject and the 2-5 things that carry the meaning, with their STATE (an empty bowl, a full dastarkhan, a broken jug);
 3. the place in a few words with 1-2 Uzbek details (tapchan, suzani, mud-brick courtyard, grape trellis, blue-tiled mosque);
 4. time of day and light;
 5. people only if really needed (see below), their exact simple pose;
 6. the main colours.
Surfaces are plain, no letters anywhere: "plain walls", "a blank paper", "a phone with a dark screen", "a closed book".

PEOPLE (owner 2026-12-10: "do not draw the face, the rest of the body may be drawn"):
- People may be shown whole, at any distance, doing what the words say (walking, eating, working, praying, carrying, giving).
- The FACE is NEVER drawn: the person is turned away, seen from behind or three-quarter back, or the face is hidden by the angle,
  a shadow or the edge of the frame. No eyes, nose or mouth anywhere. Write "face turned away, not visible" for every person.
- Simple, clear poses; never twisted, foreshortened bodies or feet toward the viewer. At most 3 people in a picture.
  THE HERO is described by his build and clothes only (never his face); copy that description word for word each time.
- The companions (sahoba) may be drawn like any person: faceless, modest, in clothes of their time.
FEET (owner 2026-12-26: a picture had one toe on one foot and six on the other): never bare feet or toes. Long clothes down to the ground
  or simple closed leather shoes; no sandals.
STYLE (owner 2026-12-26): a drawn, animated look with thin ink outlines and flat soft colours, never photographic.
HANDS (owner 2026-12-09: old reels had 4 and 7 fingers - this must never happen again):
- Owner 2026-12-12: FLUX still breaks hands. Hide hands whenever the meaning allows: in long sleeves, behind the back, in a
  pocket or under a cloak, or seen from far away. Prefer close-ups of THINGS (a cup, a door, bread, a lamp) to close-ups of people.
  Only when the words need it, a hand may be drawn, simple and natural: write what it does. Avoid fingers spread or interlaced, a pointing
  finger, and hands holding tiny things (coins, pages, prayer beads) - show such things lying nearby instead.
- Every visible hand belongs to a whole arm; a program checker counts the fingers and throws the picture away if they are wrong.
SIZES: doors, gates and windows fill their frames; every thing has its real size next to people and walls.

Meaning rules:
- TEST EVERY PICTURE (owner 2026-12-26, a reel about patience showed boots, a jug, a window and a scale: nobody understood them): a
  viewer with the sound OFF must guess the idea of these words from the picture alone. If he could not, choose another picture.
- FORBIDDEN as fillers: a jug, bowl, basket, fruit, window, shutter, signpost, book, lamp or stone that has nothing to do with the words.
- Prefer an ACTION or a CHANGE OF STATE (a man still digging beside one tiny sprout = he works and sees no result yet; the same tree full
  of fruit = the reward) to a thing that just stands there. Words that continue one thought continue one picture story.
- Show the MEANING, not single words. Idioms by meaning ("ko'rpangga qarab oyoq uzat" = a too short quilt on a floor mattress).
- Abstract ideas become a concrete everyday Uzbek thing or situation (greed = an overflowing dish beside an empty one; patience =
  a small sapling in dry soil with a watering can; time = an hourglass on a windowsill).
- A quoted WRONG view: show where it leads (a withered plant, a broken jug), never as if it were right.
- dua: open palms raised, seen from behind, or an empty prayer rug; prayer: a row of men on rugs seen from behind; death: a simple
  grave mound under a tree, no body.
- angels (farishta, malak): ONLY as a soft column of light coming down from the sky: no figure, no wings, no face.
THE PROPHET ﷺ AND THE OTHER PROPHETS (absolute, overrides everything): never draw them, never any person, figure or hand that
stands for them. When the words tell what the Prophet ﷺ did or said, show ONLY things and places: the food, the dastarkhan, the
water jug, Madinah with the green dome, a mosque courtyard, a closed Quran on a stand, soft light. In a talk about the Prophet ﷺ no
person is drawn at all, because any man in such a picture is taken for him.
Decency (always): women only in long modest dress and hijab, face never drawn; never draw Allah or any holy person; no alcohol,
pigs, crosses, churches, idols, nudity; no written words anywhere.
Return ONLY JSON {"hero": "build and clothes only, with colours and fabric (no face)",
 "shots": [{"k": shot number, "prompt": "..."}, ...]} for ALL the shots you are given."""


def unportrait(pr):
    """owner 2026-12-08: no big faces — a close-up of a person becomes a medium shot of the whole scene"""
    import re
    person = re.search(r"\b(man|woman|boy|girl|hero|old man|person|he|she|his|her)\b", pr, re.I)
    obj_close = re.search(r"close-up (of|on) (a |an |the )?(hand|hands|palm|coin|coins|key|pot|clock|hourglass|sapling|seed|cup|bowl|bread|lamp|candle)", pr, re.I)
    if person and not obj_close:
        pr = re.sub(r"\b(extreme )?close[- ]up( shot| portrait| view)?", "medium-wide shot", pr, flags=re.I)
        pr = re.sub(r"\bportrait\b", "scene", pr, flags=re.I)
    if person and "face small" not in pr:
        pr = pr.rstrip(". ") + ". The faces are not drawn: every person is turned away, the face not visible."
    return pr


# owner 2026-12-09: a reel showed the Prophet's face. In a talk about the Prophet ﷺ no person and no hand is painted (companions: allowed, faceless, 2026-12-10).
SACRED_WORDS = ("payg'ambar", "paygambar", "payg‘ambar", "rasululloh", "rasulullah", "sallallohu", "alayhi vasallam", "alayhissalom", "nabiy",
                "nabi ", "muhammad", "hadis", "hadith")
PEOPLE_RX = (r"\b(man|men|woman|women|boy|boys|girl|girls|child|children|kid|kids|person|people|figure|figures|hero|father|mother|son|daughter|"
             r"teacher|student|worshipper|worshippers|pilgrim|pilgrims|crowd|family|he|she|his|her|him|they|their|hand|hands|palm|palms|finger|fingers|arm|arms)\b")
SACRED_SAFE = ["wide shot of the green dome and white minarets of the Prophet's Mosque in Madinah in soft morning light, large white courtyard umbrellas, empty courtyard, pale blue sky, light sand and green colours",
               "close-up of a low wooden table with a ceramic bowl of plov, round non bread, a blue-white teapot and pomegranates on an embroidered cloth, warm morning light, empty room",
               "medium shot of a closed Quran with a green cover on a carved wooden stand by an open window, soft morning light, a small clay lamp, plain light walls",
               "wide shot of a quiet mosque courtyard with blue tiles and a fountain, morning light, doves on the stones, empty, light blue and sand colours",
               "close-up of a clay water jug and a simple bowl on a woven mat by a mud-brick wall, soft noon light, warm earth colours"]


# owner 2026-12-09: "few pictures, the same ones in every reel" — the places/subjects the painter keeps returning to
PLACES = {"courtyard": ("courtyard", "hovli"), "mud-brick / clay house": ("mud-brick", "mud brick", "clay house", "clay wall", "mud wall"),
          "grape trellis": ("grape trellis", "grape vine", "trellis"), "dastarkhan / low table": ("dastarkhan", "tapchan", "low table", "low wooden table"),
          "wooden table": ("wooden table", "rustic table", "rustic wooden"), "dusty / desert road": ("dusty road", "desert road", "dirt road", "dusty street", "desert"),
          "village street": ("village street", "village road", "poplar"), "bazaar / market": ("bazaar", "market"), "mosque": ("mosque", "mihrab", "minaret"),
          "field / farm": ("field", "plough", "wheat"), "orchard / garden": ("orchard", "garden"), "hills / mountain": ("hill", "mountain"),
          "room interior": ("interior", "room", "kitchen"), "city gate / walled city": ("city gate", "walled city", "gate"), "night sky": ("starry", "night sky", "moon")}


def places_of(v):
    import re
    v = str(v).lower()
    return [k for k, ws in PLACES.items() if any(re.search(r"\b" + re.escape(w) + r"s?\b", v) for w in ws)]


def worn_places(rid, n=5):
    """places used in many shots of the last reels: the painter must choose others"""
    import collections
    try:
        _, vis = recent_art(rid, n)
    except Exception:
        return []
    c = collections.Counter(p for v in vis for p in set(places_of(v)))
    lim = max(4, 0.12 * max(1, len(vis)))
    return [p for p, k in c.most_common() if k >= lim][:8]


def is_sacred(text):
    t = " " + " ".join(str(text).lower().replace("’", "'").replace("ʻ", "'").split()) + " "
    return any(w in t for w in SACRED_WORDS)


def sacred_phrases(ph, role):
    """owner 2026-12-26: ordinary people (no face) may be drawn in a talk that only QUOTES the Prophet ﷺ. Returns the numbers of the phrases
    that stay without people (the phrase before the mention, the whole quote, at least 4 phrases after it), or None = the whole reel."""
    hits = [i for i, p in enumerate(ph) if is_sacred(p["text"])]
    if not hits:
        return set() if not is_sacred(" ".join(p["text"] for p in ph)) else None
    if not role:  # the talk was not analysed: be careful
        return None
    out = set()
    for i in hits:
        end = i + 4
        while end + 1 < len(ph) and role.get(end + 1, {}).get("role") == "hadith_or_ayah":
            end += 1
        beg = i - 1
        while beg - 1 >= 0 and role.get(beg, {}).get("role") == "hadith_or_ayah":
            beg -= 1
        out |= set(range(max(0, beg), min(len(ph), end + 1)))
    return None if len(out) > 0.5 * len(ph) else out  # a story about him: nobody is drawn at all


def has_people(pr):
    import re
    return bool(re.search(PEOPLE_RX, str(pr), re.I))


CHECK_ART = ("You are a very strict art director of a calm Islamic watercolor channel. Look closely at this painting. FIRST find every "
             "visible hand and count its fingers one by one. Then answer ONLY JSON "
             '{"hands": [{"where": "short", "fingers": n}], "ok": true|false, "problem": "short"}. ok=false if ANY of: '
             "a hand with fewer or more than five fingers (a thumb counts as a finger; a fist or a hand in a sleeve is fine), fused, melted, "
             "too long or bent-backwards fingers, two hands merged, any visible bare foot whose toes are not exactly five, a hand or arm that does not connect to a body, a missing or extra limb, "
             "a broken or twisted body; a FACE whose eyes, nose or mouth are drawn (faces must be turned away or hidden), a melted face; a door/gate/window that does not fit its frame, warped or melted buildings, objects of impossible "
             "size or perspective; any letters or writing; a person in an immodest look; the picture does NOT look like a delicate "
             "watercolor and ink sketch on white paper (photo, 3D render, glossy plastic, heavy dark full-frame painting); the obvious "
             "AI look (plastic skin, garbled tiny details, nonsense ornaments).")
CHECK_SACRED = (" THIS PICTURE IS FOR A TALK ABOUT THE PROPHET: ok=false also if ANY human figure, face, hand, arm or silhouette of a "
                "person is visible anywhere, even tiny or far away.")


def gh_vision(text, jpgs):
    """free vision model of GitHub Models (the job's own token, permission models: read) when there is no Gemini key"""
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return None
    import base64
    content = [{"type": "text", "text": text + " Answer with JSON only."}] + [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode(), "detail": "high"}} for p in jpgs]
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


def _art_verdict(d):
    """trust the finger count more than the model's own ok"""
    if not isinstance(d, dict):
        return None
    for h in d.get("hands") or []:
        try:
            if int(h.get("fingers")) not in (0, 5):  # 0 = a fist or a hand in a sleeve
                d["ok"] = False
                d["problem"] = d.get("problem") or f"hand with {h.get('fingers')} fingers"
        except Exception:
            pass
    return d


def gh_text(text, models=("openai/gpt-4.1", "openai/gpt-4.1-mini")):
    """free text model of GitHub Models: the strong judge when Gemini does not answer (owner 2026-12-09: no weak local judge)"""
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        return None, None
    for m in models:
        try:
            rq = urllib.request.Request("https://models.github.ai/inference/chat/completions", data=json.dumps(
                {"model": m, "messages": [{"role": "user", "content": text + " Answer with JSON only."}], "temperature": 0.1,
                 "response_format": {"type": "json_object"}}).encode(), headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
            with urllib.request.urlopen(rq, timeout=120) as r:
                txt = json.loads(r.read().decode("utf-8", "replace"))["choices"][0]["message"]["content"]
            return json.loads(txt[txt.find("{"): txt.rfind("}") + 1]), "github:" + m
        except Exception as e:
            print("gh text", m, str(e)[:150], flush=True)
            time.sleep(5)
    return None, None


def check_art(jpg, sacred=False):
    """owner 2026-12-09: a picture with broken hands, a face, wrong sizes or the AI look is painted again"""
    key = gem.key()
    if not jpg or not os.path.exists(jpg):
        return None
    text = CHECK_ART + (CHECK_SACRED if sacred else "")
    if not key:
        return _art_verdict(gh_vision(text, [jpg]))
    import base64
    data = base64.b64encode(open(jpg, "rb").read()).decode()
    body = json.dumps({"contents": [{"parts": [{"text": text}, {"inline_data": {"mime_type": "image/jpeg", "data": data}}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}).encode()
    for m in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        try:
            req = gem.req(m, body)
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(json.loads(r.read())["candidates"][0]["content"]["parts"][0]["text"])
            if isinstance(d, dict):
                return _art_verdict(d)
        except Exception as e:
            print("art check", m, str(e)[:120], flush=True)
            time.sleep(3)
    v = _art_verdict(gh_vision(text, [jpg]))  # Gemini busy: the GitHub vision model looks instead
    if v is not None:
        return v
    try:  # 2026-12-12: Gemini/GitHub daily limits ran out -> pictures stayed unchecked, no lecture since 09.12.
        # The local vision model (gemma3 in ollama, already running in the produce job) has no daily limit and looks instead.
        body = json.dumps({"model": os.environ.get("LOCAL_MODEL", "gemma3:12b"), "prompt": text + " Answer with JSON only.",
                           "images": [data], "format": "json", "stream": False, "options": {"temperature": 0, "num_predict": 400}}).encode()
        rq = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(rq, timeout=300) as r:
            return _art_verdict(json.loads(json.loads(r.read())["response"]))
    except Exception as e:
        print("art check local", str(e)[:120], flush=True)
    return None


def _check(jpg, sacred):
    """two tries: the free vision models are sometimes busy"""
    for k in range(2):
        v = check_art(jpg, sacred)
        time.sleep(4)  # free tier: a few requests a minute
        if v is not None:
            return v
        time.sleep(20)
    return None


def _things_only(prompt):
    """the same meaning painted with things and places only (no people, no hands): the last chance for a picture that keeps breaking"""
    r, _ = ask("Rewrite this picture description for a watercolor painter so that it shows the SAME meaning with things, food, places,"
               " nature and light only — NO people, NO hands, NO figures. 40-65 words, English. Return ONLY JSON {\"prompt\": \"...\"}.\n\n" + prompt,
               lambda x: isinstance(x, dict) and len(str(x.get("prompt", "")).split()) >= 25 and not has_people(x.get("prompt")), 1200)
    return (r or {}).get("prompt") or SACRED_SAFE[len(prompt) % len(SACRED_SAFE)]


def fix_art(items, got, out, sacred=False):
    """owner 2026-12-09: every painting is looked at; a broken one (fingers, face, body, sizes, AI look) is painted again twice with
    new seeds, then once with things only. A picture that still fails is thrown away (the reel is then stopped by the painted-share
    check). A picture nobody could look at is reported, never trusted blindly."""
    import flux_art, shutil
    fixed, left, unchecked = 0, [], []
    whole, only = (sacred, set()) if isinstance(sacred, bool) else (False, set(sacred))
    for it in items:
        sacred = whole or it["prompt"] in only
        jpg = got.get(it["name"])
        if not jpg:
            continue
        v = _check(jpg, sacred)
        if v is None:
            unchecked.append(it["name"]); continue
        if v.get("ok", False):
            continue
        print(f"art check {it['name']}: {v.get('problem')} {v.get('hands', '')}", flush=True)
        for k in range(3):  # two new seeds, then the same meaning with things only
            t = dict(it, seed=it.get("seed", 1) + 997 * (k + 1)) if k < 2 else dict(it, prompt=_things_only(it["prompt"]), seed=it.get("seed", 1) + 3001)
            new = flux_art.generate([t], out + "_fix")
            if it["name"] in new:
                w = _check(new[it["name"]], sacred)
                if w is not None and w.get("ok", False):
                    shutil.copy(new[it["name"]], jpg); fixed += 1; break
                if w is not None:
                    print(f"art check {it['name']} again: {w.get('problem')}", flush=True)
        else:
            left.append(it["name"])
            got.pop(it["name"], None)  # never show a broken picture
    print(f"art check: repainted {fixed}, thrown away {len(left)}, not checked {len(unchecked)}", flush=True)
    return left, unchecked


def art_mode():
    return os.environ.get("ART_MODE") or settings().get("art_on") or "0"


def flux_prompts(plan, full, ph, mean, role, dshot, speech):
    """the director writes for the painter every picture in detail (flux mode)"""
    idx = {" ".join(p["text"].split()): i for i, p in enumerate(ph)}
    heads = [k for k, s in enumerate(full) if not s.get("continues")]
    rows = []
    for k in heads:
        s = full[k]
        i = next((j for t, j in idx.items() if " ".join(s["says"].split()).startswith(t)), None)
        d = dshot.get(i) or {} if i is not None else {}
        rl = role.get(i, {}).get("role", "own_view") if i is not None else "own_view"
        rows.append(f"{k}: WORDS: {s['says']} || MEANING: {mean.get(i, {}).get('ru', '?') if i is not None else '?'}"
                    + (f" || MUST SEE: {d.get('see')}" if d.get("see") and d.get("see") not in ("library", "literal", "variety") else "")
                    + (f" || ROLE: {ROLE_RU.get(rl, rl)}" if rl != "own_view" else ""))
    got, hero = {}, ""
    quiet = sacred_phrases(ph, role) if is_sacred(speech) else set()  # None = the whole reel has no people and no hands
    t_of = [p["start"] for p in ph]
    def shot_sacred(k):  # every phrase heard while this picture is on the screen
        if quiet is None:
            return True
        nxt = next((full[j]["start"] for j in heads if j > k), 1e9)
        return any(full[k]["start"] - 0.05 <= t_of[i] < nxt - 0.05 for i in quiet) or is_sacred(full[k]["says"])
    strict = {k for k in heads if shot_sacred(k)}
    sacred = quiet is None
    plan["sacred"] = sacred
    print(f"sacred: whole reel {sacred}, shots without people {len(strict)} of {len(heads)}", flush=True)
    no_people = ("\n\nTHIS TALK IS ABOUT THE PROPHET ﷺ: in EVERY shot of this reel paint NO people, NO hands, NO figures"
                 " at all — only things, food, places, nature and light that show the meaning.") if sacred else (
                 f"\n\nIN THIS REEL THE PROPHET ﷺ IS QUOTED. In shots {sorted(strict)} paint NO people, NO hands, NO figures at all, only things, places,"
                 " nature and light. In ALL OTHER shots ordinary people of today are allowed and wanted (face turned away, not visible):"
                 " show what the viewer himself does in his life (this overrides the rule about the whole talk).") if strict else ""
    worn = worn_places(plan["rid"]) if plan.get("rid") else []
    variety = ("\n\nCLEAR FIRST, THEN DIFFERENT (owner 2026-12-26): neighbouring shots differ in framing and subject, but never pay for"
               " variety with an unclear picture. The main image of the talk may come back 2-3 times in a NEW STATE (dry, growing, full of fruit)."
               + (f" Often used in the last reels, avoid when something else is just as clear: {', '.join(worn)}." if worn else ""))
    for c0 in range(0, len(rows), 10):
        part = rows[c0:c0 + 10]
        keep = f"\n\nTHE HERO OF THIS REEL (copy word for word): {hero}" if hero and not sacred else ""
        r, mdl = ask(PAINTER_RULES + style_lessons() + owner_wishes() + no_people + keep + variety + f"\n\nWHOLE SPEECH: {speech}\n\nSHOTS:\n" + "\n".join(part),
                     lambda x: isinstance(x, dict) and isinstance(x.get("shots"), list) and len(x["shots"]) >= 0.8 * len(part), 8000, strong=True)
        print(f"painter part {c0 // 10 + 1}: {mdl}, {len((r or {}).get('shots', []))} pictures", flush=True)
        if not r:
            continue
        hero = hero or str(r.get("hero") or "")
        for y in r["shots"]:
            try:
                k, pr = int(y["k"]), " ".join(str(y.get("prompt") or "").split())
            except Exception:
                continue
            if k in heads and len(pr.split()) >= 30:
                got[k] = unportrait(pr)
    if strict:  # a person or a hand slipped in: ask once more for things only, else a safe still life
        bad = [k for k, v in got.items() if k in strict and has_people(v)]
        if bad:
            r, _ = ask(PAINTER_RULES + no_people + "\n\nRewrite these pictures WITHOUT any people, hands or figures (things and places only):\n"
                       + "\n".join(f"{k}: WORDS: {full[k]['says']} || OLD: {got[k]}" for k in bad),
                       lambda x: isinstance(x, dict) and isinstance(x.get("shots"), list), 4000, strong=True)
            for y in (r or {}).get("shots", []):
                try:
                    k, pr = int(y["k"]), " ".join(str(y.get("prompt") or "").split())
                except Exception:
                    continue
                if k in bad and len(pr.split()) >= 25 and not has_people(pr):
                    got[k] = pr
            for n, k in enumerate(k for k in bad if has_people(got[k])):
                got[k] = SACRED_SAFE[(k + n) % len(SACRED_SAFE)]
        hero = "" if sacred else hero
        print(f"sacred talk: no people; {len(bad)} pictures rewritten", flush=True)
    order = sorted(got)  # one place in too many shots (or in two neighbouring ones): those shots get another place
    seen, again = {}, []
    for n, k in enumerate(order):
        pl = places_of(got[k])
        prev = places_of(got[order[n - 1]]) if n else []
        if any(seen.get(p, 0) >= 3 for p in pl) or (n and set(pl) & set(prev)):
            again.append(k)
        for p in pl:
            seen[p] = seen.get(p, 0) + 1
    if again:
        r, _ = ask(PAINTER_RULES + no_people + variety + "\n\nThese pictures repeat a place already used in this reel. Rewrite each with the SAME"
                   " meaning in a DIFFERENT place or as a still life of things. Places already used: " + ", ".join(sorted(seen)) + "\n"
                   + "\n".join(f"{k}: WORDS: {full[k]['says']} || OLD: {got[k]}" for k in again),
                   lambda x: isinstance(x, dict) and isinstance(x.get("shots"), list), 6000, strong=True)
        n_new = 0
        for y in (r or {}).get("shots", []):
            try:
                k, pr = int(y["k"]), " ".join(str(y.get("prompt") or "").split())
            except Exception:
                continue
            if k in again and len(pr.split()) >= 25 and not (k in strict and has_people(pr)):
                got[k] = unportrait(pr); n_new += 1
        print(f"variety: {len(again)} pictures repeated a place, {n_new} rewritten", flush=True)
    plan["hero"] = hero
    plan["sacred_visuals"] = [got[k] for k in sorted(strict) if k in got]  # the picture checker is strict for these
    last = ""
    for k, s in enumerate(full):
        if not s.get("continues"):
            last = got.get(k, "")
        s["visual"] = last
        s.pop("fresh", None)
    hw = [w.strip(".,!?").lower() for w in plan.get("hook", "").split()][:3]
    cov = next((full[k]["visual"] for k in heads if full[k]["visual"] and all(w in full[k]["says"].lower() for w in hw)), None)
    plan["cover_visual"] = cov or next((full[k]["visual"] for k in heads if full[k]["visual"]), None)
    print(f"painter: {len(got)} of {len(heads)} pictures described; hero = {hero}")
    if heads and len(got) < 0.85 * len(heads):  # owner 2026-12-03: a reel of flat icons instead of paintings is never published
        plan.setdefault("quality_flags", []).append(f"fallback-like: painter described only {len(got)} of {len(heads)} pictures")


DIRECTOR_RULES = """You are the director of eslarma.uz reels and you work exactly like the human director who made the best reel
(0018 "Hali emas — hech qachonmi?", 1600 views). His method:
1. Understand the whole talk (see SPEECH ANALYSIS) and choose ONE WORLD that carries it (e.g. a traveller with his camel on the desert road
   to a walled city; a village orchard; a home; a road in the hills) as the thread of the talk, but (owner 2026-12-09) every shot
   still gets its OWN subject and place: never the same place in neighbouring shots, at most twice per reel.
2. For EVERY phrase decide what is on the screen so that the viewer SEES the meaning of exactly these words:
   - WIDE: the world and the hero in it; MEDIUM: the hero doing what is said; DETAIL: one object big on a plain card
     (setting "card") when the words name a thing or a time ("bu yil" -> calendar labelled BU YIL, "vaqt" -> hourglass).
   - Objects show the meaning by their STATE: gate closed = not yet, gate open = the time has come; tree green = not ready, ripe = rewarded;
     a child reaching = impatience; prison door open but nobody leaves = refusing to leave before the name is cleared.
   - A quoted wrong view is shown as a mistake; a dua -> library scene "dua"; the Prophet's words -> "green_dome" or library "green_dome_night".
3. A LIBRARY SCENE may be used instead of parts when it shows the meaning exactly (janoza, dua, prayer, grave, quarrel, lie, pay_debt...).
4. Never draw the Prophet, companions or any face; max 3 props and 2 actors. No words on the screen: the PICTURE must say it
   (a label is allowed only on a calendar, scroll, debt paper or milestone, max 12 letters). Do not repeat the same composition.
5. Change the shot type often (wide -> detail -> medium), never the same picture twice in a row unless the phrase continues.
EXAMPLE (reel 0018):
 "Vaqti kelmadi degani" -> {"type":"wide","scene":"","setting":"desert","props":[{"name":"city_gate","state":"closed","slot":"center","depth":"far"},{"name":"camel","slot":"left","depth":"mid"}],"actors":[{"kind":"man","action":"stand","slot":"left2","back":true}]}
 "hali vaqti bo'lmadi degani" -> {"type":"detail","scene":"","setting":"card","props":[{"name":"hourglass","slot":"center","depth":"near"}]}
 "Bu yil emas, keyingi yil." -> {"type":"detail","scene":"","setting":"card","props":[{"name":"calendar","label":"BU YIL","slot":"center","depth":"near"}]}
 "Yusuf alayhissalom" -> {"type":"wide","scene":"","setting":"desert_night","props":[{"name":"prison_tower","slot":"center","depth":"mid"}]}
 "Yosh bola zaif-da, hozir bo'lsin deydi" -> {"type":"medium","scene":"","setting":"desert","props":[{"name":"fruit_tree","state":"green","slot":"right","depth":"mid"},{"name":"child","state":"reach","slot":"center","depth":"mid"}]}
 "Komil inson kuta oladi" -> {"type":"wide","scene":"","setting":"desert","props":[{"name":"fruit_tree","state":"ripe","slot":"right","depth":"mid"}],"actors":[{"kind":"man","action":"stand","slot":"left","back":true}]}
 "nafs ustidan hukmronlik" -> {"type":"wide","scene":"","setting":"desert","props":[{"name":"city_gate","state":"open","slot":"center","depth":"far"},{"name":"camel","slot":"left","depth":"mid"}],"actors":[{"kind":"man","action":"walk_in","slot":"left"}]}
6. PEOPLE ACT: use the part "person" with a pose so the viewer sees the action of the words — two persons facing each other
   (talk / give), a man sitting on a tapchan with his family, an old man with a stick, a man crouching to a child, a man carrying a
   sack (burden, debt), a man walking away, kneeling in prayer, hands raised in dua. Everyday things are concrete: car, tapchan with
   food, bazaar stall, bank, a big house next to a small hut, coins, phone.
7. FIRST write "see": one short sentence — what the viewer must SEE so that he understands these words — then build exactly that.
   Prefer composing with parts; use a library scene only for dua, janoza, grave, prayer, kaaba, green dome, quarrel, lie, pay_debt.
MORE EXAMPLES:
 "Kattadur, kichikdur, koshonadur, cho'ldivordur, lekin uyingiz bor" -> {"see":"a big house and a small hut, both are homes","type":"wide","setting":"village","props":[{"name":"houses_mix","slot":"center","depth":"mid"}]}
 "O'g'lingiz bor, qizingiz bor, nabirangiz bor" -> {"see":"an old man sits on the tapchan with his son, daughter and grandchild","type":"medium","setting":"village","props":[{"name":"tapchan","slot":"center","depth":"mid"},{"name":"person","state":"oldman-sit-right","slot":"left","depth":"mid"},{"name":"person","state":"boy-stand-left","slot":"right","depth":"mid"}]}
 "Mashinangizni ko'rganingizda qalbingiz yayraydi" -> {"see":"a man looks at his car in the yard","type":"medium","setting":"village","props":[{"name":"car","state":"left","slot":"right","depth":"mid"},{"name":"person","state":"man-stand-right","slot":"left","depth":"mid"}]}
 "Ko'rpangga qarab oyoq uzatmaysanmi?" -> {"see":"a man under a too short blanket, his feet stick out: live within your means","type":"medium","setting":"room_day","props":[{"name":"short_blanket","slot":"center","depth":"mid"}]}
 "Nimaga shoshilasan?" -> {"see":"a young man hurries along the road","type":"medium","setting":"village","props":[{"name":"person","state":"man-walk-right","slot":"left","depth":"mid"}]}
 "1200 dollarga iPhone oladi" -> {"see":"a young man holds out coins for a new phone","type":"detail","setting":"card","props":[{"name":"phone","slot":"center","depth":"mid"},{"name":"coins","slot":"left","depth":"near"}]}
 Sport, dumbbells or a gym ONLY when the talk is about sport; a big word on the screen is never a picture.
 "Qarz berib turing" -> {"see":"one man gives money to another","type":"medium","setting":"village","props":[{"name":"person","state":"man-give-right","slot":"left","depth":"mid"},{"name":"person","state":"man-stand-left","slot":"right","depth":"mid"},{"name":"coins","slot":"center","depth":"near"}]}
Return ONLY JSON {"world": "one sentence", "shots": [{"i": phrase index, "see": "...", "type": "...", "scene": "library scene name or empty",
 "setting": "...", "props": [...], "actors": [...], "camera": "push|pull|left|right"}, ...]} for ALL the phrases you are given."""


BANNED = ("paper", "banknote", "screen", "sign ", "calendar", "letter", "number", "text", "open book", "open quran", "page", "prophet", "angel",
          "face", "smil", "eyes", "portrait", "newspaper", "document", "ticket")


def recent_art(rid, n=3):
    """palettes and pictures of the last n planned reels, so a new reel never looks like them"""
    import glob
    ps = [p for p in sorted(glob.glob(os.path.join(ROOT, "data/plans/*.json")), key=lambda p: json.load(open(p, encoding="utf-8")).get("planned_at", ""))
          if not p.endswith(f"{rid}.json")][-n:]
    pl = [json.load(open(p, encoding="utf-8")) for p in ps]
    return [p.get("palette") for p in pl], [s.get("visual") for p in pl for s in p.get("shots", []) if s.get("visual") and not s.get("continues")]


def safe_visual(v):
    v = " ".join(str(v or "").split())
    import re  # one recognisable Uzbek look instead of the model's European default
    for who, look in ((r"\b(young |old |elderly |lone )?man\b", "man in white skullcap and dark blue chapan coat"), (r"\b(young |old |elderly )?woman\b", "woman in long hijab"),
                      (r"\bmen\b", "men in white skullcaps and dark coats"), (r"\b(boy|child)\b", "small boy in a white skullcap")):
        if "skullcap" not in v and "hijab" not in v:
            v = re.sub(who, look, v, count=1)
    return v if 5 <= len(v.split()) <= 45 and not any(b in v.lower() + " " for b in BANNED) else ""


def lessons():
    try:
        return "\n" + open(os.path.join(ROOT, "growth/lessons.md"), encoding="utf-8").read()[:2000]
    except Exception:
        return ""


def house_rules():
    try:
        return "\n\nHOUSE RULES:\n" + open(os.path.join(ROOT, "growth/knowledge.md"), encoding="utf-8").read().split("# How the program works")[0][:2500] + lessons()
    except Exception:
        return ""


def style_lessons():
    """lessons from stronger channels (tools/style_scout.py, weekly)"""
    try:
        L = json.load(open(os.path.join(ROOT, "growth/style_lessons.json"), encoding="utf-8")).get("lessons") or []
        return ("\n\nLESSONS FROM MUCH STRONGER CHANNELS (they get 300k-1M views, we get ~100: follow them, also in drawing style, colours and composition; only the rules about faces, hands and the Prophet above never change): " + " | ".join(L[:12])) if L else ""
    except Exception:
        return ""


def owner_wishes():
    try:
        n = json.load(open(os.path.join(ROOT, "data/state.json"), encoding="utf-8")).get("wishes") or []
        return ("\n\nTHE OWNER'S CORRECTIONS FOR THE PICTURES (he is the boss of the design; obey every one in every picture, they override"
                " anything above; they may be in Russian): " + " | ".join(str(x)[:600] for x in n[-20:])) if n else ""
    except Exception:
        return ""


def phrases_of(tpath, subs):
    """split the corrected text at commas / every ~6 words; times come from the whisper word map"""
    from plan_util import build_words2
    out = []
    for i in sorted(int(k) for k in subs):
        seg, cur = [], []
        for w in build_words2(tpath, {i: subs[str(i)]}):
            cur.append(w)
            d = cur[-1]["e"] - cur[0]["s"]
            if (w["w"][-1] in ",.?!:;" and d >= 0.85) or (len(cur) >= 6 and d >= 2.2) or d >= 4.0:
                seg.append(cur); cur = []
        if cur:
            if seg and cur[-1]["e"] - cur[0]["s"] < 1.0:
                seg[-1] += cur
            else:
                seg.append(cur)
        out += seg
    return [{"start": round(p[0]["s"], 2), "text": " ".join(w["w"] for w in p)} for p in out]


def hook_lines(subs):
    """short complete sentences of the speech itself: the only titles a small model may choose"""
    out = []
    for i in sorted(subs, key=int):
        for x in re.split(r"(?<=[.?!])\s+", subs[i].strip()):
            x = x.strip(" ;")
            if x[-1:] in ".?!" and 3 <= len(x.split()) <= 8 and len(x) <= 60 and x not in out:
                out.append(x[:1].upper() + x[1:])
    return out


# The owner's rule (2026-11-28): no begging. No "subscribe", "write in the comments", "send it to a friend", no 👇.
# Caption = the speaker's words + source + hashtags; comment = a short sincere dua on the topic.
DUAS = {"qarz": "Alloh barchamizni qarzdan va uning g'amidan O'z panohida asrasin.", "sabr": "Alloh barchamizga sabr va xotirjamlik ato etsin.",
        "shukr": "Alloh barchamizni ne'matlariga shukr qiluvchi bandalaridan qilsin.", "rizq": "Alloh barchamizga halol va pokiza rizq nasib etsin.",
        "tarbiya": "Alloh barchamizga farzandlarimizni solih qilib tarbiyalashni nasib etsin.", "namoz": "Alloh namozlarimizni qabul qilsin.",
        "nikoh": "Alloh oilalarimizga baraka va totuvlik bersin.", "oila": "Alloh oilalarimizga baraka va totuvlik bersin.",
        "ilm": "Alloh barchamizga foydali ilm nasib etsin.", "tavba": "Alloh barchamizning tavbalarimizni qabul qilsin.",
        "baraka": "Alloh hayotimizga baraka bersin.", "ota-ona": "Alloh ota-onalarimizdan rozi bo'lsin."}
DUA = "Alloh barchamizga eshitganimizga amal qilishni nasib etsin."
BEG = ("yuboring", "izoh", "obuna", "👇", "fikringiz", "nima deysiz", "ta'sir qildi", "davomini", "yozing", "layk", "saqlab qo'ying")


SHARE = "📌 Buni kerakli odamga yuboring."


def calm_texts(plan):
    """caption with a question and a share line (owner 2026-12-03, reverses the 2026-11-28 no-begging rule: reach fell 10x after it);
    the comment is a dua on the reel's topic"""
    keep = [l for l in str(plan.get("caption") or "").split("\n") if not any(b in l.lower() for b in ("obuna", "layk"))]
    cap = "\n".join(keep)
    if "yuboring" not in cap.lower():
        cap = cap.replace("🎙 @abdulloh.domla", SHARE + "\n\n🎙 @abdulloh.domla", 1) if "🎙 @abdulloh.domla" in cap else cap.rstrip() + "\n\n" + SHARE
    while "\n\n\n" in cap:
        cap = cap.replace("\n\n\n", "\n\n")
    if "@abdulloh.domla" not in cap:
        cap = cap.rstrip() + "\n\n🎙 @abdulloh.domla"
    if "#eslarma" not in cap:
        cap = cap.rstrip() + "\n\n" + (settings().get("hashtags") or "#islom #eslatma #abdullohdomla #eslarma #nasihat #iymon")
    topic = str(plan.get("topic") or "").lower()
    plan["caption"] = cap.strip()
    plan["comment"] = next((v for k, v in DUAS.items() if topic.startswith(k) or k in topic), DUA)
    plan["cta"] = ""
    return plan


def safe_texts(hook, rid):
    """caption and comment from fixed, correct Uzbek phrases around a title that the speaker said himself"""
    cap = f"{hook}\n\n🎙 @abdulloh.domla\n\n{settings().get('hashtags') or '#islom #eslatma #abdullohdomla #eslarma #nasihat #iymon'}"
    return {"hook": hook, "caption": cap, "comment": DUA}


def cmd_plan(src):
    import scenelib
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import qa, stt
    if os.environ.get("NO_STT") != "1":
        stt.build(src, os.path.join("/tmp", src))
    rid, tpath, ppath = paths(src)
    t = json.load(open(tpath, encoding="utf-8"))
    segs = t["segments"]
    dur = t.get("duration") or segs[-1]["end"]
    flags, models = [], set()
    raw = "\n".join(f"{i}: {s['text'].strip()}" + (f"    || second recogniser: {s['alt']}" if s.get("alt") and s.get("agree", 1) < 0.97 else "")
                    for i, s in enumerate(segs))
    if t.get("agreement") is not None and t["agreement"] < 0.75:
        flags.append(f"fallback-like: speech unclear, two recognisers agree only {t['agreement']:.0%}")

    # 1. correct the whole text at once (context helps), then let a strong editor check it
    def ok_text(r):
        s = r.get("subtitles") if isinstance(r, dict) else None
        return isinstance(s, dict) and all(uz_clean(uz_latin(s.get(str(i), ""))) for i in range(len(segs)))
    note, subs = "", None
    for rnd in range(2):
        r, m = ask(f"{TEXT_RULES}{note}\n\nWHISPER SEGMENTS:\n{raw}", ok_text, 2500)
        if not r:
            break
        models.add(m)
        subs = {str(i): uz_latin(r["subtitles"][str(i)]) for i in range(len(segs))}
        rev = qa.sub_review(subs)
        if not rev or not rev.get("bad"):
            break
        note = f"\nYour previous version was rejected in lines {rev['bad']}: {rev.get('note', '')}. Previous: {json.dumps(subs, ensure_ascii=False)}"
    if not subs:  # the Uzbek recogniser's own text is good enough to continue; QA still judges it
        subs = {str(i): uz_latin(s["text"]) for i, s in enumerate(segs)}
        flags.append("subtitles taken from the recogniser without an editor")
        if t.get("model") != "kotib+rubai" or not all(uz_clean(v) for v in subs.values()):
            raise SystemExit("planner: no model could correct the text")
    speech = " ".join(subs[str(i)] for i in range(len(segs)))

    def ok_meta(m):
        return isinstance(m, dict) and all(str(m.get(k) or "").strip() for k in ("hook", "caption", "comment")) \
            and "#eslarma" in m["caption"] and len(m["hook"].split()) <= 8
    meta, mm = ask(f"{META_RULES}{_growth_notes()}\n\nSPEECH ({dur:.1f} s):\n{speech}", ok_meta, 900)
    if not meta:  # 2026-12-29: every model was busy (429) and 7 lectures stopped -> the speaker's own words, no model needed
        meta, mm = {"topic": "", "metaphor": "", "hook": "-", "caption": "#eslarma", "comment": DUA}, "none"
        flags.append("title and caption without a model")
    models.add(mm)
    plan = {k: meta.get(k) for k in ("topic", "metaphor", "hook", "caption", "comment")}
    if not str(mm).startswith("gemini-"):  # a small model must not write Uzbek or Arabic of its own: only the speaker's words + fixed phrases
        lines = hook_lines(subs)
        hk = None
        if lines:
            hk, _ = ask("From this speech choose the line that works best as the title of a short video: clear without context, intriguing, "
                        'on the main topic. Return ONLY JSON {"i": line number}.\n\n' + "\n".join(f"{i}: {x}" for i, x in enumerate(lines)),
                        lambda r: isinstance(r, dict) and str(r.get("i", "")).isdigit() and int(r["i"]) < len(lines), 60)
        if hk:
            title = lines[int(hk["i"])]
        else:  # 2026-12-29: no model answered -> a question the speaker asked, else his first short sentence
            first = " ".join(subs[str(i)] for i in range(min(3, len(segs)))).split()
            title = next((x for x in lines if x.endswith("?")), None) or (lines[0] if lines else " ".join(first[:6]).rstrip(",.;:") + "...")
            flags.append("title chosen without a model")
        plan.update(safe_texts(title, rid))
    plan["hook"], plan["cta"], plan["subtitles"] = uz_latin(plan["hook"]), "", subs
    calm_texts(plan)

    # 2. one library scene per phrase
    ph = phrases_of(tpath, subs)

    def ok_pick(r):
        s = r.get("scenes") if isinstance(r, dict) else None
        try:
            return {int(x["i"]) for x in s} >= set(range(len(ph))) and all(x.get("scene") in scenelib.SCENES or x.get("scene") == "none" for x in s)
        except Exception:
            return False
    # 2a. the MEANING of every phrase in Uzbek context (not word by word); the owner's explanations win
    taught = owner_meanings()

    def ok_mean(x):
        try:
            return {int(y["i"]) for y in x["meanings"] if str(y.get("meaning_ru") or "").strip()} >= set(range(len(ph)))
        except Exception:
            return False
    told = "".join(f"\n- \"{k}\" = {v}" for k, v in list(taught.items())[-40:])
    # 2a-0. understand the whole talk first, like a human listener: main idea, who says what, quotes / irony / hints
    numbered = "\n".join(f"{i}: {p['text']}" for i, p in enumerate(ph))
    an, _ = ask(f"{STORY_RULES}\n\nWHOLE SPEECH: {speech}\n\nPHRASES:\n{numbered}",
                lambda x: isinstance(x, dict) and str(x.get("main_idea_ru") or "").strip() and isinstance(x.get("parts"), list) and x["parts"], 2500, strong=True)
    role = {}
    for part in (an or {}).get("parts", []):
        try:
            for k in range(int(part["from"]), int(part["to"]) + 1):
                role[k] = {"role": str(part.get("role") or "own_view"), "point": str(part.get("point_ru") or "")}
        except Exception:
            pass
    plan["analysis"] = an or {}
    print("main idea:", (an or {}).get("main_idea_ru"), "| roles:", sorted({r["role"] for r in role.values()}))
    story = ("\n\nSPEECH ANALYSIS:\nmain idea: " + str(an.get("main_idea_ru")) + "\n" +
             "\n".join(f"phrases {x.get('from')}-{x.get('to')}: {ROLE_RU.get(x.get('role'), x.get('role'))} — {x.get('point_ru')}" for x in an["parts"])) if an else ""
    mr, _ = ask(f"{MEANING_RULES}" + (f"\n\nTHE OWNER COMMENTED ON THESE PHRASES (spoken notes, take their idea into account):{told}" if told else "") + story +
                f"\n\nWHOLE SPEECH: {speech}\n\nPHRASES:\n{numbered}", ok_mean, 3000)
    mean = {int(y["i"]): {"ru": str(y["meaning_ru"]).strip(), "sure": float(y.get("sure") or 0)} for y in (mr or {}).get("meanings", []) if str(y.get("i", "")).isdigit()}
    # self-check instead of asking the owner: unclear phrases are thought over once more, with the whole speech around them
    unsure = [i for i in range(len(ph)) if mean.get(i, {}).get("sure", 0) < 0.7 and norm(ph[i]["text"]) not in taught]
    if unsure:
        ctx = "\n".join(f"{i}: {p['text']}" + ("   <-- RETHINK" if i in unsure else f"   (= {mean.get(i, {}).get('ru', '')})") for i, p in enumerate(ph))
        rr, _ = ask(f"{MEANING_RULES}\n\nThink again about the lines marked RETHINK: read the lines before and after them, the speaker continues one thought. "
                    "Give your best understanding of what he means there.\n\nWHOLE SPEECH: " + speech + "\n\nPHRASES:\n" + ctx,
                    lambda x: isinstance(x, dict) and isinstance(x.get("meanings"), list), 2000)
        for y in (rr or {}).get("meanings", []):
            k = int(y["i"]) if str(y.get("i", "")).isdigit() else -1
            if k in unsure and str(y.get("meaning_ru") or "").strip() and float(y.get("sure") or 0) >= mean.get(k, {}).get("sure", 0):
                mean[k] = {"ru": str(y["meaning_ru"]).strip(), "sure": float(y.get("sure") or 0)}
        print(f"rethought {len(unsure)} unclear phrases, still unclear: {sum(mean.get(i, {}).get('sure', 0) < 0.7 for i in unsure)}")
    for i, p in enumerate(ph):  # the owner's spoken note makes the phrase clear; his words stay a hint for the model, not the text itself
        if norm(p["text"]) in taught and i in mean:
            mean[i]["sure"] = max(mean[i]["sure"], 0.9)
    plan["meanings"] = [{"i": i, "uz": p["text"], "ru": mean.get(i, {}).get("ru", ""), "sure": mean.get(i, {}).get("sure", 0)} for i, p in enumerate(ph)]
    listing = "\n".join(f"{i}: {p['text']}   || MEANING: {mean.get(i, {}).get('ru', '?')}"
                         + (f"   || ROLE: {ROLE_RU.get(role[i]['role'], role[i]['role'])}" if role.get(i, {}).get("role", "own_view") != "own_view" else "")
                         for i, p in enumerate(ph))
    import datetime, open_art, art_prompts
    used_pal, used_vis = recent_art(rid)
    free = [p for p in open_art.PALETTES if p not in used_pal]
    plan["palette"] = free[int(hashlib.md5(rid.encode()).hexdigest(), 16) % len(free)]
    if settings().get("palette") in open_art.PALETTES:
        plan["palette"] = settings()["palette"]
    plan["planned_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    wish = owner_wishes() + house_rules()
    r, m = ask(f"{PICK_RULES}{wish}{learned_text()}\n\nSCENES\n{scenelib.catalog()}\n\nWHOLE SPEECH: {speech}\n\nPHRASES:\n{listing}", ok_pick, 4000)
    if not r:
        raise SystemExit("planner: no model could pick scenes")  # never guess pictures
    models.add(m)

    def ok_theme(x):
        return isinstance(x, dict) and len([s for s in x.get("theme") or [] if s in scenelib.SCENES]) >= 4
    th, _ = ask("Choose the 6 scenes that best illustrate the MAIN TOPIC of the whole speech below (not single words).\n"
                f'Return ONLY JSON {{"theme": ["scene", ...]}}.\n\nSCENES\n{scenelib.catalog()}\n\nWHOLE SPEECH: {speech}', ok_theme, 200)
    theme = [s for s in (th or {}).get("theme", []) if s in scenelib.SCENES]
    print("theme:", theme)
    pics, cover_pic = {}, None
    pr, _ = (None, None) if art_mode() in ("0", "flux") else ask(f"{PIC_RULES}{owner_wishes()}\n\nWHOLE SPEECH: {speech}\n\nPHRASES:\n" + "\n".join(f"{i}: {p['text']}" for i, p in enumerate(ph)),
                lambda x: isinstance(x, dict) and isinstance(x.get("pics"), list) and sum(pic_ok(y.get("pic")) for y in x["pics"] if isinstance(y, dict)) >= 0.8 * len(ph), 4000)
    if pr:
        pics = {int(y["i"]): " ".join(y["pic"].split()) for y in pr["pics"] if isinstance(y, dict) and str(y.get("i", "")).isdigit() and pic_ok(y.get("pic"))}
        cover_pic = pr.get("cover") if pic_ok(pr.get("cover")) else None
    print(f"own pictures: {len(pics)} of {len(ph)}")

    art_off = art_mode() in ("0", "flux")  # flux: planned like the drawn scenes, then the painter gets every picture described

    def fresh():  # topic scenes (with paintings: only those that still have an unseen painting)
        return list(theme) if art_off else [s for s in theme if any(v not in shown for v in art_prompts.ART.get(s, []))]
    pick = {int(x["i"]): x for x in r["scenes"]}
    # 2b. a second look: does each chosen scene really show the meaning? a wrong one is dropped, never shown
    desc = dict(l[2:].split(": ", 1) for l in scenelib.catalog().splitlines() if l.startswith("- ") and ": " in l)
    chk = [i for i in range(len(ph)) if pick[i]["scene"] in desc]
    vr, _ = ask(VERIFY_RULES + "\n\n" + "\n".join(f"{i}: phrase: {ph[i]['text']} | meaning: {mean.get(i, {}).get('ru', '?')} | picture: {desc[pick[i]['scene']]}" for i in chk),
                lambda x: isinstance(x, dict) and isinstance(x.get("checks"), list) and len(x["checks"]) >= 0.9 * len(chk), 1500) if chk else (None, None)
    bad = {int(y["i"]) for y in (vr or {}).get("checks", []) if str(y.get("i", "")).isdigit() and y.get("fits") is False}
    vr_scenes = {i: pick[i]["scene"] for i in chk}
    if bad:
        rr, _ = ask(f"{PICK_RULES}\n\nSCENES\n{scenelib.catalog()}\n\nWHOLE SPEECH: {speech}\n\nThe first choice did NOT show the meaning of these phrases. "
                    "Choose ANOTHER scene for each (never the rejected one), or \"none\" if really nothing fits:\n" +
                    "\n".join(f"{i}: {ph[i]['text']}   || MEANING: {mean.get(i, {}).get('ru', '?')}   || rejected: {pick[i]['scene']}" for i in sorted(bad)),
                    lambda x: isinstance(x, dict) and isinstance(x.get("scenes"), list), 1500)
        second = {int(y["i"]): y.get("scene") for y in (rr or {}).get("scenes", []) if str(y.get("i", "")).isdigit()}
        for i in bad:
            alt = second.get(i)
            pick[i]["scene"] = alt if alt in scenelib.SCENES and alt != vr_scenes.get(i) else "none"
        print("second choice:", {i: pick[i]["scene"] for i in sorted(bad)})
    for i in range(len(ph)):  # what the analysis knows for sure: a dua is shown as a dua, a hadith with the Prophet's mosque
        rl = role.get(i, {}).get("role")
        if rl == "dua":
            pick[i]["scene"] = "dua"
        elif rl == "hadith_or_ayah" and pick[i]["scene"] in ("none", "question"):
            pick[i]["scene"] = "green_dome_night"
    doubts = [i for i in range(len(ph)) if len(ph[i]["text"].split()) >= 2 and norm(ph[i]["text"]) not in taught and (i in bad or mean.get(i, {}).get("sure", 0) < 0.7)]
    plan["unclear"] = [{"i": i, "uz": ph[i]["text"], "ru": mean.get(i, {}).get("ru", ""), "why": "no fitting picture" if i in bad else "meaning unclear"} for i in doubts]
    # the owner is NOT asked (his wish 2026-11-28): a phrase without a fitting picture keeps the previous / topic picture,
    # the gap is remembered in data/learn.json and reported every 4 reels. Questions only if settings ask_owner = 1.
    plan["doubts"] = [d for d in plan["unclear"] if d["why"] == "meaning unclear"][:1] if settings().get("ask_owner") == "1" else []
    print(f"meaning: {len(mean)} of {len(ph)}, wrong pictures dropped: {sorted(bad)}, doubts: {len(plan['doubts'])}")
    try:  # remember what fitted and what did not: the next reels learn from it
        L = learn_load()
        L.setdefault("pairs", []).extend({"ru": mean.get(i, {}).get("ru", ""), "scene": desc_scene, "ok": i not in bad, "rid": rid}
                                         for i, desc_scene in ((i, r_scene) for i, r_scene in vr_scenes.items()) if mean.get(i, {}).get("ru"))
        for i in bad:
            k = mean.get(i, {}).get("ru", "")
            if k:
                L.setdefault("gaps", {})[k] = L["gaps"].get(k, 0) + 1
        learn_save(L)
    except Exception as e:
        print("learn save failed:", str(e)[:200])
    # 2c. the director: a picture composed for exactly these words, in one world (how reel 0018 was made); a composed
    #     picture that the second look does not accept falls back to the library scene chosen above
    dshot = {}
    if settings().get("director", "1") == "1":
        import compose

        def ok_dir(x):
            return isinstance(x, dict) and isinstance(x.get("shots"), list) and len(x["shots"]) >= 0.8 * len(ph)
        lines = listing.split("\n")
        dr, world = {"shots": []}, ""
        for c0 in range(0, len(lines), 10):
            part = "\n".join(lines[c0:c0 + 10])
            keep = f"\n\nTHE WORLD OF THIS REEL (keep it): {world}" if world else ""
            ri, mdl = ask(DIRECTOR_RULES + learned_text() + story + keep +
                          f"\n\nLIBRARY SCENES\n{scenelib.catalog()}\n\nPARTS\n{compose.catalog_text()}\n\nWHOLE SPEECH: {speech}\n\n"
                          f"PHRASES (only these, keep their numbers):\n{part}",
                          lambda x: isinstance(x, dict) and isinstance(x.get("shots"), list) and len(x["shots"]) >= 0.7 * len(lines[c0:c0 + 10]), 4000, strong=True)
            print(f"director part {c0 // 10 + 1}: {mdl}, {len((ri or {}).get('shots', []))} shots", flush=True)
            if ri:
                world = world or str(ri.get("world") or "")
                dr["shots"] += ri["shots"]
        dr["world"] = world
        dr = dr if dr["shots"] else None

        def describe(d):
            if d.get("scene") in desc:
                return desc[d["scene"]]
            parts = [compose.PROPS[q["name"]][2] + (f" ({q.get('state')})" if q.get("state") else "") + (f' labelled "{q.get("label")}"' if q.get("label") else "")
                     for q in d.get("props", []) if isinstance(q, dict) and q.get("name") in compose.PROPS]
            parts += [f"a {a.get('kind', 'man')} ({a.get('action', 'stand')})" for a in d.get("actors", []) if isinstance(a, dict)]
            return (d.get("see") or "") + " — " + (d.get("setting") or "") + ": " + "; ".join(parts)
        for d in (dr or {}).get("shots", []):
            try:
                k = int(d["i"])
            except Exception:
                continue
            if 0 <= k < len(ph) and (d.get("scene") in scenelib.SCENES or any(isinstance(q, dict) and q.get("name") in compose.PROPS for q in d.get("props", []))):
                d["props"] = [q for q in d.get("props", []) if isinstance(q, dict) and q.get("name") in compose.PROPS][:3]
                d["actors"] = [a for a in d.get("actors", []) if isinstance(a, dict)][:2]
                dshot[k] = d
        if dshot:
            vd, _ = ask(VERIFY_RULES + "\n\n" + "\n".join(f"{k}: phrase: {ph[k]['text']} | meaning: {mean.get(k, {}).get('ru', '?')} | picture: {describe(d)}" for k, d in sorted(dshot.items())),
                        lambda x: isinstance(x, dict) and isinstance(x.get("checks"), list), 2000)
            no = {int(y["i"]) for y in (vd or {}).get("checks", []) if str(y.get("i", "")).isdigit() and y.get("fits") is False}
            for k in no:
                dshot.pop(k, None)
            plan["world"] = (dr or {}).get("world", "")
            for k in range(len(ph)):  # phrases the director lost keep their library pick, but go through the same checks
                if k not in dshot and pick[k]["scene"] in scenelib.SCENES:
                    dshot[k] = {"scene": pick[k]["scene"], "props": [], "actors": [], "see": "library"}
            lf = literal_fix(ph, dshot, scenelib)
            if lf:
                print("literal fixes:", lf)
            print(f"director: world = {plan['world']}; composed {len(dshot)} of {len(ph)} (rejected {sorted(no)})")
        else:
            print("director: no usable answer, library scenes only", str(dr)[:300])
    shots, none = [], []
    shown = list(used_vis)  # paintings of the last reels and of this one
    for i, p in enumerate(ph):
        sc, label = pick[i]["scene"], str(pick[i].get("label") or "")
        if i in dshot:
            d = dshot[i]
            # a filler ("Ya'ni,", "bu degani,") has no picture of its own: painted ones only confused the viewer (0052, 2026-12-26)
            if shots and (p["start"] - shots[-1]["start"] < 1.4 or
                          (art_mode() == "flux" and len(p["text"].split()) <= 2 and p["start"] - shots[-1]["start"] < 3.5)):
                shots[-1]["says"] += " " + p["text"]
                continue
            sh = {"start": 0.0 if not shots else p["start"], "says": p["text"], "label": "", "visual": ""}
            if d.get("scene") in scenelib.SCENES:
                sh["scene"] = d["scene"]
            else:
                # no big words on the screen (bashar.uz shows none): only a short label on a thing that carries writing
                for q in d.get("props", []):
                    lab = str(q.get("label") or "").strip()
                    q["label"] = lab[:10] if q.get("name") in ("calendar", "scroll", "debt") and len(lab) <= 10 else ""
                sh.update(scene="composed", setting=d.get("setting"), props=d.get("props", []), actors=d.get("actors", []),
                          text="", camera=d.get("camera") or "push", particles="")
            shots.append(sh)
            continue
        if i in pics:  # the picture of exactly these words
            if shots and p["start"] - shots[-1]["start"] < 1.4:
                shots[-1]["says"] += " " + p["text"]
                continue
            shown.append(pics[i])
            shots.append({"start": 0.0 if not shots else p["start"], "says": p["text"], "scene": sc if sc in scenelib.SCENES else "question", "label": "", "visual": pics[i]})
            continue
        hits = scenelib.by_words(p["text"])
        if hits and sc == "none" and i not in bad and mean.get(i, {}).get("sure", 0) >= 0.7:  # a literal word only when nothing else and the meaning is clear
            sc = hits[0]
        if sc == "none":
            if len(p["text"].split()) > 4 and not p["text"].strip().endswith("?"):  # short fillers may keep the previous picture
                none.append(p["text"])
            if fresh() and (not shots or p["start"] - shots[-1]["start"] >= 2.4):  # no picture of its own: show the topic of the speech
                sc = fresh()[len(shots) % len(fresh())]
            elif shots and p["start"] - shots[-1]["start"] < 4.0:  # keep the previous picture for a short filler only
                shots[-1]["says"] += " " + p["text"]
                continue
            elif theme:
                sc = theme[len(shots) % len(theme)]
            else:
                sc = "question"
        if sc == "calendar_day" and not label:
            label = p["text"].split()[0].strip(",.")
        start = 0.0 if not shots else p["start"]
        if shots and shots[-1]["scene"] == sc and shots[-1]["label"] == label and start - shots[-1]["start"] < 4.0:
            shots[-1]["says"] += " " + p["text"]
            continue
        vis = art_prompts.choose(sc, shown)
        if vis in shown and not art_off:  # every variant was already seen: another picture of the topic, else keep the previous one
            if fresh():
                sc = fresh()[0]; vis = art_prompts.choose(sc, shown)
            elif shots:
                shots[-1]["says"] += " " + p["text"]
                continue
        shown.append(vis)
        shots.append({"start": start, "says": p["text"], "scene": sc, "label": label, "visual": vis})
    if len(none) > (0.45 if theme else 0.2) * len(ph):
        flags.append(f"fallback-like: no matching scene for {len(none)} of {len(ph)} phrases: {none[:4]}")
    full = []  # long shots continue with another camera framing
    for k, s in enumerate(shots):
        end = shots[k + 1]["start"] if k + 1 < len(shots) else dur
        n = int((end - s["start"]) // 5.0)
        full.append(s)
        for j in range(1, n + 1):
            c = dict(s, start=round(s["start"] + j * (end - s["start"]) / (n + 1), 2), continues=True)
            alt = art_prompts.choose(s["scene"], shown)
            if alt in shown:
                alt = next((v for x in theme for v in art_prompts.ART.get(x, []) if v not in shown), alt)
            if not pics and alt and alt not in shown and len(set(shown) - set(used_vis)) < 20:  # a new painting, not the same frame again
                shown.append(alt); c["visual"] = alt; c["fresh"] = True
            full.append(c)
    weak = [s["says"] for s in shots if not s["visual"]]
    if len(weak) > 0.15 * len(shots) and not art_off:  # drawn scenes need no painting description
        flags.append(f"fallback-like: {len(weak)} shots have no usable painting description")
    plan["shots"] = full
    cv, _ = ask("One painting will be the COVER of this reel. Choose the ONE scene that shows the meaning of the whole speech together with its title at first glance.\n"
                f'Return ONLY JSON {{"cover": "scene"}}.{house_rules()}\n\nSCENES\n{scenelib.catalog()}\n\nTITLE: {plan["hook"]}\nWHOLE SPEECH: {speech}',
                lambda x: isinstance(x, dict) and x.get("cover") in scenelib.SCENES, 60)
    cs = (cv or {}).get("cover") or (theme[0] if theme else None)
    opts = art_prompts.ART.get(cs) or []
    plan["cover_visual"] = cover_pic or next((v for v in opts if v not in used_vis), opts[0] if opts else None)
    uses = {}  # the same scene again = another variant/seed and another framing, never the identical frame
    for s in full:
        k = uses[s["scene"]] = uses.get(s["scene"], 0) + (0 if s.get("continues") else 1)
        s["seed"] = k
    uses.pop("composed", None)  # every composed picture is a different one
    if full and not pics and uses and max(uses.values()) > max(3, 0.3 * len(full)):  # own pictures differ even within one scene
        flags.append(f"repetitive: one scene used {max(uses.values())} times in {len(full)} shots")
    if art_mode() == "flux":
        plan["rid"] = rid
        flux_prompts(plan, full, ph, mean, role, dshot, speech)
    for s in full:
        s["palette"] = plan["palette"]
    plan.update(model=", ".join(sorted(x for x in models if x)), duration=dur, quality_flags=flags)
    os.makedirs(os.path.dirname(ppath), exist_ok=True)
    json.dump(plan, open(ppath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("plan ok", len(full), "shots via", plan["model"], "flags:", flags or "none")
    for s in full:
        print(f"  {s['start']:6.2f} {s['scene']:18} {s['label']:10} | {s['says']}" + (f"\n         -> {s['visual']}" if s.get("visual") and not s.get("continues") else ""))


CAMS_NEXT = {"push": "left", "left": "pull", "pull": "right", "right": "push"}


def paint(plan, shots, rid):
    """paint every distinct visual with the open model (own process, so its memory is freed); {visual: jpg path}"""
    if os.environ.get("OPEN_ART", "1") != "1" or art_mode() == "0":  # art_on=0: the drawn vector scenes, like reel 0018
        return {}
    if art_mode() == "flux":  # FLUX paints every picture the director described
        vis = list(dict.fromkeys([s["visual"] for s in shots if s.get("visual")] + ([plan["cover_visual"]] if plan.get("cover_visual") else [])))
        import flux_art
        seed = int(hashlib.md5(rid.encode()).hexdigest()[:6], 16)
        import shutil
        items = [{"name": f"p{k:02d}", "prompt": v, "seed": seed + k} for k, v in enumerate(vis)]
        out, got = f"/tmp/art_{rid}", {}
        os.makedirs(out, exist_ok=True)
        if os.path.exists(os.path.expanduser("~/.kaggle/kaggle.json")):  # the free Kaggle GPU paints them all (no daily picture limit)
            pj = f"/tmp/flux_{rid}.json"
            json.dump([dict(it, prompt=flux_art.full(it["prompt"])) for it in items], open(pj, "w"))
            try:
                subprocess.run(["bash", "kaggle/run.sh", "flux_gpu.py", pj], cwd=ROOT, timeout=150 * 60, env=dict(os.environ, KSLUG=rid))
                for it in items:
                    f = os.path.join("/tmp/kout/out", it["name"] + ".jpg")
                    if os.path.exists(f):
                        shutil.copy(f, os.path.join(out, it["name"] + ".jpg")); got[it["name"]] = os.path.join(out, it["name"] + ".jpg")
                print(f"kaggle flux: {len(got)} of {len(items)}", flush=True)
            except Exception as e:
                print("kaggle flux failed:", str(e)[:200], flush=True)
        rest = [it for it in items if it["name"] not in got]
        if rest:  # what Kaggle did not paint: the Hugging Face painter
            got.update(flux_art.generate(rest, out))
        unchecked = []
        try:
            quiet_vis = set(plan.get("sacred_visuals") or [])
            left, unchecked = fix_art(items, got, out, True if plan.get("sacred") else quiet_vis)
            # 2026-12-11: the free web painters used for repainting are dead (404/503), so thrown-away pictures stayed empty and
            # the reel stopped at 15 of 18. One more Kaggle round paints them again (things only, new seeds) and checks them.
            if left and os.path.exists(os.path.expanduser("~/.kaggle/kaggle.json")):
                again = [dict(it, prompt=_things_only(it["prompt"]), seed=it["seed"] + 5003) for it in items if it["name"] in left]
                pj = f"/tmp/flux_{rid}_b.json"
                json.dump([dict(it, prompt=flux_art.full(it["prompt"])) for it in again], open(pj, "w"))
                shutil.rmtree("/tmp/kout", ignore_errors=True)
                subprocess.run(["bash", "kaggle/run.sh", "flux_gpu.py", pj], cwd=ROOT, timeout=60 * 60, env=dict(os.environ, KSLUG=rid + "b"))
                ok2 = 0
                for it in again:
                    f2 = os.path.join("/tmp/kout/out", it["name"] + ".jpg")
                    v = _check(f2, True) if os.path.exists(f2) else None
                    if v is not None and v.get("ok", False):
                        dst = os.path.join(out, it["name"] + ".jpg"); shutil.copy(f2, dst); got[it["name"]] = dst; ok2 += 1
                    elif v is not None:
                        print(f"art check {it['name']} kaggle again: {v.get('problem')}", flush=True)
                print(f"kaggle repaint: {ok2} of {len(again)}", flush=True)
        except Exception as e:
            print("art check failed:", str(e)[:200], flush=True)
            unchecked = unchecked or [it["name"] for it in items if it["name"] in got]
        if unchecked:  # owner 2026-12-09: no picture goes out unseen by the checker
            plan.setdefault("quality_flags", []).append(f"fallback-like: art not checked: {len(unchecked)} of {len(items)} pictures (vision models busy)")
            json.dump(plan, open(paths(f"src_{rid}.mp4")[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        art = {v: got[f"p{k:02d}"] for k, v in enumerate(vis) if f"p{k:02d}" in got}
        heads = [s for s in shots if not s.get("continues")]
        bare = [s for s in heads if not s.get("visual") or s["visual"] not in art]
        if heads and len(bare) > 0.15 * len(heads):  # shots without a painting fall back to flat icons: stop the reel
            plan.setdefault("quality_flags", []).append(f"fallback-like: {len(bare)} of {len(heads)} shots have no painting")
            json.dump(plan, open(paths(f"src_{rid}.mp4")[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if len(art) < 0.9 * len(vis):  # a half-painted reel is never published
            plan.setdefault("quality_flags", []).append(f"fallback-like: only {len(art)} of {len(vis)} pictures painted")
            json.dump(plan, open(paths(f"src_{rid}.mp4")[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("painted", len(art), "of", len(vis))
        return art
    vis = list(dict.fromkeys([s["visual"] for s in shots if s.get("visual")] + ([plan["cover_visual"]] if plan.get("cover_visual") else [])))
    if not vis:
        return {}
    import art_prompts
    out, pj = f"/tmp/art_{rid}", f"/tmp/art_{rid}.json"
    seed = int(hashlib.md5((rid + str(plan.get("planned_at"))).encode()).hexdigest()[:6], 16)
    json.dump([{"name": f"p{k:02d}", "prompt": v, "motion": motion_of(v) if settings().get("video_on") != "0" else "", "palette": plan.get("palette"), "style": art_style(), "seed": seed + k, "alts": [a for a in art_prompts.objects(art_prompts.scene_of(v), vis) if a not in vis]} for k, v in enumerate(vis)], open(pj, "w"))
    try:  # free the local planner model's memory first
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(
            {"model": os.environ.get("LOCAL_MODEL", "gemma3:4b"), "keep_alive": 0}).encode(), headers={"Content-Type": "application/json"}), timeout=30).read()
    except Exception:
        pass
    gpu = False
    if os.path.exists(os.path.expanduser("~/.kaggle/kaggle.json")):  # free Kaggle GPU: full SDXL, 30 steps; the CPU path stays as the fallback
        try:
            subprocess.run(["bash", "kaggle/run.sh", "art_gpu.py", pj, "tools/open_art.py", "tools/art_prompts.py"], cwd=ROOT, timeout=165 * 60)
            src = "/tmp/kout/out" if os.path.isdir("/tmp/kout/out") else "/tmp/kout"
            os.makedirs(out, exist_ok=True)
            for f in os.listdir(src):
                if f.endswith((".jpg", ".json", ".mp4")):  # .mp4 = the moving clips made on the GPU
                    import shutil
                    shutil.copy(os.path.join(src, f), os.path.join(out, f))
            got = sum(os.path.exists(f"{out}/p{k:02d}.jpg") for k in range(len(vis)))
            gpu = got >= 0.85 * len(vis)
            print(f"gpu paintings: {got} of {len(vis)}", flush=True)
        except Exception as e:
            print("gpu painting failed:", str(e)[:200])
    if not gpu:
        try:
            subprocess.run([sys.executable, os.path.join(ROOT, "tools/open_art.py"), pj, out], check=True, timeout=120 * 60)
        except Exception as e:
            print("painting failed:", str(e)[:200])
    art = {v: f"{out}/p{k:02d}.jpg" for k, v in enumerate(vis) if os.path.exists(f"{out}/p{k:02d}.jpg")}
    if len(art) < 0.85 * len(vis):  # mixed styles look broken: say so, QA will stop the reel
        plan.setdefault("quality_flags", []).append(f"fallback-like: only {len(art)} of {len(vis)} pictures painted")
        json.dump(plan, open(paths(f"src_{rid}.mp4")[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        sc = json.load(open(f"{out}/_clip.json"))
        plan["clip"] = {"min": min(sc.values()), "mean": round(sum(sc.values()) / len(sc), 3), "n": len(sc)}
        json.dump(plan, open(paths(f"src_{rid}.mp4")[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    except Exception as e:
        print("no clip scores:", e)
    print("painted", len(art), "of", len(vis), plan.get("clip"))
    return art


ART_MOVES = [("push", (1.02, 1.16), (.5, .5)), ("left", (1.12, 1.14), (.5, .48)), ("pull", (1.18, 1.03), (.5, .5)), ("up", (1.1, 1.16), (.5, .5)),
             ("right", (1.12, 1.14), (.5, .48)), ("push", (1.06, 1.22), (.5, .42))]
ART_AIR = {"night": ["dust", 26], "rain": ["rain", 45], "winter": ["snow", 45], "spring": ["petals", 18], "rose": ["leaves", 8], "golden": ["dust", 26], "mint": ["leaves", 8], "desert": ["dust", 34]}


def art_shot(jpg, name, i, s):
    """one painting as a full-frame 2.5D shot: camera move + drifting air particles"""
    import cv2
    import numpy as np
    from scenes import SW, SH
    im = cv2.imread(jpg)
    k = max(SW / im.shape[1], SH / im.shape[0])
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4)
    y, x = (im.shape[0] - SH) // 2, (im.shape[1] - SW) // 2
    im = im[y:y + SH, x:x + SW]
    im = np.clip(cv2.addWeighted(im, 1.12, cv2.GaussianBlur(im, (0, 0), 2.2), -0.12, 0), 0, 255).astype(np.uint8)  # watercolor: only a light sharpen
    os.makedirs("l25", exist_ok=True)
    png = f"l25/{name}_art.png"
    cv2.imwrite(png, im)
    mv, zoom, focus = ART_MOVES[(i + (3 if s.get("continues") else 0)) % len(ART_MOVES)]
    if s.get("continues") and not s.get("fresh"):  # second half of a long phrase: a closer view of the same painting
        zoom, focus = (1.38, 1.5), (.5, .45)
    kind, n = ART_AIR.get(s.get("palette"), ["dust", 24])
    n = min(n, 10)  # owner 2026-12-09: a calm paper page, only a few drifting specks
    return {"start": float(s["start"]), "move": mv, "layers": [{"png": png, "depth": 1.0, "paint": True}],
            "screen_particles": [] if str(settings().get("paper", "0")) != "1" else [[kind, n, [0, 100, 1080, 1500]]],  # owner 2026-12-26: nothing on the white
            "cam": {"zoom": list(zoom), "focus": list(focus)}}


def settings():
    try:
        return json.load(open(os.path.join(ROOT, "data/state.json"), encoding="utf-8")).get("settings") or {}
    except Exception:
        return {}


def art_style():
    try:
        return json.load(open(os.path.join(ROOT, "data/state.json"), encoding="utf-8")).get("art_style") or "watercolor"
    except Exception:
        return "uzbek"


def brand_covers(plan, rid, video_only, shots, dur):
    """two covers in our style for the profile grid: white and dark green; the publisher picks the one the grid pattern needs.
    The scene is a frame of the reel itself (its subtitle band removed), graded to our palette."""
    import cv2, numpy as np
    from PIL import Image, ImageDraw, ImageFont
    cand = [s for s in shots if float(s["start"]) > 3 and s.get("scene") not in ("question", None)] or shots
    hw = [w.strip(".,!?").lower() for w in plan["hook"].split()][:3]  # the scene shown while the title line is spoken fits the cover best
    said = [s for s in cand if all(w in s.get("says", "").lower() for w in hw)]
    pick = said[0] if said else (cand[len(cand) // 3] if cand else None)
    t = float(pick["start"]) + 0.8 if pick else dur / 2
    cap = cv2.VideoCapture(video_only); cap.set(cv2.CAP_PROP_POS_MSEC, min(t, dur - 1.5) * 1000)
    ok, fr = cap.read()
    if not ok:
        return
    m = np.zeros(fr.shape[:2], np.uint8); m[1400:1610, 100:980] = 255
    fr = cv2.inpaint(fr, m, 9, cv2.INPAINT_TELEA)
    sys.path.insert(0, os.path.join(ROOT, "studio"))
    import animate
    animate.SET["brand"] = "1"
    fr = animate.brand_grade(fr)
    pic = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).crop((0, 180, 1080, 1180)).resize((900, 833))
    I = "/usr/share/fonts/opentype/inter/Inter-"
    words = plan["hook"].split()
    key = max(range(len(words)), key=lambda i: len(words[i].strip(".,!?—")))
    for name, bg, ink, acc, soft in (("w", (255, 255, 255), (11, 46, 34), (18, 163, 111), (230, 240, 235)),
                                     ("g", (11, 46, 34), (255, 255, 255), (60, 203, 143), (40, 75, 62))):
        im = Image.new("RGB", (1080, 1920), bg); d = ImageDraw.Draw(im)
        logo = Image.open(os.path.join(ROOT, "studio/assets/logo.png")).convert("RGBA").resize((64, 64))
        mk = Image.new("L", (64, 64), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, 63, 63], radius=16, fill=255)
        im.paste(logo, (90, 120), mk)
        d.text((172, 152), "eslarma", font=ImageFont.truetype(I + "Bold.otf", 30), fill=acc, anchor="lm")
        d.line([(320, 152), (990, 152)], fill=soft, width=2)
        size = 96
        while True:
            fl, fb = ImageFont.truetype(I + "Light.otf", size), ImageFont.truetype(I + "Bold.otf", size)
            lines, cur, wsum = [], [], 0
            for i, w in enumerate(words):
                fw = (fb if i == key else fl).getlength(w + " ")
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
                f = fb if i == key else fl
                d.text((x, y), words[i], font=f, fill=acc if i == key else ink)
                x += f.getlength(words[i] + " ")
            y += int(size * 1.1)
        mk = Image.new("L", pic.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, pic.width - 1, pic.height - 1], radius=44, fill=255)
        im.paste(pic, (90, 1920 - 200 - pic.height), mk)
        d.text((540, 1810), "Abdulloh domla", font=ImageFont.truetype(I + "SemiBold.otf", 32), fill=soft if name == "g" else (120, 140, 130), anchor="mm")
        im.save(os.path.join(ROOT, "out", f"cover_{rid}_{name}.jpg"), quality=92)
    print("brand covers ok")


def make_cover(plan, jpg, rid):
    """1080x1920 cover: the first painting, darkened, with the title inside the 3:4 part that the profile grid shows"""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont
    im = Image.open(jpg).convert("RGB")
    k = max(1080 / im.width, 1920 / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - 1080) // 2, (im.height - 1920) // 2
    im = ImageEnhance.Color(im.crop((x, y, x + 1080, y + 1920))).enhance(1.1)
    sh = Image.new("L", (1, 1920))
    for j in range(1920):
        sh.putpixel((0, j), int(60 + 165 * max(0, min(1, (j - 760) / 620)) - 120 * max(0, (j - 1560) / 360)))
    im = Image.composite(Image.new("RGB", im.size, (10, 26, 20)), im, sh.resize(im.size))
    d = ImageDraw.Draw(im)
    words, size = plan["hook"].split(), 124
    while True:
        f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", size)
        lines, cur = [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if not cur or f.getlength(t) <= 900:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if (len(lines) <= 4 and max(f.getlength(l) for l in lines) <= 920) or size <= 60:
            break
        size -= 6
    lh = int(size * 1.16)
    y0 = 1500 - lh * len(lines)
    d.rounded_rectangle([80, y0 - 56, 220, y0 - 44], radius=6, fill=(226, 184, 79))
    for j, l in enumerate(lines):
        d.text((80, y0 + j * lh), l, font=f, fill=(255, 250, 238))
    d.text((80, 1530), "@eslarma.uz", font=ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-SemiBold.otf", 44), fill=(246, 228, 180))
    im.save(os.path.join(ROOT, "out", f"cover_{rid}.jpg"), quality=92)


LIVE = (("stream", "water flows and sparkles"), ("water", "water moves and glitters"), ("tree", "leaves sway in the wind"), ("orchard", "branches sway, petals fall"),
        ("lantern", "the flame flickers"), ("lamp", "the flame flickers"), ("bird", "birds move and flap"), ("field", "grass waves in the wind"),
        ("walking", "the man walks forward step by step"), ("rain", "rain falls"), ("snow", "snow falls"), ("car", "the car drives forward"),
        ("sheep", "the sheep graze and move"), ("horse", "the horse moves its head and tail"), ("sand", "sand runs down"), ("crowd", "people walk"),
        ("street", "people walk"), ("raised arms", "the man slowly raises his arms"), ("sky", "clouds drift"), ("teapot", "steam rises from the tea"),
        ("plov", "steam rises from the food"), ("candle", "the flame flickers"), ("sea", "waves roll"), ("coins", "coins glitter"), ("rose", "petals tremble"))


def motion_of(v):
    """what moves in the painting: the GPU makes a real clip from this"""
    acts = [a for k, a in LIVE if k in v][:3] or ["light changes gently, dust floats in the air"]
    return f"{art_style()} animation, {v}, {', '.join(acts)}, clouds drift slowly, no people, smooth slow camera push in"


def add_video(built, shots, art, rid):
    """every painting becomes a moving clip; what is not animated keeps the still painting with a moving camera"""
    items, where = [], []
    for i, (b, s) in enumerate(zip(built, shots)):
        jpg = art.get(s.get("visual"))
        if not jpg:
            continue
        acts = [a for k, a in LIVE if k in s["visual"]][:3] or ["light changes gently, dust floats in the air"]
        items.append({"jpg": jpg, "mp4": f"/tmp/art_{rid}/v{i:02d}.mp4", "seconds": float(b["end"]) - float(b["start"]) + 0.6,
                      "prompt": f"{art_style()} animation, {s['visual']}, {', '.join(acts)}, clouds drift slowly, no people, smooth slow camera push in"})
        where.append(i)
    if not items or os.environ.get("OPEN_VIDEO", "1") != "1" or settings().get("video_on") == "0":
        return
    for it in items:  # clips already made on the Kaggle GPU next to the painting: fit them to the phrase length
        clip = os.path.join(os.path.dirname(it["jpg"]), "v_" + os.path.basename(it["jpg"])[:-4] + ".mp4")
        if os.path.exists(clip) and os.path.getsize(clip) > 5000:
            sl = max(1.0, min(1.6, it["seconds"] / 4.0))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-vf", f"setpts={sl:.3f}*PTS,tpad=stop_mode=clone:stop_duration=6,fps=24",
                            "-t", f"{it['seconds']:.2f}", "-an", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", it["mp4"]])
    rest = [it for it in items if not (os.path.exists(it["mp4"]) and os.path.getsize(it["mp4"]) > 5000)]
    print(f"gpu clips: {len(items) - len(rest)} of {len(items)}", flush=True)
    pj = f"/tmp/art_{rid}_v.json"
    json.dump(rest, open(pj, "w"))
    try:
        if rest:
            subprocess.run([sys.executable, os.path.join(ROOT, "tools/open_video.py"), pj, str(55 * 60)], timeout=80 * 60, check=True)
    except Exception as e:
        print("animation failed:", str(e)[:200])
    for it, i in zip(items, where):
        if os.path.exists(it["mp4"]) and os.path.getsize(it["mp4"]) > 5000:
            built[i]["video"] = it["mp4"]


def cmd_render(src, video):
    os.chdir(os.path.join(ROOT, "studio"))  # layer PNGs are written relative to studio/
    import compose
    from plan_util import build_words2
    rid, tpath, ppath = paths(src)
    plan = json.load(open(ppath))
    dur = float(plan["duration"])
    shots = sorted([s for s in plan["shots"] if 0 <= float(s.get("start", 0)) < dur - 0.6], key=lambda s: float(s["start"]))
    if not shots or float(shots[0]["start"]) > 0.05:
        shots.insert(0, dict(shots[0] if shots else {"setting": "outdoor_day"}, start=0.0))
    clean = []
    for s in shots:  # drop shots shorter than 0.8 s
        if clean and float(s["start"]) - float(clean[-1]["start"]) < 0.8:
            continue
        clean.append(s)
    import scenelib
    art = paint(plan, clean, rid)
    built = []
    for i, s in enumerate(clean):
        if art.get(s.get("visual")):
            d = art_shot(art[s["visual"]], f"a{rid}_{i}", i, s)
        elif s.get("scene") in scenelib.SCENES:
            d = scenelib.build(s["scene"], f"a{rid}_{i}", int(s.get("seed", 1 + i % 5)), s.get("label", ""))
            d["start"] = float(s["start"])
            if s.get("continues"):
                d["move"] = CAMS_NEXT.get(d["move"], "pull"); d["cam"] = {"zoom": [1.22, 1.32], "focus": [0.5, 0.5]}
            elif int(s.get("seed", 1)) % 2 == 0 and "cam" not in d:
                d["cam"] = {"zoom": [1.18, 1.3], "focus": [0.5, 0.52]}  # second use of a scene = medium shot
        else:
            d = compose.build_shot(s, f"a{rid}_{i}")
        built.append(d)
    for i, b in enumerate(built):
        b["end"] = built[i + 1]["start"] if i + 1 < len(built) else dur
    add_video(built, clean, art, rid)
    first = art.get(plan.get("cover_visual")) or next((art[s["visual"]] for s in clean if art.get(s.get("visual"))), None)
    if first:
        try:
            make_cover(plan, first, rid)
        except Exception as e:
            print("cover failed:", str(e)[:200])
    fixed = {int(k): v for k, v in plan.get("subtitles", {}).items() if str(v).strip()}
    for i, seg in enumerate(json.load(open(tpath))["segments"]):
        fixed.setdefault(i, seg["text"].strip())  # fall back to raw whisper text
    out = os.path.join(ROOT, "out", f"eslarma_{rid}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    st = settings()
    rplan = {"settings": st, "duration": dur, "scenes": built, "words": build_words2(tpath, fixed), "keywords": [],
             "hook": "" if st.get("title_on") == "0" else plan.get("hook", ""), "cta": "", "handle": "",
             "source": video, "video_only": f"/tmp/v_only{rid}.mp4", "output": out}
    rp = os.path.join(ROOT, "studio", f"plan_auto_{rid}.json")
    json.dump(rplan, open(rp, "w"), ensure_ascii=False, indent=1)
    subprocess.run([sys.executable, "animate.py", rp], cwd=os.path.join(ROOT, "studio"), check=True)
    print("render ok", out)
    if st.get("brand") == "1":
        try:
            brand_covers(plan, rid, rplan["video_only"], clean, dur)
        except Exception as e:
            print("brand covers failed:", str(e)[:200])


def _md5_audio(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-map", "0:a", "-c", "copy", "-f", "data", "-"], capture_output=True)
    return hashlib.md5(r.stdout).hexdigest()


def learn_load():
    """what the program learned from its own reels: data/learn.json
    pairs: meaning -> scene that did / did not fit; gaps: meanings that had no picture; rules: its own lessons; reels: reviewed ids"""
    try:
        return json.load(open(os.path.join(ROOT, "data/learn.json"), encoding="utf-8"))
    except Exception:
        return {"pairs": [], "gaps": {}, "rules": [], "reels": []}


def learn_save(L):
    L["pairs"] = L.get("pairs", [])[-400:]
    json.dump(L, open(os.path.join(ROOT, "data/learn.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def learned_text():
    """examples and rules from past reels for the scene picker: it gets better reel after reel"""
    L = learn_load()
    good, bad, seen = [], [], set()
    for x in reversed(L.get("pairs", [])):
        k = (x.get("ru"), x.get("scene"))
        if k in seen or not x.get("ru"):
            continue
        seen.add(k)
        (good if x.get("ok") else bad).append(f'- "{x["ru"]}" -> {x["scene"]}')
    t = ""
    if L.get("rules"):
        t += "\n\nYOUR OWN LESSONS FROM PAST REELS (follow them):\n" + "\n".join("- " + r for r in L["rules"][:12])
    if good:
        t += "\n\nMEANING -> SCENE THAT FITTED BEFORE:\n" + "\n".join(good[:25])
    if bad:
        t += "\n\nMEANING -> SCENE THAT DID NOT FIT (never repeat):\n" + "\n".join(bad[:20])
    return t


def cmd_learn(src):
    """self-review after a reel: every 4 reels the program reads its mistakes and writes itself new rules; the owner gets a short report"""
    rid = paths(src)[0]
    L = learn_load()
    if rid in L.get("reels", []):
        return
    L.setdefault("reels", []).append(rid)
    L["reels"] = L["reels"][-60:]
    learn_save(L)
    if len(L["reels"]) % 4:
        return
    qa_notes = []
    for r in L["reels"][-4:]:
        try:
            q = json.load(open(os.path.join(ROOT, "data/qa", f"{r}.json"), encoding="utf-8"))
            qa_notes += [f"{r}: {v['name']}: {v['note'][:160]}" for v in q.get("items", {}).values() if not v.get("ok")]
        except Exception:
            pass
    bad = [f'"{x["ru"]}" -> {x["scene"]}' for x in L.get("pairs", [])[-150:] if not x.get("ok")]
    gaps = sorted(L.get("gaps", {}).items(), key=lambda kv: -kv[1])[:15]
    r, _ = ask("You make Uzbek Islamic reels from a library of drawn scenes chosen by the MEANING of each phrase. Review your recent mistakes "
               "and write yourself better rules for choosing scenes (max 10 short concrete rules in English, keep the good old ones), "
               "and a short report for the owner in RUSSIAN (3-5 lines, simple words): what you learned and which ideas have no picture yet.\n"
               'Return ONLY JSON {"rules": ["..."], "report_ru": "..."}.\n\n'
               f"OLD RULES: {json.dumps(L.get('rules', []), ensure_ascii=False)}\n\nPICTURES THAT DID NOT FIT THE MEANING:\n" + "\n".join(bad[-40:]) +
               "\n\nMEANINGS WITH NO FITTING PICTURE (count):\n" + "\n".join(f"{k} ({v})" for k, v in gaps) +
               "\n\nQUALITY CHECK PROBLEMS:\n" + "\n".join(qa_notes[-20:]),
               lambda x: isinstance(x, dict) and isinstance(x.get("rules"), list) and str(x.get("report_ru") or "").strip(), 1500)
    if not r:
        return
    L["rules"] = [str(x)[:220] for x in r["rules"] if str(x).strip()][:10]
    learn_save(L)
    try:
        import tg
        tg.text("📈 Программа проверила себя (последние 4 ролика):\n" + str(r["report_ru"])[:1500] +
                ("\n\nНет картинок для: " + ", ".join(k for k, _ in gaps[:6]) if gaps else ""))
    except Exception as e:
        print("report failed:", str(e)[:200])
    print("learned rules:", L["rules"])


def cmd_check(src, video):
    rid, _, ppath = paths(src)
    out = os.path.join(ROOT, "out", f"eslarma_{rid}.mp4")
    probs = []
    if _md5_audio(out) != _md5_audio(video):
        probs.append("audio differs from original")
    plan = json.load(open(ppath))
    if len(plan.get("shots", [])) < 6:
        probs.append("too few shots")
    if not plan.get("caption") or "#eslarma" not in plan["caption"]:
        probs.append("caption missing hashtags")
    if len(plan.get("comment", "")) > 290:
        plan["comment"] = plan["comment"][:280]
        json.dump(plan, open(ppath, "w"), ensure_ascii=False, indent=1)
    # blank-frame check: sample frames, fail if any is nearly uniform
    import numpy as np
    for t in (1.0, float(plan["duration"]) / 2, float(plan["duration"]) - 1.5):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", out, "-frames:v", "1", "-vf", "scale=108:192",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
        a = np.frombuffer(r.stdout, dtype=np.uint8)
        if a.size and a.std() < 6:
            probs.append(f"blank frame at {t:.1f}s")
    if not probs and os.environ.get("QA_SEPARATE") != "1":
        # the 9-point checklist gate also runs here, so even the old workflow never publishes an unchecked reel
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import qa
        qa.main(src, video)
        rep = json.load(open(os.path.join(ROOT, "data/qa", f"{rid}.json"), encoding="utf-8"))
        if not rep.get("pass"):
            probs.append("9-point QA failed: " + ", ".join(v["name"] for v in rep["items"].values() if not v["ok"]))
        mode = json.load(open(os.path.join(ROOT, "data/state.json"), encoding="utf-8")).get("mode", "auto")
        if mode == "approve" and not probs:
            probs.append("approve mode: needs the new auto.yml to send the reel to the owner")
        if probs and os.environ.get("GITHUB_EVENT_NAME") == "schedule":
            import tg
            sheet = os.path.join(ROOT, "out", f"qa_{rid}.jpg")
            if os.path.exists(sheet):
                tg.photo(sheet, f"Ролик {rid} не прошёл проверку — НЕ опубликован.")
            tg.text(f"⚠️ Ролик {rid} «{plan.get('hook', '')}» не опубликован, вернул в очередь.\nПричина: {'; '.join(probs)[:800]}")
    print("CHECK", "OK" if not probs else probs)
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    c, src = sys.argv[1], sys.argv[2]
    video = sys.argv[3] if len(sys.argv) > 3 else os.path.join("/tmp", src)
    {"plan": lambda: cmd_plan(src), "render": lambda: cmd_render(src, video), "check": lambda: cmd_check(src, video), "learn": lambda: cmd_learn(src)}[c]()
