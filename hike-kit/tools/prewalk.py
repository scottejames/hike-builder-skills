#!/usr/bin/env python3
"""Write a hike's pre-walk sheet: <slug>_prewalk.md (editable) and <slug>_prewalk.pdf (to print and carry).

Usage:
  prewalk.py HIKE_DIR        (build_docs.py also writes it on every build)

The sheet lists only what is still unknown, as small as it can be:
  Must answer     no default: hike date, first team start, pre-walk date (a row goes once hike.yaml has it)
  Route checks    every "check on the pre-walk" / "not yet confirmed" style note in the hike, one row each.
                  A blank answer means "fine as written".
  Each place      per checkpoint place: mobile signal, landowner, anything hazardous. Blank means OK /
                  not recorded / nothing. A place goes once its site_ra is filled in.
  Challenges      when checkpoint_challenges is on: what teams do at each challenge checkpoint, and what
                  the leader brings. A row goes once the checkpoint's challenge is set in hike.yaml. The
                  second visit to a shared place has no row: it is a rest stop.
  Defaults        what the event uses unless you change it (teams, start interval, challenges, map-reading
                  difficulty and challenge theme for the joining instructions, RA details).
  People          one line under the intro pointing to the staffing sheet; names and mobiles go there, not here.

Every row has a stable ID taken from where the note came from, so the answers can be written back into
hike.yaml when the hike becomes an event (see documentation-style.md, "Pre-walk sheet"). A rebuild
regenerates the rows but keeps every answer (matched by ID) and the notes. An answer whose row has gone
moves to "Earlier answers" so nothing is lost.
"""
import sys; sys.dont_write_bytecode = True
import os, re
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ANSWER_COLS = ("Answer", "Change to", "Signal", "Landowner", "Hazards", "Challenge", "Kit")
NOTES_H = "## Notes"
KEPT_H = "## Earlier answers"
PREWALK = re.compile(r"pre-?walk|not yet (?:confirmed|arranged|booked)|unconfirmed|not known|confirm before", re.I)

def path(hd, slug):
    return os.path.join(hd, f"{slug}_prewalk.md")

def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]

def parse(p):
    """Return (answers, notes): answers maps row ID -> {answer column: text} for anything filled in."""
    ans, notes = {}, ""
    if not os.path.exists(p): return ans, notes
    txt = open(p).read()
    body, _, notes = txt.partition(NOTES_H)
    notes, _, kept = notes.partition(KEPT_H)
    header = None
    for line in body.splitlines():
        if not line.lstrip().startswith("|"): header = None; continue
        c = _cells(line)
        if header is None: header = c; continue
        if set("".join(c)) <= set("-: ") or len(c) != len(header): continue
        r = dict(zip(header, c))
        got = {k: r[k] for k in ANSWER_COLS if r.get(k)}
        if r.get("ID") and got: ans[r["ID"]] = got
    for line in kept.splitlines():   # earlier answers stay until someone deletes them
        m = re.match(r"- \*\*(.+?)\*\* (.+?): (.*)", line.strip())
        if m: ans.setdefault(m.group(1), {})[m.group(2)] = m.group(3)
    return ans, notes.strip("\n")

def sentences(text):
    """The sentences of a note that ask for a pre-walk check, in order, without repeats."""
    out, S = [], re.split(r"(?<=[.!?])\s+(?=[A-Z*(])", " ".join(str(text or "").split()))
    for k, s in enumerate(S):
        if not PREWALK.search(s): continue
        if len(s.split()) < 6 and k:   # "Check on the pre-walk." needs the sentence before it
            s = S[k - 1] + " " + s
        if s not in out: out.append(s)
    return out

