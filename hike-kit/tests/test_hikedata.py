"""The check-in export (<slug>_hikedata.json for the hike check-in system).

Uses the worked example (examples/ditchling-stanmer.yaml): 5 legs, CP1/CP3 a place visited twice.
Climb is set by hand (no network): 0, 25, 60, 5 and 110 m on the five legs.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import datetime, json, os, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import hikedata  # noqa: E402
import scoring  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")
CP_KEYS = ["id", "name", "grid_ref", "w3w", "lat", "lon", "km", "toilets", "challenge"]
LEG_KEYS = ["from", "to", "km", "walk_min", "climb_min", "allowed_min"]


def example(on=True, **teams):
    h = yaml.safe_load(open(EXAMPLE)); h["checkpoint_challenges"] = on
    h["teams"].update(dict(count=8, start_interval_min=10), **teams)
    E = B.merged(h, B.load_settings())
    E["climb_m"] = dict(zip([c["id"] for c in h["checkpoints"][1:]], [0, 25, 60, 5, 110]))
    return h, E, B.timings(h, E)


class Shape(unittest.TestCase):
    def setUp(self):
        self.h, self.E, self.T = example()
        self.d = hikedata.data(self.h, self.E, self.T)

    def test_top_level(self):
        self.assertEqual(list(self.d), ["schema", "hike", "teams", "checkpoints", "legs"])
        self.assertEqual(self.d["schema"], 1)
        self.assertEqual(list(self.d["hike"]), ["name", "slug", "date", "section"])
        self.assertEqual(list(self.d["teams"]), ["count", "start_interval_min", "first_start"])
        self.assertEqual(self.d["hike"]["slug"], self.h["hike"]["slug"])
        self.assertEqual(self.d["teams"]["count"], 8); self.assertEqual(self.d["teams"]["start_interval_min"], 10)

    def test_checkpoints_in_route_order(self):
        cps = self.d["checkpoints"]
        self.assertEqual([c["id"] for c in cps], [c["id"] for c in self.h["checkpoints"]])
        self.assertEqual((cps[0]["id"], cps[-1]["id"]), ("START", "FINISH"))
        for c in cps:
            self.assertEqual(list(c), CP_KEYS)
            self.assertIsInstance(c["toilets"], bool); self.assertIsInstance(c["challenge"], bool)

    def test_challenge_follows_challenge_cps(self):
        self.assertEqual([c["id"] for c in self.d["checkpoints"] if c["challenge"]], B.challenge_cps(self.h))
        self.assertEqual([c["id"] for c in self.d["checkpoints"] if c["challenge"]], ["CP1", "CP2", "CP4"])
        off = hikedata.data(*example(on=False))
        self.assertFalse(any(c["challenge"] for c in off["checkpoints"]))

    def test_one_leg_per_consecutive_pair(self):
        cps = [c["id"] for c in self.d["checkpoints"]]
        self.assertEqual([(l["from"], l["to"]) for l in self.d["legs"]], list(zip(cps, cps[1:])))
        for l in self.d["legs"]:
            self.assertEqual(list(l), LEG_KEYS)
            self.assertEqual(l["allowed_min"], l["walk_min"] + l["climb_min"])
        self.assertEqual([l["climb_min"] for l in self.d["legs"]], [0, 3, 6, 1, 11])   # 1 min per 10 m, rounded up

    def test_allowed_is_the_score_sheet_time_allowed(self):
        sheets = {v["label"]: v for t, v in scoring.sections(self.h, self.E, self.T) if t == "score-sheet.md"}
        for l in self.d["legs"]:
            s = sheets[l["to"]]
            self.assertEqual(s["from"], l["from"])
            self.assertEqual(scoring._hmm(l["allowed_min"]), s["allowed"])
            self.assertEqual((l["walk_min"], l["climb_min"]), (s["walk"], s["climb"]))

    def test_date_and_first_start(self):
        self.assertIsNone(hikedata.data(*example(first_start=None))["teams"]["first_start"])
        h, E, T = example(first_start="9:30"); h["hike"]["date"] = datetime.date(2027, 2, 13)
        d = hikedata.data(h, E, T)
        self.assertEqual((d["hike"]["date"], d["teams"]["first_start"]), ("2027-02-13", "09:30"))
        self.assertEqual(hikedata.data(*example(first_start=570))["teams"]["first_start"], "09:30")   # YAML 1.1 sexagesimal

    def test_written_file(self):
        self.h["hike"]["name"] = "Ditchling – Stanmer"
        with tempfile.TemporaryDirectory() as d:
            p = hikedata.write(self.h, self.E, self.T, os.path.join(d, "x_hikedata.json"))
            with open(p, encoding="utf-8") as f: txt = f.read()
        self.assertEqual(json.loads(txt), hikedata.data(self.h, self.E, self.T))
        self.assertTrue(txt.startswith('{\n  "schema": 1,'))   # indent 2
        self.assertIn('"Ditchling – Stanmer"', txt)            # UTF-8, not \u escapes


if __name__ == "__main__":
    unittest.main()
