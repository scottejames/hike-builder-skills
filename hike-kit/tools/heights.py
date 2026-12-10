#!/usr/bin/env python3
"""Ground heights and climb along a route, from OS Terrain 50 (Ordnance Survey open data).

Usage:
  heights.py fetch            download OS Terrain 50 (one 162 MB file) into ~/.cache/hike-kit/terrain50/
  heights.py HIKE_DIR         print the climb on each leg of a hike (from its GPX track)

Where the climb is used: every time in the documents is
    walking time at the base pace (4 km/h planning, unchanged)  +  1 minute for every 10 m of climb
That second part is Naismith's rule. Going downhill adds nothing. See documentation-style.md, "Timings".

Data: OS Terrain 50, a height every 50 m across Great Britain, free under the Open Government Licence
(contains OS data © Crown copyright and database right). The download is kept as a cache and only the
10 km tiles a route touches are read. Height at a point is interpolated from the four nearest grid
heights. Climb is measured every 25 m along the track; a rise only counts once it reaches 3 m, so the
small ups and downs of the grid don't add up to a climb that isn't there.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import hashlib, io, json, math, os, re, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from osgb import wgs84_to_osgb  # noqa: E402

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "hike-kit", "terrain50")
ZIP = os.path.join(CACHE, "terr50_gagg_gb.zip")
API = "https://api.os.uk/downloads/v1/products/Terrain50/downloads"
STEP_M = 25          # sample the track this often
THRESHOLD_M = 3      # a rise counts once it reaches this
MIN_PER_10M = 1      # Naismith's rule: 1 minute for every 10 m of climb

def fetch():
    """Download OS Terrain 50 (ASCII grid) once, checking OS's published MD5."""
    os.makedirs(CACHE, exist_ok=True)
    meta = next(d for d in json.load(urllib.request.urlopen(API, timeout=60))
                if d["format"].startswith("ASCII Grid"))
    if os.path.exists(ZIP) and _md5(ZIP) == meta["md5"]:
        print("already up to date:", ZIP); return ZIP
    tmp = ZIP + ".part"
    urllib.request.urlretrieve(meta["url"], tmp)
    if _md5(tmp) != meta["md5"]:
        os.remove(tmp); raise SystemExit("heights: download failed its MD5 check; try again")
    os.replace(tmp, ZIP); print("downloaded", ZIP, f"({meta['size'] // 1_000_000} MB)")
    return ZIP

