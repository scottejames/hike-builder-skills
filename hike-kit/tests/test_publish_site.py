"""Leaders' website: each hike page links the walk-to signs and checkpoint briefing when they have been built.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import publish_site  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class SignsOnSite(unittest.TestCase):
    def built(self, d, files):
        for f in files: open(os.path.join(d, f), "w").close()
        return publish_site.outputs(d, "ditchling-stanmer")

    def test_signs_pdf_is_collected_and_linked(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf", "ditchling-stanmer_signs.pdf"])
            self.assertEqual(have.get("signs"), "ditchling-stanmer_signs.pdf")
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            self.assertIn('<a href="ditchling-stanmer_signs.pdf">Walk-to signs (PDF)</a>', page)

    def test_briefing_pdf_is_collected_and_linked(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf", "ditchling-stanmer_checkpoint_briefing.pdf"])
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            self.assertIn('<a href="ditchling-stanmer_checkpoint_briefing.pdf">Checkpoint briefing (PDF)</a>', page)

    def test_lic_pack_pdf_is_collected_and_linked(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf", "ditchling-stanmer_lic_pack.pdf"])
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            self.assertIn('<a href="ditchling-stanmer_lic_pack.pdf">Leader-in-charge pack (PDF)</a>', page)

    def test_kit_list_pdf_is_collected_and_linked_and_prewalk_never_is(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf", "ditchling-stanmer_kit_list.pdf",
                                  "ditchling-stanmer_prewalk.pdf", "ditchling-stanmer_prewalk.md"])
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            self.assertIn('<a href="ditchling-stanmer_kit_list.pdf">Kit list (PDF)</a>', page)
            self.assertNotIn("prewalk", page); self.assertNotIn("prewalk", " ".join(have.values()))

    def test_joining_instructions_and_scoring_pdfs_are_linked(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf", "ditchling-stanmer_joining_instructions.pdf",
                                  "ditchling-stanmer_score_sheets.pdf", "ditchling-stanmer_master_points.pdf"])
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            for f, t in (("joining_instructions", "Joining instructions"), ("score_sheets", "Score sheets"), ("master_points", "Master points")):
                self.assertIn(f'<a href="ditchling-stanmer_{f}.pdf">{t} (PDF)</a>', page)

    def test_no_link_when_signs_not_built(self):
        with tempfile.TemporaryDirectory() as d:
            have = self.built(d, ["ditchling-stanmer_leader_pack.pdf"])
            page = publish_site.hike_page(yaml.safe_load(open(EXAMPLE)), "ditchling-stanmer", have, d)
            self.assertNotIn("_signs.pdf", page)


if __name__ == "__main__":
    unittest.main()
