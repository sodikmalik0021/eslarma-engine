"""Gemini access for the engine. The engine repo has no Gemini key, so inside GitHub Actions the calls go through the
Supabase relay eslarma-brain (owner's key stays in the Supabase vault; GitHub's signed OIDC token is the pass)."""
import json, os, time, urllib.request

RELAY = "https://akwwwlifaohkrtdnrekc.supabase.co/functions/v1/eslarma-brain/native/"
_tok = {"v": None, "at": 0}


def key():
    """truthy when Gemini can be reached (own key, or the relay inside Actions)"""
    return os.environ.get("GEMINI_API_KEY") or ("relay" if os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL") else None)


def _oidc():
    if not _tok["v"] or time.time() - _tok["at"] > 240:  # GitHub tokens live ~5 min
        u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=eslarma-brain"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        with urllib.request.urlopen(r, timeout=30) as f:
            _tok.update(v=json.loads(f.read())["value"], at=time.time())
    return _tok["v"]


def req(model, body):
    """urllib Request for models/<model>:generateContent (same request/response as Google's own API)"""
    if os.environ.get("GEMINI_API_KEY"):
        return urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", data=body,
                                      headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    return urllib.request.Request(RELAY + model, data=body, headers={"Content-Type": "application/json", "Authorization": "Bearer " + _oidc()})
