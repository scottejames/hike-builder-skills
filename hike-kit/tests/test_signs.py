"""Walk-to signs: one per leg, each giving the NEXT checkpoint's grid ref; a place visited
twice gets a sign per visit, labelled with the visit and the direction teams arrive from.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import build_docs  # noqa: E402
from plan_route import hav  # noqa: E402

# A route with a place visited twice (CP1 and CP3 share one spot).
HIKE = {
    "hike": {"name": "Test route", "date": None},
    "checkpoints": [
        {"id": "START", "name": "Car park", "grid_ref": "TQ 100 200", "km": 0.0},
        {"id": "CP1", "name": "Crossroads (1st visit)", "grid_ref": "TQ 110 190", "km": 1.5, "shared_with": "CP3"},
        {"id": "CP2", "name": "Village, toilets", "grid_ref": "TQ 110 180", "km": 2.5},
        {"id": "CP3", "name": "Crossroads (2nd visit)", "grid_ref": "TQ 110 190", "km": 3.5, "shared_with": "CP1"},
        {"id": "FINISH", "name": "Car park", "grid_ref": "TQ 100 200", "km": 5.0},
    ],
}


def fake_route():
    """Track: START, then 1 km due SOUTH to CP1 (so teams arrive from the NORTH), on to CP2,
    then back to CP1's spot heading WEST (so teams arrive from the EAST) as CP3, then FINISH."""
    pts = [("START", (51.000, 0.000)), (None, (50.995, 0.000)), ("CP1", (50.991, 0.000)),
           ("CP2", (50.982, 0.000)), (None, (50.991, 0.010)), (None, (50.991, 0.004)),
           ("CP3", (50.991, 0.000)), ("FINISH", (51.000, 0.000))]
    track = [p for _, p in pts]
    cum = [0.0]
    for a, b in zip(track, track[1:]): cum.append(cum[-1] + hav(a, b))
    return dict(track=track, _cum=cum, checkpoints=[{"label": l} for l, _ in pts if l],
                _cp_idx=[i for i, (l, _) in enumerate(pts) if l])


class Signs(unittest.TestCase):
    def test_one_sign_per_leg_with_the_next_grid_ref(self):
        s = build_docs.sign_list(HIKE)
        self.assertEqual([(x["at"], x["to"], x["grid_ref"]) for x in s], [
            ("START", "CP1", "TQ 110 190"), ("CP1", "CP2", "TQ 110 180"),
            ("CP2", "CP3", "TQ 110 190"), ("CP3", "FINISH", "TQ 100 200")])

    def test_shared_place_gets_a_sign_per_visit_with_arrival_direction(self):
        s = {x["at"]: x for x in build_docs.sign_list(HIKE, fake_route())}
        self.assertEqual((s["CP1"]["visit"], s["CP1"]["arrive_from"]), (1, "NORTH"))
        self.assertEqual((s["CP3"]["visit"], s["CP3"]["arrive_from"]), (2, "EAST"))
        self.assertIsNone(s["CP2"]["visit"])

    @unittest.skipUnless(shutil.which("soffice") and shutil.which("pdfinfo"), "needs LibreOffice and poppler")
    def test_pdf_has_one_landscape_page_per_sign(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "test_signs.pdf")
            n, want = build_docs.build_signs(HIKE, fake_route(), out, d)
            self.assertEqual((n, want), (4, 4))
            text = build_docs.page_text(out, 2)
            self.assertIn("TQ 110 180", text)
            self.assertIn("1st visit", text)
            import re, subprocess
            w, h = map(float, re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", subprocess.run(
                ["pdfinfo", out], capture_output=True, text=True).stdout).groups())
            self.assertGreater(w, h)


if __name__ == "__main__":
    unittest.main()
