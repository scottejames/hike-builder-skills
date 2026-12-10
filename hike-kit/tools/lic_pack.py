#!/usr/bin/env python3
"""Leader-in-charge pack: contacts, safety information (our people, places and numbers) and a search log.

Usage (build_docs.py runs it; this is for a quick look):
  lic_pack.py HIKE_DIR        writes <slug>_lic_pack.pdf

The wording is in <repo>/boilerplate/lic-*.md (see boilerplate/README.md); this module
only supplies the hike's values. Procedures (emergencies, reporting, safeguarding) are the
Scouts' own: the pack links to them and never copies them. Names and mobiles come from the staffing sheet
(<slug>_staffing.md), so the contacts page lists exactly the roles on that sheet.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402
import briefing  # noqa: E402
import staffing  # noqa: E402

PAGES = ("lic-contacts.md", "lic-safety-plan.md", "lic-search-log.md")

def _who(rows, rid):
    r = rows.get(rid) or {}
    return ", ".join(x for x in (r.get("Name"), r.get("Mobile")) if x) or None

def contacts_table(roles, rows):
    """Markdown table of every role on the staffing sheet, in its order, with what was typed in."""
    cell = lambda v: str(v or "").replace("|", "/").replace("\n", " ")
    out = ["| Role | Name | Mobile | Where | Times |", "|----------|---------|-------|-----------|---------|"]
    for r in roles:
        typed = rows.get(r["ID"]) or {}
        role = "Emergency phone" if r["ID"] == "EMG" else r["Role"].split(":")[0]
        out.append(f"| **{r['ID']}** {cell(role)} | {cell(typed.get('Name'))} | {cell(typed.get('Mobile'))} | "
                   f"{cell(r['Location'])} | {cell(r['In place by'])} to {cell(r['Until'])} |")
    return "\n".join(out)

def sections(h, hd, E, T, MT):
    """[(template, values)] for the pack, in order."""
    H = h["hike"]; slug = H["slug"]; em = h.get("emergency") or {}
    rows = staffing.parse(staffing.path(hd, slug))[0]
    roles = staffing.roles(h, E, T, MT, B.hm)
    pickup, seen = [], set()
    for c in h["checkpoints"]:
        if c.get("vehicle_access", True) and c["grid_ref"] not in seen:
            seen.add(c["grid_ref"]); pickup.append(f"{c['id']} {B.short(c)}, {c['grid_ref']}")
    sar = [x for x in (_who(rows, "SR1"), _who(rows, "SR2")) if x]
    base = dict(hike_name=H["name"], date=str(H["date"]) if H.get("date") else "",
                offsets=not (E["teams"] or {}).get("first_start"),
                lic=_who(rows, "LIC"), emergency=staffing.emergency_number(hd, slug),
                itc=_who(rows, "ITC"), lfa=_who(rows, "LFA"), sar=sar)
    return [
        ("lic-contacts.md", dict(base, contacts=contacts_table(roles, rows))),
        ("lic-safety-plan.md", dict(base, pickup=pickup, hospital=em.get("hospital"),
                                    minor_injuries=" ".join(em.get("extra") or []))),
        ("lic-search-log.md", base),
    ]

def check(h, hd, E, T, MT):
    err, name = [], "?"
    try:
        for name, ctx in sections(h, hd, E, T, MT): briefing.render(briefing.load(name), ctx)
    except KeyError as e:
        err.append(f"boilerplate: {name} uses {{{{{e.args[0]}}}}}, which the build doesn't supply")
    except FileNotFoundError as e:
        err.append(f"boilerplate: missing {e.filename}")
    return err, []

def build(h, hd, E, T, MT, out_pdf, tmp):
    bodies = [briefing.to_html(briefing.render(briefing.load(n), ctx)) for n, ctx in sections(h, hd, E, T, MT)]
    return briefing.build_pages(f"Leader in charge pack: {h['hike']['name']}", bodies, out_pdf, tmp, prefix="lic")

def main():
    import tempfile, shutil, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    E = B.add_climb_from_gpx(h, hd, B.merged(h, B.load_settings())); T = B.timings(h, E); MT = B.marshal_timings(h, E)
    tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        out = os.path.join(hd, f"{h['hike']['slug']}_lic_pack.pdf")
        print("wrote", out, build(h, hd, E, T, MT, out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
