#!/usr/bin/env python3
"""Joining instructions: one page for parents and young people, from boilerplate/joining-instructions.md.

Usage (build_docs.py runs it; this is for a quick look):
  joining.py HIKE_DIR        writes <slug>_joining_instructions.pdf

Every value comes from the hike or from the same code as the other documents: start and finish
grid refs and what3words, team start times and finish times (the leader pack's timings: the first
team's earliest arrival, the last team's expected arrival at the planned pace and its latest,
worst-case arrival at the finish), distance, climb, OS map
sheets (os_sheets.py), a pointer to the kit list, and the emergency phone and leader in charge from the
staffing sheet. Without a first start time, times are given as time after the first team starts.
Map-reading difficulty and challenge theme print only when set (event.difficulty,
event.challenge_theme; both are on the pre-walk sheet's Defaults).
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import staffing  # noqa: E402

KM_PER_MILE = 1.609344

def after(mins):
    """'2 h 46 min after the first team starts'."""
    h, m = divmod(int(mins), 60)
    return (f"{h} h {m} min" if h else f"{m} min") + " after the first team starts"

def ctx(h, hd, E, T):
    H = h["hike"]; slug = H["slug"]; cps = h["checkpoints"]; s, f = cps[0], cps[-1]
    teams = E["teams"] or {}; start = teams.get("first_start"); fin = T[-1]
    when = (lambda m: B.hm(m, start)) if start else after
    import os_sheets
    maps = E.get("os_maps") or os_sheets.text(os_sheets.for_hike(h, hd))
    ev = h.get("event") or {}
    return dict(hike_name=H["name"], date=str(H["date"]) if H.get("date") else "", section=H.get("section") or "",
                start_name=B.short(s), start_grid=s["grid_ref"], start_w3w=s.get("w3w"),
                finish_name=B.short(f), finish_grid=f["grid_ref"], finish_w3w=f.get("w3w"),
                same_place=s["grid_ref"] == f["grid_ref"],
                first_start=start or "Time to be confirmed", interval=teams.get("start_interval_min"),
                times_set=bool(start),
                earliest_finish=when(fin["earliest"]),
                latest_finish=when(fin["latest"]) if "latest" in fin else "to be confirmed (it depends on the number of teams)",
                # worst case above; expected = the last team at the planned pace (leader pack Plan column)
                expected_finish=when((teams["count"] - 1) * (teams.get("start_interval_min") or 0) + fin["planned"])
                                if teams.get("count") else "",
                distance_km=f"{f['km']:.1f}", distance_miles=f"{f['km'] / KM_PER_MILE:.1f}",
                climb_m=sum((E.get("climb_m") or {}).values()), maps=maps, to_finish=fin["leg_min"],
                challenges=bool(B.challenge_cps(h)), challenge_theme=ev.get("challenge_theme") or "",
                difficulty=ev.get("difficulty") or "",
                kit_pdf=f"{slug}_kit_list.pdf",
                lic=staffing.contact(hd, slug, "LIC")[0], emergency=staffing.emergency_number(hd, slug))

def check(h, hd, E, T):
    err, warn = [], []
    try:
        briefing.render(briefing.load("joining-instructions.md"), ctx(h, hd, E, T))
    except KeyError as e:
        err.append(f"boilerplate: joining-instructions.md uses {{{{{e.args[0]}}}}}, which the build doesn't supply")
    except FileNotFoundError as e:
        err.append(f"boilerplate: missing {e.filename}")
    if not (E["teams"] or {}).get("first_start"):
        warn.append("joining instructions: no teams.first_start, so times are given as time after the first start")
    return err, warn

def build(h, hd, E, T, out_pdf, tmp):
    body = briefing.to_html(briefing.render(briefing.load("joining-instructions.md"), ctx(h, hd, E, T)))
    return briefing.build_pages(f"Joining instructions: {h['hike']['name']}", [body], out_pdf, tmp, prefix="join",
                                sizes=(11, 10.5, 10.0, 9.4, 9.0))

def main():
    import tempfile, shutil, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    E = B.add_climb_from_gpx(h, hd, B.merged(h, B.load_settings())); T = B.timings(h, E)
    tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        out = os.path.join(hd, f"{h['hike']['slug']}_joining_instructions.pdf")
        print("wrote", out, build(h, hd, E, T, out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
