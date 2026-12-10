"""Checkpoint challenges: which checkpoints run one, the stop time they add, the pre-walk rows and the
briefing box.

Uses the worked example (examples/ditchling-stanmer.yaml): CP1 and CP3 are the same place visited twice,
and CP2 is the toilet stop.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import prewalk  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


def example(on=True):
    h = yaml.safe_load(open(EXAMPLE))
    h["checkpoint_challenges"] = on; h["teams"]["count"] = 8
    return h, B.merged(h, B.load_settings())


class Which(unittest.TestCase):
    def test_second_visit_and_ends_run_no_challenge(self):
        h, _ = example()
        self.assertEqual(B.challenge_cps(h), ["CP1", "CP2", "CP4"])

    def test_none_when_off(self):
        h, _ = example(on=False)
        self.assertEqual(B.challenge_cps(h), [])


class StopTime(unittest.TestCase):
    def test_challenge_and_toilet_stops(self):
        h, E = example()
        E["chal_stop"] = {"min": 10, "max": 20}; E["stop"] = {"min": 0, "max": 30}
        D = B.dwell(h, E)
        self.assertEqual(D["CP1"], (10, 20))
        self.assertEqual(D["CP3"], (0, 0))    # 2nd visit: rest stop, no challenge time
        self.assertEqual(D["CP2"], (10, 30))  # toilet and challenge: the longer of the two
        self.assertEqual(D["START"], (0, 0))

    def test_stops_are_added_after_the_checkpoint(self):
        h, E = example()
        off = {r["id"]: r for r in B.timings(*example(on=False))}
        on = {r["id"]: r for r in B.timings(h, E)}
        lo = E["chal_stop"]["min"]; hi = E["chal_stop"]["max"]
        self.assertEqual(on["CP1"]["planned"], off["CP1"]["planned"])            # nothing before CP1
        self.assertEqual(on["CP2"]["planned"], off["CP2"]["planned"] + lo)       # after CP1's challenge
        self.assertEqual(on["FINISH"]["planned"], off["FINISH"]["planned"] + 3 * lo)
        self.assertEqual(on["FINISH"]["close"], off["FINISH"]["close"] + 2 * hi)  # CP2's toilet stop was already in

    def test_page_4_says_so(self):
        h, E = example()
        p4 = B.page_safety(h, E, B.timings(h, E))
        self.assertIn("plus challenge stops (none on a second visit) and the CP2 toilet stop.", p4)
        self.assertIn(f'"Planned" (first team, 4 km/h) stop {E["chal_stop"]["min"]} min at each checkpoint.', p4)
        self.assertIn(f'the last at 3 km/h stopping {E["chal_stop"]["max"]} min at CP1, CP4 and {E["stop"]["max"]} min at CP2.', p4)


class PreWalk(unittest.TestCase):
    def setUp(self):
        self.hd = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.hd)

    def rows(self, h):
        p, _, _ = prewalk.write(h, self.hd)
        return [prewalk._cells(l)[0] for l in open(p).read().splitlines() if l.startswith("| challenge.")]

    def test_one_row_per_challenge_checkpoint(self):
        h, _ = example()
        self.assertEqual(self.rows(h), ["challenge.CP1", "challenge.CP2", "challenge.CP4"])

    def test_row_goes_once_set_and_none_when_off(self):
        h, _ = example(); h["checkpoints"][1]["challenge"] = "Build a stretcher"
        self.assertEqual(self.rows(h), ["challenge.CP2", "challenge.CP4"])
        self.assertEqual(self.rows(example(on=False)[0]), [])

    def test_answers_are_kept(self):
        h, _ = example(); p, _, _ = prewalk.write(h, self.hd)
        row = next(l for l in open(p).read().splitlines() if l.startswith("| challenge.CP4 |"))
        t = open(p).read().replace(row, row[:-len("|  |  |")] + "| Knots | Ropes |")
        open(p, "w").write(t)
        prewalk.write(h, self.hd)
        self.assertIn("| Knots | Ropes |", next(l for l in open(p).read().splitlines() if l.startswith("| challenge.CP4 |")))


class Briefing(unittest.TestCase):
    def pages(self, h, E):
        T, MT = B.timings(h, E), B.marshal_timings(h, E)
        return {v.get("label"): briefing.render(briefing.load(t), v) for t, v in briefing.sections(h, E, T, MT, {}) if t == "checkpoint-page.md"}

    def test_challenge_box_and_rest_visit(self):
        h, E = example(); h["checkpoints"][1]["challenge"] = "Build a stretcher"
        P = self.pages(h, E)
        self.assertIn("## Your challenge", P["CP1 / CP3"]); self.assertIn("Build a stretcher", P["CP1 / CP3"])
        self.assertIn("Second visit (CP3): no challenge.", P["CP1 / CP3"])
        self.assertIn("## Your challenge", P["CP2"]); self.assertNotIn("Second visit", P["CP2"])
        self.assertNotIn("## Your challenge", P["START"])

    def test_no_box_when_off(self):
        h, E = example(on=False)
        self.assertNotIn("## Your challenge", "".join(self.pages(h, E).values()))


if __name__ == "__main__":
    unittest.main()
