#!/usr/bin/env python3
"""Turn a GPX route into routing points that plan_route.py reproduces on OSM paths.

Usage:
  gpx_route.py ROUTE.gpx --osm HIKE_DIR/.osm [--checkpoints "CP1@lat,lon;CP2@lat,lon"]
      [--tolerance 30] [--known-huts known-huts.yaml] [--refresh]

Reads the GPX track (or route) and any waypoints, fetches the OSM paths around it
(osm_fetch.ensure; prints the bbox for route.osm_bbox), and checks that every part
of the track lies on a path walkers may use in OSM (within --tolerance metres).

If any stretch is not on such a path the GPX cannot be followed: it prints
NOT POSSIBLE with where each stretch is and exits with status 2. It never
re-routes around the gap; the user decides what to do.

Otherwise it finds the fewest routing points (START, ~shaping points, checkpoints,
FINISH) for which the router's line stays within the tolerance of the GPX, the same
router plan_route.py uses, checks the whole routed line against the GPX, and prints:
  - ROUTING POINTS: the string for route.routing_points
  - the GPX waypoints with their km along the route
  - CANDIDATE PLACES within 200 m of the route (road access, parking, toilets,
    huts, cafes and pubs) with km and % of the distance, for choosing checkpoints

--checkpoints are given in walking order; each is placed at the nearest point of the
route after the one before (so a place visited twice is given twice). A checkpoint
more than 200 m from the route is NOT POSSIBLE. START and FINISH are the ends of the GPX.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import argparse, json, math, os
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_route as PR
from osgb import gridref

STEP = 20          # GPX resampled every STEP metres
CP_MAX_M = 200     # a checkpoint must be this close to the route
NEAR_M = 200       # candidate places listed within this distance of the route
NODE_M = 15        # an OSM node this close to the GPX counts as on it (an anchor candidate)
PROBE = 8          # candidates tried past one that leads the router astray

class NotPossible(Exception):
    pass

def read_gpx(path):
    """Return (track [(lat, lon)], waypoints [(name, lat, lon)]). Track points come from
    <trkpt> (all segments, in order), else <rtept>."""
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as e:
        raise NotPossible(f"cannot read {path}: {e}")
    tag = lambda e: e.tag.rsplit("}", 1)[-1]
    trk, rte, wpts = [], [], []
    for e in root.iter():
        t = tag(e)
        if t in ("trkpt", "rtept", "wpt"):
            p = (float(e.get("lat")), float(e.get("lon")))
            if t == "trkpt": trk.append(p)
            elif t == "rtept": rte.append(p)
            else:
                nm = next((c.text for c in e if tag(c) == "name"), None) or "waypoint"
                wpts.append((nm.strip(), *p))
    track = [p for i, p in enumerate(trk or rte) if i == 0 or p != (trk or rte)[i-1]]
    if len(track) < 2:
        raise NotPossible(f"{os.path.basename(path)} has no track or route in it, only waypoints")
    return track, wpts

def resample(track, step=STEP):
    """Points every `step` metres along the track, always including both ends."""
    cum = [0.0]
    for a, b in zip(track, track[1:]): cum.append(cum[-1] + PR.hav(a, b))
    out, t, k = [], 0.0, 0
    while t < cum[-1]:
        while cum[k+1] < t: k += 1
        a, b = track[k], track[k+1]; d = cum[k+1] - cum[k]; f = (t - cum[k]) / d if d else 0
        out.append((a[0] + f*(b[0]-a[0]), a[1] + f*(b[1]-a[1]))); t += step
    out.append(track[-1])
    return out

class Proj:
    """Local flat projection in metres (good to well under 1% across a hike)."""
    def __init__(self, lat0, lon0):
        self.lat0, self.lon0 = lat0, lon0; self.kx = 111320*math.cos(math.radians(lat0)); self.ky = 110540
    def __call__(self, p):
        return ((p[1]-self.lon0)*self.kx, (p[0]-self.lat0)*self.ky)

def seg_dist(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    dx, dy = bx-ax, by-ay; L = dx*dx + dy*dy
    t = 0 if L == 0 else max(0, min(1, ((px-ax)*dx + (py-ay)*dy) / L))
    return math.hypot(px - ax - t*dx, py - ay - t*dy)

class SegIndex:
    """Grid index of line segments in projected metres; dist(p, r) is the distance to
    the nearest segment, or None if none is within r."""
    def __init__(self, segs, cell=50.0):
        self.c = cell; self.g = {}
        for s in segs:
            (ax, ay), (bx, by) = s[0], s[1]
            for i in range(int(min(ax, bx)//cell), int(max(ax, bx)//cell) + 1):
                for j in range(int(min(ay, by)//cell), int(max(ay, by)//cell) + 1):
                    self.g.setdefault((i, j), []).append(s)
    def nearest(self, p, r):
        k = int(r // self.c) + 1; ci, cj = int(p[0]//self.c), int(p[1]//self.c); best = None
        for i in range(ci-k, ci+k+1):
            for j in range(cj-k, cj+k+1):
                for s in self.g.get((i, j), ()):
                    d = seg_dist(p, s[0], s[1])
                    if d <= r and (best is None or d < best[0]): best = (d, s)
        return best
    def dist(self, p, r):
        b = self.nearest(p, r); return b[0] if b else None

def why_closed(t):
    """Why plan_route.cls() refuses a way to walkers, in words."""
    hw = t.get("highway")
    if t.get("foot") == "no": return "foot=no"
    if t.get("access") in ("private", "no"): return f"access={t['access']} and no public right of way"
    return f"highway={hw}"

def off_path(samples, P, osm_dir, tol):
    """Stretches of the GPX more than tol from any path walkers may use.
    Returns [(i0, i1, reason)] in sample indices."""
    ways = json.load(open(os.path.join(osm_dir, "ways.json")))["elements"]
    walk, closed = [], []
    for e in ways:
        t = e["tags"]; g = [P((q["lat"], q["lon"])) for q in e["geometry"]]
        ok = PR.cls(t) is not None
        for a, b in zip(g, g[1:]):
            (walk if ok else closed).append((a, b, None if ok else why_closed(t)))
    W, C = SegIndex(walk), SegIndex(closed)
    out = []; start = None; reasons = []
    for i, s in enumerate(samples):
        bad = W.dist(P(s), tol) is None
        if bad:
            if start is None: start, reasons = i, []
            c = C.nearest(P(s), tol)
            if c: reasons.append(c[1][2])
        if (not bad or i == len(samples) - 1) and start is not None:
            end = i - 1 if not bad else i
            why = max(set(reasons), key=reasons.count) if reasons else None
            out.append((start, end, f"follows a way closed to walkers in OSM ({why})" if why else "no path here in OSM"))
            start = None
    return out

class Nodes:
    """Exact nearest graph node (same hav metric as plan_route.route) via a grid."""
    def __init__(self, G, P, cell=100.0):
        self.P, self.c, self.g = P, cell, {}
        for n in G:
            x, y = P(n); self.g.setdefault((int(x//cell), int(y//cell)), []).append(n)
    def nearest(self, p):
        x, y = self.P(p); ci, cj = int(x//self.c), int(y//self.c); best = None; k = 0
        while True:
            for i in range(ci-k, ci+k+1):
                for j in range(cj-k, cj+k+1):
                    if max(abs(i-ci), abs(j-cj)) != k: continue
                    for n in self.g.get((i, j), ()):
                        d = PR.hav(n, p)
                        if best is None or d < best[0]: best = (d, n)
            if best and best[0] < k * self.c * 0.95: return best[1]
            k += 1
            if k > 400: raise NotPossible("no OSM path anywhere near the route")

def follows(path, samples, a, b, P, tol):
    """True if the routed path stays within tol of GPX samples a..b and back."""
    gp = [P(s) for s in samples[max(0, a-1):b+2]]
    # the snapped nodes can sit some way along the path from the samples (OSM nodes are
    # sparse on straight paths), so join each end of the route to its sample
    rp = [P(samples[a])] + [P(n) for n in path] + [P(samples[b])]
    G = SegIndex(list(zip(gp, gp[1:]))); R = SegIndex(list(zip(rp, rp[1:])))
    if any(G.dist(p, tol) is None for p in rp): return False
    if any(R.dist(P(s), tol) is None for s in samples[a:b+1]): return False
    rl = sum(math.hypot(q[0]-p[0], q[1]-p[1]) for p, q in zip(rp, rp[1:]))
    return rl <= (b - a) * STEP * 1.1 + 2 * tol

def place_checkpoints(cps, samples, P):
    """Sample index for each (label, (lat, lon)) in walking order, each after the last."""
    out = []; lo = 1
    for lab, p in cps:
        q = P(p); d = [math.hypot(*(a - b for a, b in zip(P(s), q))) for s in samples[lo:-1]]
        if not d: raise NotPossible(f"{lab}: no route left after the checkpoint before it")
        dmin = min(d)
        if dmin > CP_MAX_M:
            raise NotPossible(f"{lab} ({gridref(*p)}) is {dmin:.0f} m from the GPX route after the checkpoint before it: "
                              f"a checkpoint has to be on the route (within {CP_MAX_M} m)")
        k = next(i for i, x in enumerate(d) if x <= dmin + 25)
        while k + 1 < len(d) and d[k+1] < d[k]: k += 1
        out.append((lo + k, lab, round(d[k]))); lo = lo + k + 1
    return out

def on_route(samples, nodes, fixed, r):
    """Candidate anchors: [(sample index, node, label)] for graph nodes the GPX passes
    within r of (one per pass), plus both ends and the fixed checkpoints, in GPX order."""
    C = []
    for i, smp in enumerate(samples):
        if i in fixed:
            C.append((i, nodes.nearest(smp), fixed[i], 0.0)); continue
        n = nodes.nearest(smp); d = PR.hav(n, smp)
        if d > r: continue
        if C and C[-1][1] == n:
            if C[-1][2] is None and d < C[-1][3]: C[-1] = (i, n, None, d)
            continue
        C.append((i, n, None, d))
    out = []
    for c in C:   # a checkpoint replaces a plain pass of the same node beside it
        if out and out[-1][1] == c[1] and (out[-1][2] is None or c[2] is None):
            if c[2] is None: continue
            out.pop()
        out.append(c)
    return [(i, n, lab) for i, n, lab, _ in out]

def match(G, nodes, samples, fixed, P, tol):
    """Fewest anchors whose routed line follows the GPX. fixed maps sample index -> label
    (START, checkpoints, FINISH) and is always kept. Returns [(sample index, label or None, node)]."""
    C = on_route(samples, nodes, fixed, min(tol, NODE_M))
    stops = [k for k, c in enumerate(C) if c[2]]
    used = set(); out = [(C[0][0], C[0][2], C[0][1])]; a = 0
    def path(a, b):
        return PR.shortest(G, C[a][1], C[b][1], used)
    def ok(a, b):
        try: p = path(a, b)
        except PR.NoPath: return False
        return follows(p, samples, C[a][0], C[b][0], P, tol)
    while a < stops[-1]:
        stop = next(s for s in stops if s > a)
        if ok(a, stop):
            b = stop
        else:
            # a candidate can sit on a side path beside the GPX, so look past a few failures
            good = next((c for c in range(a + 1, min(a + PROBE, stop)) if ok(a, c)), a)
            step = 1; hi = stop
            while good > a:          # gallop out, then binary search back
                c = min(good + step, stop)
                if c == stop or not ok(a, c): hi = c; break
                good, step = c, step * 2
            while hi - good > 1:
                m = (good + hi) // 2
                if ok(a, m): good = m
                else: hi = m
            if good == a:
                smp = samples[C[a][0]]
                raise NotPossible(f"the OSM paths do not join the way the GPX goes after {gridref(*smp)} "
                                  f"({C[a][0]*STEP/1000:.2f} km): there is no mapped link here walkers may use")
            b = good
        p = path(a, b)
        for u, v in zip(p, p[1:]): used.add((u, v)); used.add((v, u))
        out.append((C[b][0], C[b][2], C[b][1])); a = b
    return out

def use_cache(osm_dir, bbox, refresh=False):
    """Fetch OSM for bbox unless the cache is fresh and already covers it (then keep the
    cache's own, larger bbox). Returns the bbox the cache holds."""
    import osm_fetch
    mp = os.path.join(osm_dir, "meta.json")
    if not refresh and os.path.exists(mp):
        held = tuple(json.load(open(mp))["bbox"])
        covers = held[0] <= bbox[0] and held[1] <= bbox[1] and held[2] >= bbox[2] and held[3] >= bbox[3]
        if covers and osm_fetch.cache_status(osm_dir, held) is None: return held
    osm_fetch.ensure(osm_dir, bbox, refresh=refresh)
    return bbox

def points_string(anchors):
    return ";".join((f"{lab}@" if lab else "~") + f"{n[0]:.6f},{n[1]:.6f}" for _, lab, n in anchors)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gpx"); ap.add_argument("--osm", required=True)
    ap.add_argument("--checkpoints", default="")
    ap.add_argument("--tolerance", type=float, default=30.0)
    ap.add_argument("--known-huts"); ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    try:
        track, wpts = read_gpx(a.gpx)
        lats = [p[0] for p in track]; lons = [p[1] for p in track]
        m = 0.5 / 111.0; ml = m / math.cos(math.radians(lats[0]))
        bbox = tuple(round(x, 5) for x in (min(lats)-m, min(lons)-ml, max(lats)+m, max(lons)+ml))
        bbox = use_cache(a.osm, bbox, a.refresh)
        print(f"route.osm_bbox: [{', '.join(f'{x:.5f}' for x in bbox)}]")
        samples = resample(track); P = Proj(*track[0]); T = (len(samples) - 1) * STEP
        print(f"GPX: {len(track)} points, {T/1000:.2f} km, {len(wpts)} waypoints"
              f"{', circular' if PR.hav(track[0], track[-1]) < 200 else ', linear'}")
        gaps = off_path(samples, P, a.osm, a.tolerance)
        if gaps:
            print(f"\nNOT POSSIBLE: {len(gaps)} stretch(es) of the GPX are not on a path walkers may use in OpenStreetMap "
                  f"(more than {a.tolerance:.0f} m from one). The route cannot be built as drawn:")
            for i0, i1, why in gaps:
                print(f"  {i0*STEP/1000:5.2f}-{i1*STEP/1000:5.2f} km  about {max(STEP, (i1-i0)*STEP)} m  "
                      f"from {gridref(*samples[i0])} to {gridref(*samples[i1])}  {samples[i0][0]:.5f},{samples[i0][1]:.5f}: {why}")
            sys.exit(2)
        cps = PR.parse_points(a.checkpoints) if a.checkpoints.strip() else []
        if any(lab is None for lab, _ in cps): raise NotPossible("--checkpoints takes LABEL@lat,lon only")
        placed = place_checkpoints(cps, samples, P)
        fixed = {0: "START", len(samples) - 1: "FINISH"}
        for i, lab, d in placed:
            fixed[i] = lab
            if d > 50: print(f"NOTE: {lab} sits on the route {d} m from the place given ({gridref(*samples[i])})")
        G, edges, nb = PR.load_graph(a.osm)
        anchors = match(G, Nodes(G, P), samples, fixed, P, a.tolerance)
        pts = points_string(anchors)
        r = PR.route(a.osm, pts)
        bad = [s for s in samples if SegIndex(list(zip(map(P, r["track"]), map(P, r["track"][1:])))).dist(P(s), a.tolerance) is None]
        if bad:
            sys.exit(f"ERROR: the routed line leaves the GPX near {gridref(*bad[0])}; this is a fault in gpx_route.py, not the GPX")
        print(f"MATCHED: router {r['total_km']:.2f} km vs GPX {T/1000:.2f} km, within {a.tolerance:.0f} m everywhere, "
              f"{sum(1 for x in anchors if not x[1])} shaping points")
        print(f"\nROUTING POINTS\n{pts}")
        cum = [i*STEP for i in range(len(samples))]
        def along(p):
            q = P(p); i = min(range(len(samples)), key=lambda k: math.hypot(*(x - y for x, y in zip(P(samples[k]), q))))
            return cum[i], math.hypot(*(x - y for x, y in zip(P(samples[i]), q)))
        if wpts:
            print("\nGPX WAYPOINTS")
            for nm, la, lo in wpts:
                k, d = along((la, lo))
                print(f"  {k/1000:5.2f} km ({100*k/T:3.0f}%)  {gridref(la, lo)}  {la:.5f},{lo:.5f}  {d:4.0f} m off route  {nm}")
        import facilities
        groups, ra = facilities.collect(a.osm, a.known_huts)
        rows = [(g.split(" (")[0], n, la, lo, x) for g, items in groups.items() for n, la, lo, x in items]
        rows += [("ROAD ACCESS", ", ".join(sorted(n)), la, lo, "") for (la, lo), n in ra]
        near = []
        for g, n, la, lo, x in rows:
            k, d = along((la, lo))
            if d <= NEAR_M: near.append((k, g, n, la, lo, x, d))
        print(f"\nCANDIDATE PLACES within {NEAR_M} m of the route (km, % of distance)")
        for k, g, n, la, lo, x, d in sorted(near):
            print(f"  {k/1000:5.2f} km ({100*k/T:3.0f}%)  {g:<14} {gridref(la, lo)}  {la:.5f},{lo:.5f}  {d:4.0f} m off  {n}  {x}".rstrip())
    except NotPossible as e:
        print(f"\nNOT POSSIBLE: {e}"); sys.exit(2)

if __name__ == "__main__":
    main()
