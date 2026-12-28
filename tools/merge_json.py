"""Git merge driver for the data/*.json files of the private repository.

Several jobs (beat every 10 minutes, produce, zikr, doctor) change data/queue.json and other JSON files at
the same time. A plain text merge then stops with a conflict and the finished work of a job was lost.
This driver merges by meaning: reels are matched by "video_asset", and a field takes the side that changed it.

usage (set by run.sh setup): python3 merge_json.py %O %A %B   -> writes the result into %A, exit 0 = merged
"""
import json, sys

MISSING = object()


def key(item):  # 2026-12-28: new sources have no video_asset yet -> match them by their link, never fall back to "last job wins"
    if not isinstance(item, dict):
        return None
    return item.get("video_asset") or item.get("source_key") or item.get("url") or item.get("file_id")


def merge(o, a, b):
    """o = common base, a = current (already on the server), b = the change being applied"""
    if a == b: return a
    if b == o: return a
    if a == o: return b
    if isinstance(a, dict) and isinstance(b, dict):
        o = o if isinstance(o, dict) else {}
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            r = merge(o.get(k, MISSING), a.get(k, MISSING), b.get(k, MISSING))
            if r is not MISSING: out[k] = r
        return out
    if isinstance(a, list) and isinstance(b, list) and all(key(x) for x in a + b):
        o = o if isinstance(o, list) else []
        O = {key(x): x for x in o}; A = {key(x): x for x in a}; B = {key(x): x for x in b}
        out = []
        for x in a:
            k = key(x)
            if k not in B:  # removed on our side? keep it unless it was unchanged on the server
                if k in O and O[k] == x: continue
                out.append(x); continue
            out.append(merge(O.get(k, MISSING), x, B[k]))
        out += [x for x in b if key(x) not in A and key(x) not in O]
        return out
    return b  # both changed the same plain value: the job that applies its change last wins


def main(po, pa, pb):
    try:
        o = json.load(open(po, encoding="utf-8"))
    except Exception:
        o = MISSING
    a, b = json.load(open(pa, encoding="utf-8")), json.load(open(pb, encoding="utf-8"))
    r = merge(o, a, b)
    with open(pa, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
        f.write("\n")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:4])
    except Exception as e:  # not JSON or broken: leave the normal conflict
        print("merge_json:", e, file=sys.stderr); sys.exit(1)
