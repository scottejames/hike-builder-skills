"""Kit list: one boilerplate list for every hike, with only the map sheet filled in.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import kit_list  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class KitList(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE) as f: self.h = yaml.safe_load(f)

    MAP = "OS Explorer OL11 Brighton & Hove"

    def text(self, h, maps=MAP):
        return briefing.render(briefing.load("kit-list.md"), kit_list.ctx(h, maps))

    def test_only_the_map_and_name_change_between_hikes(self):
        other = yaml.safe_load(yaml.safe_dump(self.h)); other["hike"]["name"] = "Another hike"
        a = self.text(self.h).replace(self.MAP, "MAP").replace(self.h["hike"]["name"], "NAME")
        b = self.text(other, "OS Explorer OL10 Arundel & Pulborough").replace("OS Explorer OL10 Arundel & Pulborough", "MAP").replace("Another hike", "NAME")
        self.assertEqual(a, b)

    def test_covers_what_the_risk_assessment_promises(self):
        t = self.text(self.h).lower()
        for item in ("hi-vis", "2 survival bags", "first aid kit", "waterproof", "spare warm layer", "water", "emergency number"):
            self.assertIn(item, t)

    def test_a_per_hike_kit_list_is_ignored_with_a_warning(self):
        self.h["kit"] = ["Something only this hike lists"]
        err, warn = kit_list.check(self.h, self.MAP)
        self.assertEqual(err, []); self.assertTrue(any("kit:" in w for w in warn))
        card = B.team_card(self.h, B.merged(self.h, B.load_settings()))
        self.assertNotIn("Something only this hike lists", card)

    def test_the_kit_list_is_the_only_kit_list(self):
        E = B.merged(self.h, B.load_settings()); E["teams"]["count"] = 8
        T = B.timings(self.h, E)
        for doc in (B.team_card(self.h, E), B.page_safety(self.h, E, T)):
            self.assertNotIn("survival bags", doc); self.assertNotIn("Kit list", doc)

    def test_pdf_is_one_page(self):
        tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, tmp)
        n, _, _ = kit_list.build(self.h, self.MAP, os.path.join(tmp, "kit.pdf"), tmp)
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()
