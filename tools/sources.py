"""New lessons without the owner (owner 2026-12-28: "программа зависит от ссылок, которые я отправляю вручную").

Instagram's API does not give our account other people's videos (checked 2026-12-28: business_discovery is not available
with Instagram Login). So the program watches PUBLIC sources it can read for free:
  - public Telegram channels with Abdulloh domla's short videos (t.me/s/<channel> preview pages, no login)
  - optional: Instagram @abdulloh.domla through the paid GetAnyAPI tool on Composio (state.settings.ig_discovery = "1")
Every found video is added ONCE to data/queue.json as status "new" (download.py takes the video from the post), and remembered in
data/sources_seen.json, so nothing is processed twice. Run from doctor.py every hour.
"""
import json, os, re, urllib.request
from datetime import datetime, timezone

NOW = datetime.now(timezone.utc).isoformat(timespec="seconds")
DEFAULT_TG = ["abdulloh_domla"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}


def j(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "ignore")


def secs(t):
    p = [int(x) for x in t.split(":")]
    return sum(v * 60 ** k for k, v in enumerate(reversed(p)))


def telegram(ch, pages=3):
    """short videos from a public channel: [(key, post_url, mp4_url, seconds, text)]"""
    out, before = [], ""
    for _ in range(pages):
        h = get(f"https://t.me/s/{ch}{before}")
        posts = re.split(r'data-post="', h)[1:]
        if not posts:
            break
        for p in posts:
            pid = p.split('"')[0]
            v = re.search(r'<video[^>]+src="([^"]+)"', p)
            d = re.search(r'message_video_duration[^>]*>([^<]+)<', p)
            if not d:  # not a video post
                continue
            txt = re.sub(r"<[^>]+>", " ", (re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', p, re.S) or [None, ""])[1])
            out.append((f"tg:{pid}", f"https://t.me/{pid}", v.group(1).replace("&amp;", "&") if v else None, secs(d.group(1)), " ".join(txt.split())[:200]))
        first = re.search(r'data-post="[^/]+/(\d+)"', h)
        if not first or int(first.group(1)) <= 1:
            break
        before = f"?before={first.group(1)}"
    return out


def instagram():
    """paid (fractions of a cent per call): only when the owner switched it on"""
    try:
        import sys
        sys.path.insert(0, "tools")
        import composio_publish as cp
        d = cp.tool("GETANYAPI_INSTAGRAM_USER_POSTS", {"handle": "abdulloh.domla", "max_cost_usd": 0.05}, cp.account())
        items = json.dumps(d)
        codes = set(re.findall(r'instagram\.com/(?:reel|p)/([A-Za-z0-9_-]{6,})', items)) | set(re.findall(r'"(?:shortcode|code)":\s*"([A-Za-z0-9_-]{6,})"', items))
        return [(f"ig:{c}", f"https://www.instagram.com/reel/{c}/", None, 60, "") for c in codes]
    except Exception as e:
        print("instagram discovery failed:", e)
        return None


def main():
    st, q = j("data/state.json", {}), j("data/queue.json", [])
    if (st.get("settings") or {}).get("sources_on") != "1":  # owner 2026-12-28: links come only from him via the Telegram bot
        print("sources: off (owner sends links himself)"); return {}
    seen = j("data/sources_seen.json", {})
    s = st.get("settings") or {}
    known = {str(i.get("url", "")).rstrip("/") for i in q} | {str(i.get("source_key", "")) for i in q}
    found, errors, checked = [], [], []
    for ch in st.get("sources_telegram") or DEFAULT_TG:
        try:
            found += telegram(ch); checked.append(f"Telegram @{ch}")
        except Exception as e:
            errors.append(f"Telegram @{ch}: {e}")
    if s.get("ig_discovery") == "1":
        r = instagram()
        if r is None:
            errors.append("Instagram @abdulloh.domla: поиск не сработал")
        else:
            found += r; checked.append("Instagram @abdulloh.domla")
    added = 0
    for key, url, mp4, sec, text in found:
        if key in seen or url.rstrip("/") in known or key in known:
            continue
        seen[key] = NOW
        if sec < 20 or sec > 180:  # a lesson reel is 20 s - 3 min; long talks would be held anyway
            continue
        item = {"type": "link", "url": url, "status": "new", "received_at": NOW, "attempts": 0, "source_key": key, "found_by": "sources.py"}
        if text:
            item["source_text"] = text
        q.append(item); added += 1
    json.dump(q, open("data/queue.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(seen, open("data/sources_seen.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rep = {"at": NOW, "checked": checked, "found": len(found), "added": added, "errors": errors}
    json.dump(rep, open("data/sources_last.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("sources:", rep)
    return rep


if __name__ == "__main__":
    main()
