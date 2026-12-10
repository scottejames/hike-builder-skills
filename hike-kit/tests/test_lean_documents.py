"""Each document carries only what its reader needs; every fact has one home and others point to it.
Kit: the kit list. Emergency care: the leader-in-charge pack. The team card: the team's log and the
emergency number.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import joining  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


class Lean(unittest.TestCase):
    def setUp(self):
        self.h = yaml.safe_load(open(EXAMPLE)); self.h["teams"]["count"] = 8
        self.E = B.merged(self.h, B.load_settings()); self.E["os_maps"] = "OS Explorer OL11 Brighton & Hove"
        self.T = B.timings(self.h, self.E)

    def test_team_card_is_the_log_and_the_emergency_number(self):
        card = B.team_card(self.h, self.E, "07700 900999")
        for gone in ("Kit", "Stay safe", "Your leader's phone", "Hike points: 20 for each leg"):
            self.assertNotIn(gone, card)
        for kept in ("Team number", "Team members", "Your log", "Call 999", "07700 900999"):
            self.assertIn(kept, card)

    def test_leader_pack_page_4_is_safety_notes_and_opening_times(self):
        p4 = B.page_safety(self.h, self.E, self.T)
        for gone in ("Kit list", "<h2>Emergency", "A&amp;E", "Checkpoint log", "Home contact"):
            self.assertNotIn(gone, p4)
        self.assertIn("Safety notes", p4); self.assertIn("Checkpoint opening times", p4)

    def test_joining_instructions_point_to_the_kit_list(self):
        hd = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, hd)
        p = briefing.render(briefing.load("joining-instructions.md"), joining.ctx(self.h, hd, self.E, self.T))
        self.assertIn("ditchling-stanmer_kit_list.pdf", p)
        self.assertNotIn("survival bags", p); self.assertNotIn("Toilets", p)

    def test_old_team_card_safety_list_is_flagged(self):
        self.assertEqual(B.retired_fields(self.h), [])
        self.h["team_card"] = {"safety": ["Cross together"]}
        self.assertTrue(any("team_card.safety" in w for w in B.retired_fields(self.h)))


if __name__ == "__main__":
    unittest.main()
