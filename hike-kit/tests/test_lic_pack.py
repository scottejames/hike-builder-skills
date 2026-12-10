"""Leader-in-charge pack, support roles on the staffing sheet, and the emergency number.

Uses the worked example (examples/ditchling-stanmer.yaml) in a temporary hike folder.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import lic_pack  # noqa: E402
import staffing  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class Pack(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE) as f: self.h = yaml.safe_load(f)
        self.E = B.merged(self.h, B.load_settings()); self.T = B.timings(self.h, self.E); self.MT = B.marshal_timings(self.h, self.E)
        self.hd = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.hd)
        staffing.write(self.h, self.hd, self.E, self.T, self.MT, B.hm)
        self.sheet = staffing.path(self.hd, "ditchling-stanmer")

    def fill(self, rid, name, mobile):
        lines = open(self.sheet).read().split("\n")
        lines = [("|".join(l.split("|")[:7] + [f" {name} ", f" {mobile} "] + l.split("|")[9:]) if l.startswith(f"| {rid} |") else l)
                 for l in lines]
        open(self.sheet, "w").write("\n".join(lines))

    def test_support_roles_are_on_the_sheet_and_emg_is_not_a_person(self):
        ids = [r["ID"] for r in staffing.roles(self.h, self.E, self.T, self.MT, B.hm)]
        for rid in ("LIC", "EMG", "ITC", "LFA", "SR1", "SR2"): self.assertIn(rid, ids)
        rows = staffing.roles(self.h, self.E, self.T, self.MT, B.hm)
        self.assertEqual(staffing.people(rows), len(rows) - 1)

    def test_emergency_number_prefers_the_emergency_phone_then_the_leader_in_charge(self):
        self.assertEqual(staffing.emergency_number(self.hd, "ditchling-stanmer"), "")
        self.fill("LIC", "Alex", "07700 900001")
        self.assertEqual(staffing.emergency_number(self.hd, "ditchling-stanmer"), "07700 900001")
        self.fill("EMG", "Alex", "07700 900999")
        self.assertEqual(staffing.emergency_number(self.hd, "ditchling-stanmer"), "07700 900999")

    def test_names_typed_in_survive_a_rebuild(self):
        self.fill("SR1", "Sam", "07700 900123")
        staffing.write(self.h, self.hd, self.E, self.T, self.MT, B.hm)
        self.assertEqual(staffing.contact(self.hd, "ditchling-stanmer", "SR1"), ("Sam", "07700 900123"))

    def test_team_card_prints_the_emergency_number(self):
        self.assertIn("07700 900999", B.team_card(self.h, self.E, "07700 900999"))
        self.assertIn("Emergency number", B.team_card(self.h, self.E))

    def test_contacts_page_lists_every_role_on_the_sheet(self):
        self.fill("ITC", "Jo", "07700 900555")
        S = dict(lic_pack.sections(self.h, self.hd, self.E, self.T, self.MT))
        table = S["lic-contacts.md"]["contacts"]
        for r in staffing.roles(self.h, self.E, self.T, self.MT, B.hm): self.assertIn(f"**{r['ID']}**", table)
        self.assertIn("| Jo | 07700 900555 |", table)
        self.assertEqual(S["lic-safety-plan.md"]["itc"], "Jo, 07700 900555")

    def test_pickup_points_are_places_a_vehicle_can_reach_once_each(self):
        p = dict(lic_pack.sections(self.h, self.hd, self.E, self.T, self.MT))["lic-safety-plan.md"]["pickup"]
        self.assertEqual([x.split()[0] for x in p], ["START", "CP2", "CP4"])   # FINISH is the START car park; CP1/CP3 on foot only

    def test_every_template_renders(self):
        for name, ctx in lic_pack.sections(self.h, self.hd, self.E, self.T, self.MT):
            briefing.to_html(briefing.render(briefing.load(name), ctx))

    def test_dash_lengths_set_column_widths(self):
        html = briefing.to_html("| a | b |\n|-|---|\n| x | |")
        self.assertIn('width="25%"', html); self.assertIn('width="75%"', html)
        self.assertIn('height="30"', html)                       # an empty cell is a box to write in

    @unittest.skipUnless(shutil.which("soffice") and shutil.which("pdfunite"), "needs LibreOffice and poppler")
    def test_pdf_has_three_pages(self):
        n, want, fs = lic_pack.build(self.h, self.hd, self.E, self.T, self.MT, os.path.join(self.hd, "out.pdf"), self.hd)
        self.assertEqual((n, want), (3, 3))

    def test_no_scouts_procedure_is_copied(self):
        """Procedures are the Scouts' own (Purple Card, Yellow Card, reporting): the documents link to them
        and carry only this event's people, places and numbers."""
        import glob
        here = os.path.dirname(os.path.abspath(__file__))
        text = " ".join(open(p).read() for p in glob.glob(os.path.join(here, "..", "..", "boilerplate", "*.md")))
        text += B.page_safety(self.h, self.E, self.T)
        for copied in ("call 999 first", "Never be alone with one young person", "ask for the police",
                       "Send searchers in pairs", "Purple Card contact", "report it as Scouts rules require"):
            self.assertNotIn(copied, text)
        self.assertIn("scouts.org.uk/emergencies", text)


if __name__ == "__main__":
    unittest.main()