def _md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def tile_name(e, n):
    """10 km tile of a grid point, e.g. (533300, 112900) -> 'TQ31' (standard National Grid lettering)."""
    e100, n100 = int(e // 100000), int(n // 100000)
    l1 = (19 - n100) - (19 - n100) % 5 + (e100 + 10) // 5
    l2 = (19 - n100) * 5 % 25 + e100 % 5
    L = lambda i: "ABCDEFGHJKLMNOPQRSTUVWXYZ"[i]   # no I
    return f"{L(l1)}{L(l2)}{int(e % 100000 // 10000)}{int(n % 100000 // 10000)}"

_TILES = {}
_ZIPF = None

def _tile(name):
    """(xll, yll, cell, nrows, rows of heights) for a 10 km tile, or None if OS has no tile there (sea)."""
    global _ZIPF
    if name in _TILES: return _TILES[name]
    if _ZIPF is None:
        if not os.path.exists(ZIP):
            raise SystemExit("heights: OS Terrain 50 is not downloaded. Run: python3 hike-kit/tools/heights.py fetch")
        _ZIPF = zipfile.ZipFile(ZIP)
    inner = [x for x in _ZIPF.namelist() if re.search(rf"/{name.lower()}_OST50GRID_\d+\.zip$", x)]
    if not inner:
        _TILES[name] = None; return None
    z = zipfile.ZipFile(io.BytesIO(_ZIPF.read(inner[0])))
    lines = z.read(f"{name}.asc").decode().split("\n")
    head, k = {}, 0
    while lines[k].split() and lines[k].split()[0][0].isalpha():   # header: ncols, nrows, xllcorner ...
        key, v = lines[k].split(); head[key.lower()] = float(v); k += 1
    rows = [[float(x) for x in line.split()] for line in lines[k:] if line.strip()]
    _TILES[name] = (head["xllcorner"], head["yllcorner"], head["cellsize"], int(head["nrows"]), rows)
    return _TILES[name]

def _grid(e, n):
    """Height at a grid post (cell centre) next to (e, n); posts are 50 m apart."""
    t = _tile(tile_name(e, n))
    if t is None: return 0.0                    # no tile: sea level
    xll, yll, cell, nrows, rows = t
    col = int((e - xll) // cell); row = nrows - 1 - int((n - yll) // cell)
    return rows[row][col]

def height(lat, lon):
    """Ground height in metres at a WGS84 point, interpolated between the four nearest grid heights."""
    e, n = wgs84_to_osgb(lat, lon)
    cell = 50.0
    x0 = math.floor((e - cell / 2) / cell) * cell + cell / 2; y0 = math.floor((n - cell / 2) / cell) * cell + cell / 2
    fx, fy = (e - x0) / cell, (n - y0) / cell
    h00, h10 = _grid(x0, y0), _grid(x0 + cell, y0)
    h01, h11 = _grid(x0, y0 + cell), _grid(x0 + cell, y0 + cell)
    return (h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy)

def _hav(a, b):
    R = 6371000; la1, lo1 = map(math.radians, a); la2, lo2 = map(math.radians, b)
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def climb_from_heights(hs, threshold=THRESHOLD_M):
    """Total climb of a height series: a rise counts once it reaches `threshold` metres above the last low."""
    if not hs: return 0.0
    total, ref = 0.0, hs[0]
    for h in hs[1:]:
        if h >= ref + threshold: total += h - ref; ref = h
        elif h < ref: ref = h
    return total

def profile(track):
    """[(distance m, height m)] every STEP_M along a [(lat, lon)] track, plus its last point."""
    out, d, nxt = [], 0.0, 0.0
    for a, b in zip(track, track[1:]):
        seg = _hav(a, b)
        while nxt <= d + seg:
            f = (nxt - d) / seg if seg else 0.0
            p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            out.append((nxt, height(*p))); nxt += STEP_M
        d += seg
    if track: out.append((d, height(*track[-1])))
    return out

def climb_between(prof, km_a, km_b):
    """Climb in metres between two distances (km) along a profile, measured on that stretch alone."""
    return round(climb_from_heights([h for d, h in prof if km_a * 1000 - 1e-6 <= d <= km_b * 1000 + 1e-6]))

def leg_climbs(track, kms):
    """Climb in metres on each leg between consecutive distances in `kms`: [0, leg 1, leg 2 ...]."""
    prof = profile(track)
    return [0] + [climb_between(prof, a, b) for a, b in zip(kms, kms[1:])]

def minutes(climb_m):
    """Naismith's rule: the extra minutes for a climb."""
    return int(climb_m / 10 * MIN_PER_10M + 0.5)   # halves round up: 85 m -> 9 min

def track_from_gpx(path):
    pts = re.findall(r'<trkpt lat="([-\d.]+)" lon="([-\d.]+)"', open(path).read())
    return [(float(a), float(b)) for a, b in pts]

def main():
    if sys.argv[1:] == ["fetch"]: fetch(); return
    import yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    track = track_from_gpx(os.path.join(hd, f"{h['hike']['slug']}.gpx"))
    cps = h["checkpoints"]; up = leg_climbs(track, [c["km"] for c in cps])
    print("leg              km   climb   extra (1 min per 10 m)")
    for a, b, u in zip(cps, cps[1:], up[1:]):
        print(f"{a['id']:>6}-{b['id']:<8}{b['km'] - a['km']:5.2f} {u:5d} m  +{minutes(u)} min")
    print(f"total climb {sum(up)} m: +{sum(minutes(u) for u in up)} min")

if __name__ == "__main__":
    main()
