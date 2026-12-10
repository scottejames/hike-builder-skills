"""Pre-walk sheet: what is listed, what is left out, and answers kept across rebuilds.

Uses the worked example (examples/ditchling-stanmer.yaml) in a temporary hike folder.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import prewalk  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


def ids(p):
    return [prewalk._cells(l)[0] for l in open(p).read().splitlines()
            if l.startswith("| ") and prewalk._cells(l)[0] != "ID" and not l.startswith("|---")]


class Sheet(unittest.TestCase):
    def setUp(self):
        with open(EXAMPLE) as f: self.h = yaml.safe_load(f)
        self.h["hike"]["date"] = None; self.h["teams"]["first_start"] = None
        self.h.setdefault("risk_assessment", {})["prewalk_date"] = None
        self.hd = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.hd)
        self.p = prewalk.path(self.hd, "ditchling-stanmer")

    def answer(self, rid, text, col=-1):
        L = open(self.p).read().split("\n")
        for k, l in enumerate(L):
            if l.startswith(f"| {rid} |"):
                c = prewalk._cells(l); c[col] = text; L[k] = "| " + " | ".join(c) + " |"
        open(self.p, "w").write("\n".join(L))

    def test_sentences_pick_only_the_pre_walk_sentence(self):
        s = prewalk.sentences("Car park on site. Parking spaces: check on the pre-walk. Toilets nearby.")
        self.assertEqual(s, ["Parking spaces: check on the pre-walk."])

    def test_a_bare_check_keeps_the_sentence_before_it(self):
        s = prewalk.sentences("**Flooding:** paths flood in winter. Check on the pre-walk.")
        self.assertEqual(s, ["**Flooding:** paths flood in winter. Check on the pre-walk."])

    def test_every_pre_walk_note_is_listed_once(self):
        self.h["checkpoints"][1]["access"] = "Verge parking; where it's safe, check on the pre-walk."
        self.h["checkpoints"][3]["access"] = "Verge parking; where it's safe, check on the pre-walk."   # same words again
        self.h["legs"][0]["directions"][1]["text"] += " Gate may be locked (check on the pre-walk)."
        self.h["marshals"][0]["access"] = "Parking not known."
        rows = prewalk.checks(self.h)
        got = [r[0] for r in rows]
        self.assertEqual(got, ["CP1.access", "M1.access", "leg1.T1"])

    def test_risk_assessment_and_leader_notes_are_not_repeated(self):
        self.h["leader_notes"][0]["points"].append("Check on the pre-walk.")
        self.assertNotIn("Moon's Bottom valley", " ".join(r[2] for r in prewalk.checks(self.h)))
        self.assertFalse(any("leader" in r[0] for r in prewalk.checks(self.h)))

    def test_must_answer_rows_go_once_hike_yaml_has_them(self):
        prewalk.write(self.h, self.hd)
        self.assertIn("date", ids(self.p))
        self.h["hike"]["date"] = "2027-03-13"; self.h["risk_assessment"]["assessor"] = "A Leader"
        prewalk.write(self.h, self.hd)
        self.assertNotIn("date", ids(self.p)); self.assertNotIn("ra_assessor", ids(self.p))
        self.assertIn("first_start", ids(self.p))

    def test_shared_and_same_grid_places_are_one_row_and_go_once_site_ra_is_set(self):
        got = [p[0] for p in prewalk.places(self.h)]
        self.assertIn("site.START/FINISH", got); self.assertIn("site.CP1/CP3", got)
        self.assertNotIn("site.CP3", got)
        next(c for c in self.h["checkpoints"] if c["id"] == "CP3")["site_ra"] = {"description": "track crossing"}
        self.assertNotIn("site.CP1/CP3", [p[0] for p in prewalk.places(self.h)])

    def test_answers_are_kept_on_rebuild_and_orphans_are_not_lost(self):
        prewalk.write(self.h, self.hd)
        self.answer("first_start", "09:30")
        self.answer("site.CP2", "none at the church", col=2)
        self.answer("interval", "15")
        p, n, done = prewalk.write(self.h, self.hd)
        txt = open(p).read()
        self.assertIn("| first_start | First team starts at (e.g. 09:30) | 09:30 |", txt)
        self.assertIn("| site.CP2 | CP2 Stanmer village (toilets) | none at the church |", txt)
        self.assertIn("| interval | Minutes between team starts | 10 | 15 |", txt)
        self.assertEqual(done, 2)
        self.h["teams"]["first_start"] = "09:30"   # now in hike.yaml: the row goes, the answer is kept below
        txt = open(prewalk.write(self.h, self.hd)[0]).read()
        self.assertIn("## Earlier answers", txt); self.assertIn("- **first_start** Answer: 09:30", txt)
        txt = open(prewalk.write(self.h, self.hd)[0]).read()
        self.assertEqual(txt.count("**first_start**"), 1)

    def test_notes_are_kept(self):
        prewalk.write(self.h, self.hd)
        open(self.p, "a").write("\nGate at CP4 now has a padlock.\n")
        self.assertIn("Gate at CP4 now has a padlock.", open(prewalk.write(self.h, self.hd)[0]).read())

    def test_people_line_points_to_the_staffing_sheet(self):
        txt = open(prewalk.write(self.h, self.hd, 15, 3)[0]).read()
        self.assertIn("**People:** 15 needed, 3 named so far", txt)
        self.assertIn("ditchling-stanmer_staffing.md", txt)


if __name__ == "__main__":
    unittest.main()
