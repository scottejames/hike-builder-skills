"""OS Explorer sheets: looked up from the route, never typed in.

Needs the osgb package (python3 -m pip install --user osgb) for its sheet index.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, sys, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import os_sheets  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")
BRIGHTON = (50.8197, -0.1366)        # Brighton pier: OL11 (the index also holds it as the old 122)
ARUNDEL = (50.8540, -0.5530)         # OL10 (old 121)
HAYWARDS_HEATH = (51.0050, -0.1000)  # 135 only


class Sheets(unittest.TestCase):
    def test_current_ol_number_not_the_old_one(self):
        self.assertEqual(os_sheets.sheets([BRIGHTON]), [("OL11", "Brighton & Hove")])
        self.assertEqual(os_sheets.sheets([ARUNDEL]), [("OL10", "Arundel & Pulborough")])

    def test_a_route_crossing_a_sheet_edge_needs_both_sheets(self):
        got = [n for n, _ in os_sheets.sheets([BRIGHTON, HAYWARDS_HEATH])]
        self.assertEqual(sorted(got), ["135", "OL11"])
        self.assertEqual(os_sheets.text([("OL11", "Brighton & Hove"), ("135", "Ashdown Forest")]),
                         "OS Explorer OL11 Brighton & Hove and OS Explorer 135 Ashdown Forest")

    def test_fewest_sheets_when_one_covers_everything(self):
        self.assertEqual(len(os_sheets.sheets([BRIGHTON, (50.87, -0.05), (50.90, -0.10)])), 1)

    def test_nowhere_in_the_index_says_so_rather_than_guessing(self):
        self.assertEqual(os_sheets.sheets([(48.8566, 2.3522)]), [])   # Paris
        self.assertEqual(os_sheets.text([]), "the OS Explorer map for the area")

    def test_the_example_hike_is_on_ol11(self):
        with open(EXAMPLE) as f: h = yaml.safe_load(f)
        self.assertNotIn("map", h["hike"])
        self.assertEqual(os_sheets.text(os_sheets.for_hike(h)), "OS Explorer OL11 Brighton & Hove")

    def test_a_typed_in_map_is_never_printed(self):
        with open(EXAMPLE) as f: h = yaml.safe_load(f)
        h["hike"]["map"] = "OS Explorer 999 Nowhere Special"
        E = B.merged(h, B.load_settings())
        self.assertNotIn("Nowhere Special", B.summary_line(h, E) + B.team_card(h, E))


if __name__ == "__main__":
    unittest.main()
