"""gpx_route.py: a GPX becomes routing points only if every part of it is on OSM paths
walkers may use; anything else is NOT POSSIBLE, never re-routed to fit."""
import sys; sys.dont_write_bytecode = True
import json, os, shutil, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import gpx_route as X, plan_route as PR

LAT0, LON0 = 50.9, -0.1
DLAT, DLON = 0.0009, 0.0014   # about 100 m each way

def ll(i, j):
    return (round(LAT0 + j*DLAT, 7), round(LON0 + i*DLON, 7))

def way(pts, **tags):
    return {"tags": {"highway": "bridleway", **tags}, "geometry": [{"lat": a, "lon": b} for a, b in pts]}

TMP = tempfile.mkdtemp()

def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)

def osm_dir(ways):
    d = tempfile.mkdtemp(dir=TMP)
    json.dump({"elements": ways}, open(os.path.join(d, "ways.json"), "w"))
    return d

def gpx(pts, wpts=(), rte=False):
    f = tempfile.NamedTemporaryFile("w", suffix=".gpx", delete=False, dir=TMP)
    tag = "rtept" if rte else "trkpt"; body = "".join(f'<{tag} lat="{a}" lon="{b}"/>' for a, b in pts)
    body = f"<rte>{body}</rte>" if rte else f"<trk><trkseg>{body}</trkseg></trk>"
    w = "".join(f'<wpt lat="{a}" lon="{b}"><name>{n}</name></wpt>' for n, a, b in wpts)
    f.write(f'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1">{w}{body}</gpx>'); f.close()
    return f.name

# a 5 x 3 grid of bridleways, one node every 100 m
GRID = [way([ll(i, j) for i in range(5)]) for j in range(3)] + [way([ll(i, j) for j in range(3)]) for i in range(5)]

def run(ways, track, fixed_cps=()):
    d = osm_dir(ways); samples = X.resample(track); P = X.Proj(*track[0])
    gaps = X.off_path(samples, P, d, 30)
    if gaps: return gaps, None
    fixed = {0: "START", len(samples) - 1: "FINISH"}
    for i, lab, _ in X.place_checkpoints(list(fixed_cps), samples, P): fixed[i] = lab
    G, _, _ = PR.load_graph(d)
    return [], X.match(G, X.Nodes(G, P), samples, fixed, P, 30)

def routed(G, anchors):
    full = [anchors[0][2]]; used = set()
    for (_, _, a), (_, _, b) in zip(anchors, anchors[1:]):
        p = PR.shortest(G, a, b, used); full += p[1:]
        for u, v in zip(p, p[1:]): used.add((u, v)); used.add((v, u))
    return full

class GpxRoute(unittest.TestCase):
    def test_reads_track_route_and_waypoints(self):
        t, w = X.read_gpx(gpx([ll(0, 0), ll(1, 0)], [("CP1", *ll(1, 0))]))
        self.assertEqual(t, [ll(0, 0), ll(1, 0)]); self.assertEqual(w, [("CP1", *ll(1, 0))])
        t, _ = X.read_gpx(gpx([ll(0, 0), ll(0, 1)], rte=True))
        self.assertEqual(len(t), 2)

    def test_a_gpx_with_no_track_is_not_possible(self):
        with self.assertRaises(X.NotPossible):
            X.read_gpx(gpx([], [("x", *ll(0, 0))]))

    def test_resample_every_20_m_with_both_ends(self):
        s = X.resample([ll(0, 0), ll(4, 0)])
        self.assertEqual(s[0], ll(0, 0)); self.assertEqual(s[-1], ll(4, 0))
        self.assertTrue(all(abs(PR.hav(a, b) - 20) < 0.5 for a, b in zip(s, s[1:-1])))

    def test_a_route_on_mapped_paths_is_reproduced(self):
        track = [ll(0, 0), ll(4, 0), ll(4, 2), ll(0, 2), ll(0, 0)]   # round the outside
        gaps, anchors = run(GRID, track)
        self.assertEqual(gaps, [])
        G, _, _ = PR.load_graph(osm_dir(GRID))
        line = routed(G, anchors)
        P = X.Proj(*track[0]); idx = X.SegIndex([(P(a), P(b)) for a, b in zip(line, line[1:])])
        self.assertTrue(all(idx.dist(P(s), 30) is not None for s in X.resample(track)))
        self.assertLess(len(anchors), 8)

    def test_a_stretch_off_the_paths_is_not_possible(self):
        track = [ll(0, 0), ll(2, 0), ll(3, 1.5), ll(4, 0)]           # cuts across a field
        gaps, anchors = run(GRID, track)
        self.assertIsNone(anchors)
        self.assertEqual(len(gaps), 2)   # it crosses the middle path, so two stretches
        self.assertTrue(all("no path here" in g[2] for g in gaps))

    def test_a_way_closed_to_walkers_is_named(self):
        ways = [way([ll(0, 0), ll(2, 0)]), way([ll(2, 0), ll(4, 0)], highway="service", access="private")]
        gaps, _ = run(ways, [ll(0, 0), ll(4, 0)])
        self.assertEqual(len(gaps), 1); self.assertIn("access=private", gaps[0][2])

    def test_checkpoints_in_walking_order_and_a_place_visited_twice(self):
        track = [ll(0, 0), ll(4, 0), ll(4, 2), ll(2, 2), ll(2, 0), ll(0, 0)]
        samples = X.resample(track); P = X.Proj(*track[0])
        placed = X.place_checkpoints([("CP1", ll(2, 0)), ("CP2", ll(4, 2)), ("CP3", ll(2, 0))], samples, P)
        self.assertEqual([p[1] for p in placed], ["CP1", "CP2", "CP3"])
        self.assertLess(placed[0][0], placed[1][0]); self.assertLess(placed[1][0], placed[2][0])
        self.assertLess(placed[0][0] * X.STEP, 300); self.assertGreater(placed[2][0] * X.STEP, 800)

    def test_a_checkpoint_off_the_route_is_not_possible(self):
        samples = X.resample([ll(0, 0), ll(4, 0)]); P = X.Proj(*ll(0, 0))
        with self.assertRaises(X.NotPossible):
            X.place_checkpoints([("CP1", ll(2, 3))], samples, P)

    def test_checkpoints_are_kept_as_labelled_points(self):
        track = [ll(0, 0), ll(4, 0), ll(4, 2)]
        _, anchors = run(GRID, track, [("CP1", ll(3, 0))])
        self.assertEqual([lab for _, lab, _ in anchors if lab], ["START", "CP1", "FINISH"])
        s = X.points_string(anchors)
        self.assertTrue(s.startswith("START@") and "CP1@" in s and s.split(";")[-1].startswith("FINISH@"))

if __name__ == "__main__":
    unittest.main()
