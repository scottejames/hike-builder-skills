"""what3words filler: throttled, one request per distinct place, answers checked, hike.yaml edited in place.
No network: the API is replaced by a fake.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import io, json, os, sys, tempfile, unittest
import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import w3w  # noqa: E402

HIKE = """schema: 1
hike: {name: Test, slug: test}
checkpoints:
  - id: START              # the car park
    name: Car park
    grid_ref: TQ 100 200
    lat: 51.0
    lon: -0.1
    km: 0.0
  - id: CP1
    name: Crossroads
    grid_ref: TQ 110 190
    lat: 50.99
    lon: -0.09
    km: 1.5
    w3w: "///already.set.here"
  - id: FINISH
    name: Car park
    grid_ref: TQ 100 200
    lat: 51.0
    lon: -0.1
    km: 3.0
legs: []   # kept as written
"""


class FakeAPI:
    def __init__(self, square_ok=True): self.calls, self.ok = [], square_ok
    def __call__(self, req, timeout=None):
        self.calls.append(req)
        q = dict(x.split("=") for x in req.full_url.split("?")[1].split("&"))
        lat, lon = map(float, q["coordinates"].replace("%2C", ",").split(","))
        d = 0.00001 if self.ok else -0.001
        body = {"words": f"word.{len(self.calls)}.test",
                "square": {"southwest": {"lat": lat - d, "lng": lon - d}, "northeast": {"lat": lat + d, "lng": lon + d}}}
        return io.BytesIO(json.dumps(body).encode())


class NoWait(w3w.Throttle):
    def __init__(self): super().__init__(clock=lambda: 0.0, sleep=lambda s: None)


class Fill(unittest.TestCase):
    def run_fill(self, api, refresh=False):
        d = tempfile.mkdtemp(); open(os.path.join(d, "hike.yaml"), "w").write(HIKE)
        out = w3w.fill(d, "KEY12345", refresh, opener=api, throttle=NoWait())
        return out, open(os.path.join(d, "hike.yaml")).read()

    def test_one_request_per_place_and_existing_kept(self):
        api = FakeAPI(); out, text = self.run_fill(api)
        self.assertEqual(len(api.calls), 1)                       # START and FINISH share a place; CP1 already set
        cps = {c["id"]: c["w3w"] for c in yaml.safe_load(text)["checkpoints"]}
        self.assertEqual(cps, {"START": "///word.1.test", "CP1": "///already.set.here", "FINISH": "///word.1.test"})
        self.assertIn("# the car park", text); self.assertIn("legs: []   # kept as written", text)

    def test_key_goes_in_a_header_not_the_url(self):
        api = FakeAPI(); self.run_fill(api)
        self.assertNotIn("KEY12345", api.calls[0].full_url)
        self.assertEqual(api.calls[0].get_header("X-api-key"), "KEY12345")

    def test_refresh_redoes_existing(self):
        api = FakeAPI(); out, text = self.run_fill(api, refresh=True)
        self.assertEqual(len(api.calls), 2)

    def test_answer_for_the_wrong_square_is_refused_and_nothing_written(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, "hike.yaml"); open(p, "w").write(HIKE)
        with self.assertRaises(RuntimeError):
            w3w.fill(d, "K", opener=FakeAPI(square_ok=False), throttle=NoWait())
        self.assertEqual(open(p).read(), HIKE)


class Throttle(unittest.TestCase):
    def test_requests_are_spaced_to_under_5_a_second(self):
        t = [0.0]; slept = []
        def sleep(s): slept.append(s); t[0] += s
        th = w3w.Throttle(clock=lambda: t[0], sleep=sleep)
        for _ in range(10): th.wait(); t[0] += 0.01         # each request takes 10 ms
        self.assertGreaterEqual(w3w.MIN_GAP_S, 0.2)          # 5 a second at most
        self.assertEqual(len(slept), 9)
        self.assertTrue(all(abs(s - (w3w.MIN_GAP_S - 0.01)) < 1e-9 for s in slept))


if __name__ == "__main__":
    unittest.main()