def checks(h):
    """Route checks: (ID, where, check text). Sources: checkpoint location and access, marshal access,
    crossing notes, leg directions, safety notes and the route notes."""
    rows = []
    def add(rid, where, text, whole=False):
        s = sentences(text)
        if s: rows.append((rid, where, " ".join(str(text).split()) if whole else " ".join(s)))
    for c in h["checkpoints"]:
        add(f"{c['id']}.location", f"{c['id']} {c['name']}", c.get("location"))
        add(f"{c['id']}.access", f"{c['id']} {c['name']}", c.get("access"))
    for m in h.get("marshals") or []:
        add(f"{m['id']}.access", f"{m['id']} {m['name']}", m.get("access"))
    seen = {}
    for x in h.get("road_crossings") or []:
        k = x.get("supervised_by") or "x"; seen[k] = seen.get(k, 0) + 1
        add(f"crossing.{k}" + (f".{seen[k]}" if seen[k] > 1 else ""), f"Crossing: {x['road']}", x.get("note"))
    for n, l in enumerate(h.get("legs") or [], 1):
        for d in l.get("directions") or []:
            add(f"leg{n}.{d['id']}", f"Leg {n} at {d['id']}", d.get("text"))
    for k, s in enumerate(h.get("safety") or [], 1):
        add(f"safety{k}", "Safety note", s, whole=True)
    add("route", "Route notes (overall list)", (h.get("route") or {}).get("verification"))
    # one row per sentence: a sentence already listed is not repeated
    out, used = [], set()
    for rid, where, text in rows:
        s = sentences(text)
        if all(x in used for x in s): continue
        used.update(s); out.append((rid, where, text))
    return out

def places(h):
    """Checkpoint places still needing a site RA: (ID, place, location). Shared and same-grid places are one row."""
    out, seen = [], set()
    cps = h["checkpoints"]
    for c in cps:
        if c["id"] in seen: continue
        ids = [x["id"] for x in cps if x["grid_ref"] == c["grid_ref"] or x["id"] == c.get("shared_with")]
        seen.update(ids)
        if any(x.get("site_ra") for x in cps if x["id"] in ids): continue
        out.append(("site." + "/".join(ids), f"{'/'.join(ids)} {c['name']}", c.get("location") or ""))
    return out

def challenges(h):
    """Challenge checkpoints with no challenge set yet: (ID, place). Empty when challenges are off."""
    import build_docs
    by = {c["id"]: c for c in h["checkpoints"]}
    return [("challenge." + i, f"{i} {by[i]['name']}") for i in build_docs.challenge_cps(h) if not by[i].get("challenge")]

def must(h):
    H, ts, ra = h.get("hike") or {}, h.get("teams") or {}, h.get("risk_assessment") or {}
    rows = [("date", "Hike date", H.get("date")),
            ("first_start", "First team starts at (e.g. 09:30)", ts.get("first_start")),
            ("prewalk_date", "Pre-walk date", ra.get("prewalk_date")),
            ("teams", "Number of teams", ts.get("count"))]
    return [(i, t) for i, t, v in rows if v in (None, "")]

def defaults(h):
    ts, ra = h.get("teams") or {}, h.get("risk_assessment") or {}
    rows = [("teams", "Number of teams", ts.get("count")),
            ("interval", "Minutes between team starts", ts.get("start_interval_min")),
            ("challenges", "Checkpoint challenges", "on" if h.get("checkpoint_challenges") else "off")]
    ev = h.get("event") or {}
    if not ev.get("title"): rows.append(("title", "Event title (front page), e.g. Training Hike", "the hike name"))
    if not ev.get("difficulty"): rows.append(("difficulty", "Map-reading difficulty (joining instructions)", "not mentioned"))
    if h.get("checkpoint_challenges") and not ev.get("challenge_theme"):
        rows.append(("theme", "Challenge theme (joining instructions)", "not mentioned"))
    if not ra.get("assessor"): rows.append(("ra_assessor", "Risk assessment by", "the leader in charge"))
    if not ra.get("date"): rows.append(("ra_date", "Risk assessment date", "the pre-walk date"))
    if not ra.get("next_review"): rows.append(("ra_review", "Next RA review", "12 months after the RA date"))
    return [(i, t, v) for i, t, v in rows if v not in (None, "")]

