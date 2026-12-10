#!/usr/bin/env python3
"""Checkpoint staff briefing: the boilerplate templates filled in with one hike's details.

Usage (build_docs.py runs it; this is for a quick look):
  briefing.py HIKE_DIR        writes <slug>_checkpoint_briefing.pdf

The standard wording lives in <repo>/boilerplate/*.md (see boilerplate/README.md). This
module only supplies the hike's values: page 1 is checkpoint-briefing.md, then one
checkpoint-page.md per staffed place (START, each checkpoint, a place visited twice once,
FINISH) and one marshal-page.md per crossing marshal. Times and IDs come from the same
code as the staffing sheet, and the grid refs to give from the same code as the signs,
so the documents always agree.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os, re, subprocess

HERE = os.path.dirname(os.path.realpath(__file__))        # realpath: the workspace links hike-kit here
BOILERPLATE = os.path.join(os.path.dirname(os.path.dirname(HERE)), "boilerplate")
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402
import staffing  # noqa: E402

BLANK = "_" * 30
BR = "\x01"      # line break inside a table cell
GONE = "\x00"    # marks text removed by a false {{#if}}

def load(name):
    return open(os.path.join(BOILERPLATE, name)).read()

# ---------------------------------------------------------------- templates
def render(text, ctx):
    """Fill a boilerplate template: {{#if k}}..{{/if}}, {{#unless k}}..{{/unless}}, {{k}}.
    Unknown names raise KeyError. Returns Markdown."""
    text = re.sub(r"<!--.*?-->\n?", "", text, flags=re.S)
    def cond(m):
        kind, k, inner = m.groups()
        if k not in ctx: raise KeyError(k)
        keep = bool(ctx[k]) == (kind == "if")
        return inner if keep else GONE
    text = re.sub(r"\{\{#(if|unless) (\w+)\}\}(.*?)\{\{/\1\}\}", cond, text, flags=re.S)
    lines = [l.replace(GONE, "") for l in text.split("\n") if not (GONE in l and not l.replace(GONE, "").strip())]
    out = []
    for l in lines:
        in_cell = l.lstrip().startswith("|")
        def val(m):
            k = m.group(1)
            if k not in ctx: raise KeyError(k)
            v = ctx[k]
            if v is None or v == "" or v == []: return BLANK
            if isinstance(v, (list, tuple)):
                if in_cell: return BR.join(f"• {x}" for x in v)
                return "\n".join(f"- {x}" for x in v) if l.strip() == m.group(0) else "; ".join(map(str, v))
            v = str(v)
            return v.replace("\n", " ").replace("|", "/") if in_cell else v
        out.append(re.sub(r"\{\{(\w+)\}\}", val, l))
    return "\n".join(out)

def inline(t):
    return B.md(t).replace(BR, "<br>")

def to_html(text):
    """The small Markdown subset the boilerplate uses -> HTML for build_docs.doc()."""
    lines, o, i = text.split("\n"), [], 0
    while i < len(lines):
        l = lines[i].rstrip()
        if not l.strip(): i += 1; continue
        if l.startswith("## "): o.append(f"<h2>{inline(l[3:])}</h2>"); i += 1; continue
        if l.startswith("# "): o.append(f"<h1>{inline(l[2:])}</h1>"); i += 1; continue
        if l.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            head = len(rows) > 1 and all(re.fullmatch(r":?-+:?", c) for c in rows[1])
            body = rows[2:] if head else rows
            dashes = [c.count("-") for c in rows[1]] if head else []
            widths = [f"{100*d/sum(dashes):.0f}%" for d in dashes] if len(set(dashes)) > 1 else []   # |----|--| sets widths
            t = ['<table width="100%" border="1" cellspacing="0" cellpadding="3">']
            if head and any(rows[0]):
                t.append("<tr>" + "".join(f'<th{f" width=\"{widths[j]}\"" if widths else ""}>{inline(c)}</th>' for j, c in enumerate(rows[0])) + "</tr>")
            for r in body:
                tall = any(c in ("", BLANK) for c in r)   # room to write by hand
                t.append("<tr>" + "".join(f'<td{f" width=\"{widths[j]}\"" if widths else " width=\"27%\"" if j == 0 and len(r) == 2 else ""}{" height=\"30\"" if tall else ""}>'
                                          f'{"" if c == BLANK else inline(c)}</td>' for j, c in enumerate(r)) + "</tr>")
            o.append(B.cellp("".join(t) + "</table>")); continue
        if l.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "): items.append(lines[i][2:]); i += 1
            o.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>"); continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"(#|- |\s*\|)", lines[i]):
            para.append(lines[i].strip()); i += 1
        o.append(f'<p style="margin:1.5mm 0">{inline(" ".join(para))}</p>')
    return "\n".join(o)

# ---------------------------------------------------------------- the hike's values
def _near(h, c, cover_m):
    """Supervised road crossings within cover_m of the checkpoint ALONG THE ROUTE (by km), so a
    finish in the start's car park doesn't inherit the start's crossing."""
    return [x for x in h.get("road_crossings") or []
            if x.get("supervised_by") and abs(x["km"] - c["km"]) * 1000 <= cover_m]

def _challenge(c, ids, chal):
    """Challenge values for one checkpoint page. A place visited twice runs its challenge on the first visit only."""
    here = [i for i in ids if i in chal]
    if not here: return dict(challenge_here=False, rest_visit="")
    rest = [i for i in ids if i not in chal and i not in ("START", "FINISH")]
    return dict(challenge_here=True, challenge=c.get("challenge"), challenge_kit=c.get("challenge_kit"),
                rest_visit=" / ".join(rest))

def sections(h, E, T, MT, staff, R=None, emergency=""):
    """[(template name, values)] for the whole briefing, in order."""
    H = h["hike"]; C = B.cpmap(h); cps = h["checkpoints"]
    base = dict(hike_name=H["name"], date=str(H["date"]) if H.get("date") else "",
                offsets=not (E["teams"] or {}).get("first_start"))
    role = {r["ID"]: r for r in staffing.roles(h, E, T, MT, B.hm)}
    signs = {s["at"]: s for s in B.sign_list(h, R)}
    by = {r["id"]: r for r in T}
    out = [("checkpoint-briefing.md", dict(base, lic=staff.get("LIC"), emergency=emergency, challenges=bool(h.get("checkpoint_challenges"))))]

    groups, seen = [], set()
    for c in cps:
        if c["id"] in seen: continue
        ids = [c["id"]] + ([c["shared_with"]] if c.get("shared_with") and c["id"] not in ("START", "FINISH") else [])
        seen.update(ids); groups.append(ids)
    last_cp = cps[-2]["id"]
    chal = B.challenge_cps(h)
    for ids in groups:
        c = C[ids[0]]; rid = {"START": "BOOK", "FINISH": "FIN"}.get(ids[0], "/".join(ids)); r = role[rid]
        give = []
        for i in ids:
            s = signs.get(i)
            if not s: continue
            g = f"**{s['to']}: {s['grid_ref']}**"
            if s["visit"]:
                g = f"{'1st' if s['visit'] == 1 else '2nd'} visit" + (f" (arriving from the {s['arrive_from']})" if s["arrive_from"] else "") + f": {g}"
            give.append(g)
        ra = c.get("site_ra") or {}
        hazards, controls = [], []
        for i in ids:
            for x in _near(h, C[i], E["cover_m"]):
                sup = x["supervised_by"]
                hz = f"Traffic: {x['road']}"
                ct = f"Crossing marshal {sup} sees every team across" if sup.startswith("M") else f"The {sup} leader sees every team across"
                if hz not in hazards: hazards.append(hz)
                if ct not in controls: controls.append(ct)
        if not c.get("vehicle_access", True): hazards.append("No vehicle access: a casualty has to walk or be carried out")
        hazards += ra.get("hazards") or []; controls += ra.get("controls") or []
        notes = [n for n in h.get("leader_notes") or [] if any(re.search(rf"\b{i}\b", n.get("title", "")) for i in ids)]
        notes_md = "\n\n".join(f"**{n['title']}**\n\n" + "\n".join(f"- {p}" for p in n.get("points") or []) for n in notes)
        out.append(("checkpoint-page.md", dict(base,
            label=" / ".join(ids), name=B.short(c), grid_ref=c["grid_ref"], w3w=c.get("w3w"),
            location=c.get("location"), access=c.get("access"),
            open=r["In place by"], close=r["Until"],
            give=give if len(give) > 1 else (give[0] if give else "Nothing: teams finish here"),
            staff=staff.get(rid),
            ra_description=ra.get("description"), ra_landowner=ra.get("landowner"),
            ra_hazards=hazards, ra_who=ra.get("who") or "All participants and checkpoint staff",
            ra_controls=controls, ra_comments=ra.get("comments"),
            notes=notes_md, start=ids[0] == "START", finish=ids[0] == "FINISH", last_cp=last_cp in ids,
            foot_only=not c.get("vehicle_access", True), walk_in=c.get("walk_in_min"),
            toilets=bool(c.get("toilets")) and ids[0] not in ("START", "FINISH"), toilet_max=E["stop"]["max"],
            interval=(E["teams"] or {}).get("start_interval_min"), to_finish=by["FINISH"]["leg_min"],
            **_challenge(c, ids, chal))))
    for m in h.get("marshals") or []:
        xs = [x for x in h.get("road_crossings") or [] if x.get("supervised_by") == m["id"]]
        r = role[m["id"]]
        out.append(("marshal-page.md", dict(base,
            id=m["id"], road=" and ".join(x["road"] for x in xs) or m["name"], name=m["name"],
            grid_ref=m["grid_ref"], access=m.get("access"), open=r["In place by"], close=r["Until"],
            staff=staff.get(m["id"]), note=" ".join(x["note"] for x in xs if x.get("note")))))
    return out

# ---------------------------------------------------------------- check and build
def check(h, E, T, MT, staff, R=None, emergency=""):
    """(errors, warnings): every template renders, and which places still need pre-walk details."""
    err, warn, name = [], [], "?"
    try:
        for name, ctx in sections(h, E, T, MT, staff, R, emergency): render(load(name), ctx)
    except KeyError as e:
        err.append(f"boilerplate: {name} uses {{{{{e.args[0]}}}}}, which the build doesn't supply")
    except FileNotFoundError as e:
        err.append(f"boilerplate: missing {e.filename}")
    need = [c["id"] for c in h["checkpoints"] if not c.get("site_ra") and c["id"] not in
            [x.get("shared_with") for x in h["checkpoints"] if x.get("site_ra")]]
    now3 = [c["id"] for c in h["checkpoints"] if not c.get("w3w")]
    if need: warn.append("checkpoint briefing: no site RA details yet for " + ", ".join(need) + " (empty boxes print; fill in after the pre-walk)")
    if now3: warn.append("checkpoint briefing: no what3words for " + ", ".join(now3))
    return err, warn

def build_pages(title, bodies, out_pdf, tmp, prefix="sec", sizes=(10.5, 10.0, 9.4, 9.0, 8.6, 8.2)):
    """One page per HTML body, all at one font size (the largest at which every page fits), merged
    into out_pdf. Returns (pages, sections, font size)."""
    fits = [B.fit(f"{prefix}{k}", title, b, 1, tmp, sizes=sizes, quiet=True) for k, b in enumerate(bodies)]
    fs = min(f[1] for f in fits)
    parts = []
    for k, (b, (pdf, f, ok)) in enumerate(zip(bodies, fits)):
        if not ok: print(f"WARNING: {prefix} page {k+1} still overflows one page at {fs}pt - shorten its text")
        parts.append(pdf if f == fs else B.fit(f"{prefix}{k}", title, b, 1, tmp, sizes=(fs,), quiet=True)[0])
    subprocess.run(["pdfunite", *parts, out_pdf], check=True)
    return B.pages(out_pdf), len(bodies), fs

def build(h, E, T, MT, staff, R, out_pdf, tmp, emergency=""):
    """Write the briefing PDF: one page per section, all at the same font size. Returns (pages, sections, size)."""
    bodies = [to_html(render(load(name), ctx)) for name, ctx in sections(h, E, T, MT, staff, R, emergency)]
    return build_pages(f"Checkpoint briefing: {h['hike']['name']}", bodies, out_pdf, tmp, prefix="brief")

def main():
    import tempfile, shutil, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    E = B.add_climb_from_gpx(h, hd, B.merged(h, B.load_settings())); T = B.timings(h, E); MT = B.marshal_timings(h, E)
    staff = staffing.names(hd, h["hike"]["slug"]); tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        out = os.path.join(hd, f"{h['hike']['slug']}_checkpoint_briefing.pdf")
        print("wrote", out, build(h, E, T, MT, staff, None, out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
