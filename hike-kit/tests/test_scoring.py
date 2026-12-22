"""Scoring and the joining instructions.

Uses the worked example (examples/ditchling-stanmer.yaml): 5 legs, CP1/CP3 a place visited twice.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, shutil, sys, tempfile, unittest
import yaml

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import joining  # noqa: E402
import scoring  # noqa: E402

EXAMPLE = os.path.join(TOOLS, "..", "examples", "ditchling-stanmer.yaml")


def example(on=True):
    h = yaml.safe_load(open(EXAMPLE)); h["checkpoint_challenges"] = on; h["teams"]["count"] = 8
    E = B.merged(h, B.load_settings())
    return h, E, B.timings(h, E)


class Points(unittest.TestCase):
    def test_hike_points(self):
        allowed = 34
        self.assertEqual([scoring.hike_points(t, allowed) for t in (20, 34, 35, 40, 53, 54, 90)], [20, 20, 19, 14, 1, 0, 0])

    def test_available_is_worked_out(self):
        h, _, _ = example()
        self.assertEqual(scoring.available(h), (100, 60, 160))      # 5 legs, challenges at CP1, CP2, CP4
        self.assertEqual(scoring.available(example(on=False)[0]), (100, 0, 100))

    def test_ties_share_a_position(self):
        self.assertEqual(scoring.positions([150, 160, 150, 120]), [2, 1, 2, 4])


class Sheets(unittest.TestCase):
    def setUp(self):
        self.h, self.E, self.T = example()
        self.S = scoring.sections(self.h, self.E, self.T)
        self.P = {v.get("label"): briefing.render(briefing.load(t), v) for t, v in self.S if t == "score-sheet.md"}

    def test_one_sheet_per_checkpoint_after_the_start(self):
        self.assertEqual(list(self.P), ["CP1", "CP2", "CP3", "CP4", "FINISH"])

    def test_time_allowed_is_the_leader_pack_leg_time(self):
        cp2 = next(r for r in self.T if r["id"] == "CP2")
        self.assertIn(f"time allowed 0:{cp2['leg_min']:02d}**", self.P["CP2"])
        self.assertIn("departure from CP1", self.P["CP2"])

    def test_ready_reckoner_runs_beside_the_teams(self):
        t = scoring.sheet_table(self.h, 39, False).splitlines()
        self.assertEqual(t[2], "| 0:39 or less | 20 | 1 | | | | |")
        self.assertEqual(t[3], "| 0:40 | 19 | 2 | | | | |")
        self.assertEqual(t[21].split("|")[1:4], [" 0:58 ", " 1 ", "  "])   # 20 rows for the reckoner; teams 1-8 only
        self.assertEqual(len(t), 22)
        self.assertIn("0:59 or more scores 0", briefing.render(briefing.load("score-sheet.md"),
                      dict(self.S[0][1], zero_after=scoring._hmm(59))))

    def test_challenge_column_only_where_a_challenge_runs(self):
        self.assertIn("Challenge points", self.P["CP1"])
        self.assertNotIn("Challenge points", self.P["CP3"]); self.assertIn("No challenge on this visit", self.P["CP3"])
        self.assertNotIn("Challenge points", self.P["FINISH"]); self.assertIn("Finish: no challenge", self.P["FINISH"])

    def test_more_teams_than_reckoner_rows(self):
        self.h["teams"]["count"] = 22
        t = scoring.sheet_table(self.h, 39, True).splitlines()
        self.assertEqual(len(t), 24); self.assertEqual(t[-1], "|  |  | 22 | | | | | |")

    def test_master_points(self):
        t, v = self.S[-1]; m = briefing.render(briefing.load(t), v)
        self.assertEqual(t, "master-points.md")
        self.assertIn("20 for each of the 5 legs = **100**", m)
        self.assertIn("3 challenges (CP1, CP2, CP4) = **60**", m)
        self.assertIn("**Available** | **160**", m)


class TeamCard(unittest.TestCase):
    def test_points_columns_and_team_number(self):
        h, E, _ = example()
        card = B.team_card(h, E)
        for k in ("Team number", "Hike points", "Challenge points", "Totals"): self.assertIn(k, card)

    def test_no_challenge_box_on_a_second_visit(self):
        h, E, _ = example()
        rows = [r for r in B.team_card(h, E).split("<tr>") if r.startswith('<td height="30"><b>')]
        cells = lambda r: r.count("<td></td>")
        self.assertEqual(cells(rows[2]), cells(rows[0]) - 1)   # row 3 (CP3) has a dash in place of the challenge box


class Joining(unittest.TestCase):
    def setUp(self):
        self.hd = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.hd)

    def page(self, h, E, T):
        return briefing.render(briefing.load("joining-instructions.md"), joining.ctx(h, self.hd, E, T))

    def test_times_without_a_start_time(self):
        h, E, T = example(); E["teams"]["first_start"] = None; E["os_maps"] = "OS Explorer OL11 Brighton & Hove"
        p = self.page(h, E, T)
        self.assertIn(f"First team about {joining.after(T[-1]['earliest'])}", p)
        self.assertIn("Times are still to be confirmed", p)
        self.assertIn("9.4 km (5.9 miles)", p)

    def test_clock_times_with_a_start_time(self):
        h, E, T = example(); E["teams"]["first_start"] = "09:30"; E["os_maps"] = "OS Explorer OL11 Brighton & Hove"
        p = self.page(h, E, T)
        self.assertIn(f"First team about {B.hm(T[-1]['earliest'], '09:30')}", p)
        self.assertIn(f"by {B.hm(T[-1]['latest'], '09:30')} at the latest if teams are slow", p)
        self.assertNotIn("Times are still to be confirmed", p)

    def test_expected_finish_is_the_last_team_at_the_planned_pace(self):
        # The latest finish is a worst case (slowest pace, longest stops); parents also see the expected time:
        # the last team's start plus the planned time (leader pack Plan column).
        h, E, T = example(); E["teams"]["first_start"] = "09:30"; E["os_maps"] = "x"
        n, iv = E["teams"]["count"], E["teams"]["start_interval_min"]
        expected = (n - 1) * iv + T[-1]["planned"]
        self.assertTrue(T[-1]["earliest"] < expected < T[-1]["latest"])
        self.assertEqual(joining.ctx(h, self.hd, E, T)["expected_finish"], B.hm(expected, "09:30"))
        self.assertIn(f"last team expected about {B.hm(expected, '09:30')}, and by {B.hm(T[-1]['latest'], '09:30')} "
                      "at the latest if teams are slow", self.page(h, E, T))

    def test_no_expected_finish_without_a_team_count(self):
        h, E, T = example(); E["teams"]["count"] = None; T = B.timings(h, E); E["os_maps"] = "x"
        p = self.page(h, E, T)
        self.assertNotIn("expected about", p)
        self.assertIn("last team by about to be confirmed", p)

    def test_difficulty_and_theme_only_when_set(self):
        h, E, T = example(); E["os_maps"] = "x"
        self.assertNotIn("Map reading", self.page(h, E, T))
        h["event"] = {"difficulty": "moderate", "challenge_theme": "Survival"}
        p = self.page(h, E, T)
        self.assertIn("**Map reading:** moderate.", p); self.assertIn("Theme: Survival.", p)


if __name__ == "__main__":
    unittest.main()