def clean(v):
    return str(v or "").replace("|", "/").replace("\n", " ")

def write(h, hd, people=None, named=None):
    """(Re)write the sheet, keeping every answer. Returns (path, items to answer, answered)."""
    slug = h["hike"]["slug"]; p = path(hd, slug)
    old, notes = parse(p)
    done = set()
    def take(rid, col):
        v = clean(old.get(rid, {}).pop(col, ""))
        if v: done.add(rid)
        return v
    M, C, P, D, X = must(h), checks(h), places(h), defaults(h), challenges(h)
    L = [f"# Pre-walk: {h['hike']['name']}", "",
         "Take this on the pre-walk. Write only what is wrong or missing: **a blank means fine as written**.", ""]
    if people is not None:
        L += [f"**People:** {people} needed, {named or 0} named so far. Names and mobiles, including the emergency phone (EMG), "
              f"go on the staffing sheet ({slug}_staffing.md), not here.", ""]
    if M:
        L += ["## Must answer", "", "| ID | Item | Answer |", "|---|---|---|"]
        L += [f"| {i} | {t} | {take(i, 'Answer')} |" for i, t in M] + [""]
    if C:
        L += ["## Route checks", "", "Blank = fine as written. Otherwise write what you found (parking, toilets, path, crossing).", "",
              "| ID | Where | Check | Answer |", "|---|---|---|---|"]
        L += [f"| {i} | {clean(w)} | {clean(t)} | {take(i, 'Answer')} |" for i, w, t in C] + [""]
    if P:
        L += ["## Each place", "", "For the checkpoint briefing's site risk assessment. Blank = signal OK, landowner not recorded, nothing hazardous.", "",
              "| ID | Place | Signal | Landowner | Hazards |", "|---|---|---|---|---|"]
        L += [f"| {i} | {clean(n)} | {take(i, 'Signal')} | {take(i, 'Landowner')} | {take(i, 'Hazards')} |" for i, n, _ in P] + [""]
    if X:
        L += ["## Challenges", "", "What teams do at each checkpoint (scored out of 20, about 10 minutes), and anything the leader must bring. "
              "It goes on that checkpoint's briefing page.", "",
              "| ID | Checkpoint | Challenge | Kit |", "|---|---|---|---|"]
        L += [f"| {i} | {clean(n)} | {take(i, 'Challenge')} | {take(i, 'Kit')} |" for i, n in X] + [""]
    L += ["## Defaults", "", "Used unless you write a change.", "", "| ID | Item | Default | Change to |", "|---|---|---|---|"]
    L += [f"| {i} | {t} | {clean(v)} | {take(i, 'Change to')} |" for i, t, v in D] + [""]
    L += [NOTES_H, notes if notes.strip() else "\n(Anything else you found on the pre-walk.)", ""]
    gone = [(i, k, v) for i, a in old.items() for k, v in a.items() if v]
    if gone:
        L += [KEPT_H, "These rows are no longer on the sheet (the hike changed or the item was answered). Delete each once dealt with.", ""]
        L += [f"- **{i}** {k}: {v}" for i, k, v in gone] + [""]
    open(p, "w").write("\n".join(L))
    return p, len(M) + len(C) + len(P) + len(X), len(done - {i for i, _, _ in D})

WIDTHS = {"ID": "11%", "Item": "30%", "Where": "17%", "Check": "40%", "Answer": "32%", "Place": "25%",
          "Signal": "14%", "Landowner": "20%", "Hazards": "30%", "Default": "25%", "Change to": "34%",
          "Checkpoint": "22%", "Challenge": "42%", "Kit": "25%"}

def to_pdf(md_path, out_pdf, name):
    import staffing
    return staffing.to_pdf(md_path, out_pdf, title=f"Pre-walk: {name}", widths=WIDTHS)

def main():
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    p, n, _ = write(h, hd)
    print("wrote", p, f"({n} items to answer)")

if __name__ == "__main__":
    main()
