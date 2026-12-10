"""Checkpoint briefing: boilerplate templates filled with a hike's values.

Uses the worked example (examples/ditchling-stanmer.yaml): a circular route whose start and
finish share a car park, a place visited twice (CP1/CP3) and two crossing marshals.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import staffing  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


def example():
    h = yaml.safe_load(open(EXAMPLE)); E = B.merged(h, B.load_settings())
    return h, E, B.timings(h, E), B.marshal_timings(h, E)


class Render(unittest.TestCase):
    def test_if_unless_and_values(self):
        t = "{{#if a}}A{{/if}}{{#unless a}}not A{{/unless}} {{b}}\n{{#if c}}gone{{/if}}\nend"
        self.assertEqual(briefing.render(t, dict(a=True, b="x", c=False)), "A x\nend")

    def test_unknown_value_is_an_error(self):
        with self.assertRaises(KeyError): briefing.render("{{nope}}", {})

    def test_missing_value_prints_a_blank_line(self):
        self.assertEqual(briefing.render("w3w: {{w}}", dict(w=None)), "w3w: " + briefing.BLANK)

    def test_list_in_a_table_cell_stays_in_the_cell(self):
        out = briefing.render("| **Hazards** | {{h}} |", dict(h=["a", "b"]))
        self.assertEqual(out.count("\n"), 0)
        self.assertIn("• a" + briefing.BR + "• b", out)


class Sections(unittest.TestCase):
    def setUp(self):
        self.h, self.E, self.T, self.MT = example()
        self.S = briefing.sections(self.h, self.E, self.T, self.MT, {})
        self.page = {ctx.get("label") or ctx.get("id"): ctx for _, ctx in self.S[1:]}

    def test_one_page_per_staffed_place_and_marshal(self):
        self.assertEqual(list(self.page), ["START", "CP1 / CP3", "CP2", "CP4", "FINISH", "M1", "M2"])
        self.assertEqual(self.S[0][0], "checkpoint-briefing.md")

    def test_finish_in_the_start_car_park_does_not_inherit_the_start_crossing(self):
        self.assertTrue(any("Ditchling Road" in x for x in self.page["START"]["ra_hazards"]))
        self.assertFalse(any("Traffic" in x for x in self.page["FINISH"]["ra_hazards"]))

    def test_place_visited_twice_gives_both_grid_refs_as_on_the_signs(self):
        give = self.page["CP1 / CP3"]["give"]
        signs = {s["at"]: s for s in B.sign_list(self.h)}
        self.assertEqual(len(give), 2)
        self.assertIn(signs["CP1"]["grid_ref"], give[0]); self.assertIn("1st visit", give[0])
        self.assertIn(signs["CP3"]["grid_ref"], give[1]); self.assertIn("2nd visit", give[1])

    def test_times_match_the_staffing_sheet(self):
        roles = {r["ID"]: r for r in staffing.roles(self.h, self.E, self.T, self.MT, B.hm)}
        for label, rid in (("START", "BOOK"), ("CP1 / CP3", "CP1/CP3"), ("FINISH", "FIN"), ("M2", "M2")):
            self.assertEqual((self.page[label]["open"], self.page[label]["close"]),
                             (roles[rid]["In place by"], roles[rid]["Until"]))

    def test_role_flags(self):
        self.assertTrue(self.page["START"]["start"]); self.assertTrue(self.page["FINISH"]["finish"])
        self.assertTrue(self.page["CP4"]["last_cp"]); self.assertFalse(self.page["CP2"]["last_cp"])
        self.assertTrue(self.page["CP2"]["toilets"]); self.assertTrue(self.page["CP1 / CP3"]["foot_only"])

    def test_every_template_renders(self):
        for name, ctx in self.S:
            briefing.render(briefing.load(name), ctx)

    @unittest.skipUnless(shutil.which("soffice") and shutil.which("pdfunite"), "needs LibreOffice and poppler")
    def test_pdf_has_one_page_per_section(self):
        with tempfile.TemporaryDirectory() as d:
            n, want, fs = briefing.build(self.h, self.E, self.T, self.MT, {}, None, os.path.join(d, "out.pdf"), d)
            self.assertEqual((n, want), (8, 8))


if __name__ == "__main__":
    unittest.main()
