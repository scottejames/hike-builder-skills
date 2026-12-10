"""Climb and Naismith timings: walking time at the unchanged pace + 1 min per 10 m of climb.

The height tests need OS Terrain 50 (python3 hike-kit/tools/heights.py fetch); they are skipped without it.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, sys, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import heights  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class Climb(unittest.TestCase):
    def test_small_wobbles_do_not_count(self):
        self.assertEqual(heights.climb_from_heights([50, 51, 52, 51, 50, 52]), 0)

    def test_rises_add_up_and_descents_do_not(self):
        # up 10, down 2, up 12: 22 m of climb
        self.assertEqual(heights.climb_from_heights([0, 5, 10, 8, 20]), 22)
        self.assertEqual(heights.climb_from_heights([100, 80, 60, 40]), 0)

    def test_naismith_one_minute_per_ten_metres_halves_round_up(self):
        self.assertEqual([heights.minutes(m) for m in (0, 4, 5, 84, 85, 96, 150)], [0, 0, 1, 8, 9, 10, 15])

    def test_grid_square_names(self):
        self.assertEqual(heights.tile_name(533300, 112900), "TQ31")
        self.assertEqual(heights.tile_name(404000, 111000), "SU01")
        self.assertEqual(heights.tile_name(325000, 673000), "NT27")


class Timings(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE) as f: self.h = yaml.safe_load(f)
        self.h["teams"]["count"] = 8   # so closing times are worked out
        self.E = B.merged(self.h, B.load_settings())

    def test_four_kmh_is_still_the_base_and_climb_is_added_on_top(self):
        flat = {r["id"]: r for r in B.timings(self.h, self.E)}
        self.E["climb_m"] = {"CP1": 0, "CP2": 0, "CP3": 72, "CP4": 49, "FINISH": 60}
        hilly = {r["id"]: r for r in B.timings(self.h, self.E)}
        for cp, extra in (("CP1", 0), ("CP3", 7), ("CP4", 5), ("FINISH", 6)):
            self.assertEqual(hilly[cp]["walk_min"], flat[cp]["leg_min"])          # walking part unchanged
            self.assertEqual(hilly[cp]["leg_min"], flat[cp]["leg_min"] + extra)   # + 1 min per 10 m
        self.assertEqual(hilly["FINISH"]["run_min"], flat["FINISH"]["run_min"] + 18)
        # earliest, planned and closing times all carry the climb so far
        for k in ("earliest", "planned", "close"):
            self.assertEqual(hilly["FINISH"][k], flat["FINISH"][k] + 18)
            self.assertEqual(hilly["CP3"][k], flat["CP3"][k] + 7)

    def test_leader_pack_says_how_times_are_worked_out(self):
        self.E["climb_m"] = {"CP1": 48, "CP2": 0, "CP3": 72, "CP4": 49, "FINISH": 60}
        T = B.timings(self.h, self.E)
        p1 = B.page_checkpoints(self.h, self.E, T, [])
        self.assertIn("walking at 4 km/h (the planning pace, unchanged)", p1)
        self.assertIn("plus 1 minute for every 10 m of climb", p1)
        self.assertIn("This route climbs 229 m in all, which adds 23 min", p1)
        p4 = B.page_safety(self.h, self.E, T)
        self.assertIn("1 min for every 10 m of climb</b> (Naismith's rule; the paces below are unchanged), plus the CP2 toilet stop. \"Earliest arrival\"", p4.replace("&#x27;", "'"))
        self.assertIn("\"Planned\" (first team, 4 km/h). Closing", p4)   # a 0 min stop is not mentioned
        legs = B.page_legs(self.h, self.E, T)
        self.assertIn("72 m climb", legs); self.assertIn("walking + 7 for the climb", legs)


@unittest.skipUnless(os.path.exists(heights.ZIP), "OS Terrain 50 not downloaded")
class Heights(unittest.TestCase):
    def test_known_places(self):
        self.assertAlmostEqual(heights.height(50.90076, -0.10515), 231, delta=10)   # Ditchling Beacon car park (summit 248 m)
        self.assertAlmostEqual(heights.height(50.87154, -0.10224), 81, delta=10)    # Stanmer village

    def test_ditchling_climb_back_to_the_beacon(self):
        # Stanmer (81 m) to the Beacon car park (231 m) is at least 150 m of climb on any line
        prof = [(0, heights.height(50.87154, -0.10224)), (1, heights.height(50.90076, -0.10515))]
        self.assertGreaterEqual(heights.climb_from_heights([h for _, h in prof]), 140)


if __name__ == "__main__":
    unittest.main()
