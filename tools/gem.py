"""Gemini access for the engine. The engine repo has no Gemini key, so inside GitHub Actions the calls go through the
Supabase relay eslarma-brain (owner's key stays in the Supabase vault; GitHub's signed OIDC token is the pass)."""
import json, os, time, urllib.request

RELAY = "https://akwwwlifaohkrtdnrekc.supabase.co/functions/v1/eslarma-brain/native/"
_tok = {"v": None, "at": 0}


BUSY = "/tmp/gemini_busy.json"  # shared by all steps of one job (plan, render, qa run as separate processes)


def _busy():
    try:
        return json.load(open(BUSY))
    except Exception:
        return {"n": 0, "until": 0}


def _save(b):
    with open(BUSY, "w") as f:
        json.dump(b, f)


def resting():
    """2026-12-17: Gemini answered 429 (daily limit) for hours, every step still waited ~35 min on it, the plan hit its
    time limit and no lecture came out since 09.12. After 4 refusals in a row Gemini rests 45 min and the GitHub models work."""
    return _busy().get("until", 0) > time.time()


def key():
    """truthy when Gemini can be reached (own key, or the relay inside Actions) and is not resting after its limit"""
    if resting():
        return None
    return os.environ.get("GEMINI_API_KEY") or ("relay" if os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL") else None)


class _Count(urllib.request.BaseHandler):
    """sees every answer of Gemini (own key or relay): counts 429 refusals in a row, a good answer resets the count"""
    handler_order = 900

    def http_response(self, rq, resp):
        u = rq.full_url
        if "generativelanguage.googleapis.com" in u or u.startswith(RELAY):
            b = _busy()
            if resp.status == 429:
                b["n"] = b.get("n", 0) + 1
                if b["n"] >= 4:
                    b.update(n=0, until=time.time() + 45 * 60)
                    print("gemini: limit reached, resting 45 min, GitHub models take over", flush=True)
                _save(b)
            elif resp.status < 400 and b.get("n"):
                _save({"n": 0, "until": 0})
        return resp

    https_response = http_response


urllib.request.install_opener(urllib.request.build_opener(_Count()))


def _oidc():
    if not _tok["v"] or time.time() - _tok["at"] > 240:  # GitHub tokens live ~5 min
        u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=eslarma-brain"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        with urllib.request.urlopen(r, timeout=30) as f:
            _tok.update(v=json.loads(f.read())["value"], at=time.time())
    return _tok["v"]


def req(model, body):
    """urllib Request for models/<model>:generateContent (same request/response as Google's own API)"""
    if resting():  # callers catch this like any failed call and go on to the GitHub models at once
        raise RuntimeError("gemini resting after its limit (429)")
    if os.environ.get("GEMINI_API_KEY"):
        return urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                      headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    return urllib.request.Request(RELAY + model, data=body, headers={"Content-Type": "application/json", "Authorization": "Bearer " + _oidc()})
