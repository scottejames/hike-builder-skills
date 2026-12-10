"""Front page: logo from the workspace when there is one, the event title, date and section.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml
from PIL import Image

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import cover  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class Cover(unittest.TestCase):
    def setUp(self):
        self.ws = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.ws)
        self.hd = os.path.join(self.ws, "ditchling-stanmer"); os.mkdir(self.hd)
        self.h = yaml.safe_load(open(EXAMPLE)); self.h["hike"]["date"] = None

    def test_title_defaults_to_the_hike_name_and_date_to_be_confirmed(self):
        t = [x[0] for x in cover.lines(self.h)]
        self.assertEqual(t[0], self.h["hike"]["name"]); self.assertIn("Date to be confirmed", t)

    def test_event_title_puts_the_hike_name_underneath(self):
        self.h["event"] = {"title": "Training Hike"}; self.h["hike"]["date"] = "7 March 2027"
        t = [x[0] for x in cover.lines(self.h)]
        self.assertEqual(t[:3], ["Training Hike", self.h["hike"]["name"], "7 March 2027"])

    def test_logo_only_from_the_workspace(self):
        out = os.path.join(self.hd, "c.pdf")
        self.assertEqual(cover.build(self.h, self.hd, out), (1, False))
        Image.new("RGB", (300, 100), "purple").save(os.path.join(self.ws, "logo.png"))
        self.assertEqual(cover.build(self.h, self.hd, out), (1, True))
        self.assertTrue(os.path.getsize(out) > 0)


if __name__ == "__main__":
    unittest.main()
