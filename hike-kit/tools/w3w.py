#!/usr/bin/env python3
"""Fill in each checkpoint's what3words address in hike.yaml, from its lat/lon.

Usage (in the workspace):
  w3w.py HIKE_DIR [--refresh]

Calls the what3words convert-to-3wa API once per distinct place that has no `w3w` yet
(--refresh redoes them all) and writes `w3w: "///word.word.word"` into the checkpoint's block
in hike.yaml, keeping the rest of the file as it is. The address is stored, so building the
documents never calls the API. Each answer is checked: the checkpoint's lat/lon must lie
inside the 3 m square what3words returns.

The key is W3W_API_KEY in <workspace>/.env (the hike folder's parent); it's sent in a header,
never in the URL, and never printed. Requests are spaced at least MIN_GAP_S apart to stay
under the free plan's limit of 5 a second.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import argparse, json, os, re, time, urllib.error, urllib.parse, urllib.request
import yaml

API = "https://api.what3words.com/v3/convert-to-3wa"
MIN_GAP_S = 0.25   # 4 requests a second at most; the free plan allows 5

class Throttle:
    def __init__(self, gap=MIN_GAP_S, clock=time.monotonic, sleep=time.sleep):
        self.gap, self.clock, self.sleep, self.last = gap, clock, sleep, None
    def wait(self):
        if self.last is not None:
            d = self.gap - (self.clock() - self.last)
            if d > 0: self.sleep(d)
        self.last = self.clock()

def fetch(lat, lon, key, opener=urllib.request.urlopen):
    """(words, square) for a point. Raises RuntimeError with what3words' message on failure."""
    q = urllib.parse.urlencode({"coordinates": f"{lat},{lon}", "language": "en", "format": "json"})
    req = urllib.request.Request(f"{API}?{q}", headers={"X-Api-Key": key, "User-Agent": "hike-kit"})
    try:
        with opener(req, timeout=20) as r: data = json.load(r)
    except urllib.error.HTTPError as e:
        try: data = json.load(e)
        except Exception: raise RuntimeError(f"what3words HTTP {e.code}") from None
    if "error" in data: raise RuntimeError(f"what3words: {data['error'].get('code')}: {data['error'].get('message')}")
    return data["words"], data["square"]

def inside(lat, lon, sq):
    sw, ne = sq["southwest"], sq["northeast"]
    return sw["lat"] <= lat <= ne["lat"] and sw["lng"] <= lon <= ne["lng"]

def set_w3w(text, cp_id, value):
    """Put `w3w: "<value>"` into checkpoint cp_id's block (replacing one already there, else after lon:)."""
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if re.fullmatch(rf"\s*- id: {re.escape(cp_id)}\s*(#.*)?", l))
    ind = len(lines[start]) - len(lines[start].lstrip()) + 2          # field indent inside the "- " item
    end = start + 1
    while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) >= ind
                                and not lines[end].lstrip().startswith("- ")):
        end += 1
    new = " " * ind + f'w3w: "{value}"'
    for i in range(start + 1, end):
        if re.match(rf"\s{{{ind}}}w3w:", lines[i]): lines[i] = new; return "\n".join(lines)
    after = next((i for i in range(start + 1, end) if re.match(rf"\s{{{ind}}}lon:", lines[i])),
                 next(i for i in range(start + 1, end) if re.match(rf"\s{{{ind}}}grid_ref:", lines[i])))
    lines.insert(after + 1, new)
    return "\n".join(lines)

def env_key(ws):
    p = os.path.join(ws, ".env")
    for line in open(p) if os.path.exists(p) else []:
        if line.startswith("W3W_API_KEY="): return line.strip().split("=", 1)[1]
    return None

def fill(hd, key, refresh=False, opener=urllib.request.urlopen, throttle=None):
    """Fill hike.yaml in hd; returns [(cp id, address, new?)]."""
    yp = os.path.join(hd, "hike.yaml"); text = open(yp).read(); h = yaml.safe_load(text)
    throttle = throttle or Throttle(); got, out = {}, []
    for c in h["checkpoints"]:
        if c.get("w3w") and not refresh: out.append((c["id"], c["w3w"], False)); continue
        where = (c["lat"], c["lon"])
        if where not in got:   # a place visited twice, or a start that is also the finish: one request
            throttle.wait()
            words, sq = fetch(*where, key, opener)
            if not inside(*where, sq): raise RuntimeError(f"{c['id']}: what3words square doesn't contain {where}")
            got[where] = "///" + words
        text = set_w3w(text, c["id"], got[where]); out.append((c["id"], got[where], True))
    check = {c["id"]: c.get("w3w") for c in yaml.safe_load(text)["checkpoints"]}
    if any(check[i] != a for i, a, _ in out): raise RuntimeError("hike.yaml didn't take the new addresses; nothing written")
    open(yp, "w").write(text)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("hike_dir"); ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(); hd = os.path.abspath(a.hike_dir)
    key = env_key(os.path.dirname(hd))
    if not key: sys.exit(f"W3W_API_KEY is not set in {os.path.dirname(hd)}/.env")
    for cp, addr, new in fill(hd, key, a.refresh):
        print(f"{cp:<7} {addr}{'' if new else '  (already set)'}")

if __name__ == "__main__":
    main()
