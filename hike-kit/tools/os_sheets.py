#!/usr/bin/env python3
"""Which OS Explorer (1:25,000) sheets a route needs, worked out from the route itself.

Usage:
  os_sheets.py HIKE_DIR       prints the sheets for the hike's route (from <slug>.gpx, else its points)

Sheet outlines come from the osgb package's data file (python3 -m pip install --user osgb; MIT licence;
Toby Thurston's Explorer index, with extensions and insets). The file is read directly, because the
package can't be imported next to the kit's own osgb.py. Every point of the route is looked up, and the
fewest sheets that cover all of them are chosen. Where the index holds a sheet under both its old and
current number (same outline, e.g. 122 and OL11), the current OL number is used.

Nothing here is typed in by hand: there is no hike.map field. The build uses the routed track; the
website uses the GPX track the build wrote.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os, re, ast

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from osgb import wgs84_to_osgb  # noqa: E402  (the kit's own osgb.py, not the package)

_SHEETS = None

def _load():
    """Explorer sheets from the osgb package's data file: key -> (number, title, polygon, parent key).
    Read directly: the package can't be imported next to the kit's own osgb.py (same name)."""
    global _SHEETS
    if _SHEETS is not None: return _SHEETS
    import importlib.machinery
    here = os.path.realpath(HERE)   # the kit may be reached through a link: compare real paths
    spec = importlib.machinery.PathFinder.find_spec(
        "osgb", [p for p in sys.path if p and os.path.realpath(p) != here])
    f = os.path.join(os.path.dirname(spec.origin), "maps-explorer.txt") if spec and spec.origin else ""
    if not os.path.exists(f):
        raise SystemExit("os_sheets: the osgb package is missing. Install it with: python3 -m pip install --user osgb")
    _SHEETS = {}
    for line in open(f, encoding="utf-8"):
        if not line.strip(): continue
        sheet, inset, _bbox, _area, title, poly = (x.strip() for x in line.split("  ") if x)
        key = sheet if inset == "." else f"{sheet}.{inset}"
        _SHEETS[key] = (sheet.strip("NEWS"), title, ast.literal_eval(poly), sheet if inset != "." else "")
    return _SHEETS

def _inside(e, n, poly):
    """Point in polygon (ray casting); a point on the edge counts as inside."""
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:]):
        if min(x1, x2) <= e <= max(x1, x2) and min(y1, y2) <= n <= max(y1, y2) and (x2 - x1) * (n - y1) == (y2 - y1) * (e - x1):
            return True
        if (y1 > n) != (y2 > n) and e < x1 + (n - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit

def keys_at(e, n):
    """Main sheets (an inset counts as its sheet) covering a grid point, superseded numbers dropped."""
    S = _load()
    ks = {S[k][3] or k for k, v in S.items() if _inside(e, n, v[2])}
    return {k for k in ks if S[k][0].startswith("OL") or not any(
        o != k and S[o][0].startswith("OL") and S[o][2] == S[k][2] for o in ks)}

def sheets(points):
    """Fewest Explorer sheets covering every (lat, lon) point, largest coverage first.
    Returns [(number, title)] e.g. [('OL11', 'Brighton & Hove')], or [] if no point is covered."""
    S = _load()
    left = [c for c in (keys_at(*wgs84_to_osgb(lat, lon)) for lat, lon in points) if c]
    chosen = []
    while left:
        count = {}
        for c in left:
            for k in c: count[k] = count.get(k, 0) + 1
        best = max(sorted(count), key=lambda k: (count[k], k.startswith("OL")))
        chosen.append(best); left = [c for c in left if best not in c]
    out = []
    for k in chosen:   # both sides of a double-sided sheet (OL22E, OL22W) are one map
        x = (S[k][0], re.sub(r"\s*\(.*\)$", "", S[k][1]).strip())
        if x[0] not in [o[0] for o in out]: out.append(x)
    return out

def text(found):
    """'OS Explorer OL11 Brighton & Hove' or 'OS Explorer OL11 Brighton & Hove and OS Explorer 135 Ashdown Forest'."""
    if not found: return "the OS Explorer map for the area"
    names = [f"OS Explorer {n} {t}" for n, t in found]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]

def points_from_gpx(path):
    pts = re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)"', open(path).read())
    return [(float(a), float(b)) for a, b in pts]

def points_from_hike(h):
    """Fallback when there is no track: every checkpoint, marshal and turn point."""
    P = [(c["lat"], c["lon"]) for c in h["checkpoints"] if "lat" in c]
    P += [(m["lat"], m["lon"]) for m in h.get("marshals") or [] if "lat" in m]
    P += [(d["lat"], d["lon"]) for l in h.get("legs") or [] for d in l.get("directions") or [] if "lat" in d]
    return P

def for_hike(h, hd=None, track=None):
    """Sheets for a hike: from the given track, else <slug>.gpx in the hike folder, else its points."""
    if track: return sheets(track)
    g = os.path.join(hd, f"{h['hike']['slug']}.gpx") if hd else None
    if g and os.path.exists(g): return sheets(points_from_gpx(g))
    return sheets(points_from_hike(h))

def main():
    import yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    print(text(for_hike(h, hd)))

if __name__ == "__main__":
    main()
