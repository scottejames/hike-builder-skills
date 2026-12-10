"""Router access rules: walkers may use a way when the tags say they may.

A farm track that is a public footpath is often tagged access=no (no vehicles)
with foot=yes; short flights of steps join many footpaths. Both must stay in the
graph, or the router reports "No path" between parts of the network.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import plan_route  # noqa: E402


class Access(unittest.TestCase):
    def test_public_footpath_track_closed_to_vehicles_is_walkable(self):
        t = {"highway": "track", "designation": "public_footpath", "access": "no", "foot": "yes"}
        self.assertEqual(plan_route.cls(t), "footpath")

    def test_foot_yes_overrides_access_private(self):
        self.assertEqual(plan_route.cls({"highway": "track", "access": "private", "foot": "yes"}), "path")

    def test_steps_are_walkable(self):
        self.assertEqual(plan_route.cls({"highway": "steps"}), "path")
        self.assertEqual(plan_route.cls({"highway": "steps", "designation": "public_footpath"}), "footpath")

    def test_private_and_foot_no_stay_excluded(self):
        self.assertIsNone(plan_route.cls({"highway": "track", "access": "private"}))
        self.assertIsNone(plan_route.cls({"highway": "path", "access": "no"}))
        self.assertIsNone(plan_route.cls({"highway": "footway", "designation": "public_footpath", "foot": "no"}))


if __name__ == "__main__":
    unittest.main()
