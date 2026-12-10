#!/usr/bin/env python3
"""Scoring: a score sheet for each checkpoint and the finish, and the master points sheet.

Usage (build_docs.py runs it; this is for a quick look):
  scoring.py HIKE_DIR        writes <slug>_score_sheets.pdf and <slug>_master_points.pdf

How teams are scored:
  Hike points       every leg: 20 if the time taken is no more than the time allowed, less 1 for each
                    whole minute over, never below 0. Time taken = time in at this checkpoint - time out
                    at the one before, so time stopped at checkpoints doesn't count. Time allowed = the
                    leader pack's leg time (walking at the planning pace + 1 min per 10 m of climb).
  Challenge points  0-20 at each challenge checkpoint (build_docs.challenge_cps: not the start, the
                    finish or the second visit to a place visited twice).
  Available points  20 x legs + 20 x challenge checkpoints, worked out here, never typed in.
  Position          highest total first; equal totals share a position.

The wording is in <repo>/boilerplate/score-sheet.md and master-points.md.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402

MAX = 20          # points for a leg walked within the time allowed, and for a perfect challenge
SLOTS = 20        # team rows on a score sheet when teams.count isn't set (or is smaller): one ready reckoner step each

def hike_points(taken, allowed):
    """Points for one leg: 20 within the time allowed, less 1 a whole minute over, never below 0."""
    return max(0, MAX - max(0, int(taken) - int(allowed)))

def available(h):
    """(hike points, challenge points, total) a team can score."""
    legs = len(h["checkpoints"]) - 1; ch = len(B.challenge_cps(h))
    return MAX * legs, MAX * ch, MAX * (legs + ch)

def positions(totals):
    """Positions for a list of totals, highest first; equal totals share a position (1, 2, 2, 4)."""
    return [1 + sum(1 for o in totals if o > t) for t in totals]

def _hmm(m):
    return f"{m // 60}:{m % 60:02d}"

def _team_rows(h, cols):
    n = (h.get("teams") or {}).get("count")
    nums = [str(i) for i in range(1, n + 1)] if n else [""] * SLOTS
    return [f"| {x} |" + " |" * (cols - 1) for x in nums]

def sheet_table(h, allowed, challenge):
    """One table: a ready reckoner (time taken from the time allowed, a minute a row, beside 20 points
    down to 1) in the first two columns, and a team in each row. At least SLOTS rows, so the reckoner is complete."""
    n = max(SLOTS, (h.get("teams") or {}).get("count") or 0)
    head = ["Time taken", "Hike points", "Team no.", "Arrival", "Departure", "Hike points"] + (["Challenge points"] if challenge else []) + ["Signed"]
    dash = ["----", "----", "----", "-----", "-----", "-----"] + (["-----"] if challenge else []) + ["-----"]
    count = (h.get("teams") or {}).get("count")
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(dash) + "|"]
    for i in range(n):
        t, p = (_hmm(allowed + i) if i else f"{_hmm(allowed)} or less", str(MAX - i)) if i < MAX else ("", "")
        team = str(i + 1) if (count is None or i < count) else ""
        out.append(f"| {t} | {p} | {team} |" + " |" * (len(head) - 3))
    return "\n".join(out)

def master_table(h):
    head = ["Team no.", "Team name", "Hike points", "Challenge points", "Total", "Position"]
    return "\n".join(["| " + " | ".join(head) + " |", "|----|------------|-----|-----|-----|-----|"] + _team_rows(h, len(head)))

def sections(h, E, T):
    """[(template, values)]: one score sheet per checkpoint after the start (each visit to a shared
    place gets its own, as each scores a different leg), then the master points sheet."""
    H = h["hike"]; cps = h["checkpoints"]; ch = set(B.challenge_cps(h)); by = {r["id"]: r for r in T}
    base = dict(hike_name=H["name"], date=str(H["date"]) if H.get("date") else "",
                offsets=not (E["teams"] or {}).get("first_start"))
    out = []
    for a, c in zip(cps, cps[1:]):
        r = by[c["id"]]; fin = c is cps[-1]
        out.append(("score-sheet.md", dict(base, label=c["id"], name=B.short(c), **{"from": a["id"]},
            allowed=_hmm(r["leg_min"]), walk=r["walk_min"], climb=r["climb_min"], zero_after=_hmm(r["leg_min"] + MAX),
            challenge=c["id"] in ch, rest_visit=not fin and c["id"] not in ch and bool(ch), finish=fin,
            teams=sheet_table(h, r["leg_min"], c["id"] in ch))))
    hp, cp, tot = available(h)
    out.append(("master-points.md", dict(base, legs=len(cps) - 1, challenges=len(ch), challenge_list=", ".join(B.challenge_cps(h)) or "none",
                                         available=tot, hike_available=hp, challenge_available=cp, teams=master_table(h))))
    return out

def check(h, E, T):
    err, name = [], "?"
    try:
        for name, ctx in sections(h, E, T): briefing.render(briefing.load(name), ctx)
    except KeyError as e:
        err.append(f"boilerplate: {name} uses {{{{{e.args[0]}}}}}, which the build doesn't supply")
    except FileNotFoundError as e:
        err.append(f"boilerplate: missing {e.filename}")
    return err, []

def build(h, E, T, sheets_pdf, master_pdf, tmp):
    """Write both PDFs. Returns ((pages, sections, size) for the score sheets, the same for master points)."""
    S = sections(h, E, T); name = h["hike"]["name"]
    bodies = [briefing.to_html(briefing.render(briefing.load(t), ctx)) for t, ctx in S]
    a = briefing.build_pages(f"Score sheets: {name}", bodies[:-1], sheets_pdf, tmp, prefix="score")
    b = briefing.build_pages(f"Master points: {name}", bodies[-1:], master_pdf, tmp, prefix="master")
    return a, b

def main():
    import tempfile, shutil, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    E = B.add_climb_from_gpx(h, hd, B.merged(h, B.load_settings())); T = B.timings(h, E)
    tmp = tempfile.mkdtemp(prefix="hikedocs_"); slug = h["hike"]["slug"]
    try:
        out = [os.path.join(hd, f"{slug}_score_sheets.pdf"), os.path.join(hd, f"{slug}_master_points.pdf")]
        print("wrote", *out, build(h, E, T, *out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
