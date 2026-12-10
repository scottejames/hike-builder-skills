#!/usr/bin/env python3
"""Build hike documentation from hike.yaml (the documentMyHike generator).

Usage:
  build_docs.py HIKE_DIR [--check] [--refresh-osm]

HIKE_DIR holds hike.yaml (the only source), streetview/ (fetched photos) and
.osm/ (OpenStreetMap cache). The route line is never stored: it is re-routed
from route.routing_points on the cached data on every run. The cache is
re-fetched from route.osm_bbox when missing, stale (osm_cache_max_age_days in
rules.md), for a different area, or with --refresh-osm. If routing fails on a
cache, it is refreshed once and retried.
--check  validate only (grid refs, toilet position, leg spacing, access notes,
         files present); exit code 1 on errors.

Writes into HIKE_DIR (see hike-kit/documentation-style.md):
  <slug>_leader_pack.pdf, <slug>_team_card.pdf, <slug>_risk_assessment.pdf (when the
  workspace has risk-assessment.yaml; see risk_assessment.py),
  <slug>_staffing.md (editable: names typed into it are kept; see staffing.py),
  <slug>_kit_list.pdf (the standard kit list from boilerplate/kit-list.md; see kit_list.py),
  <slug>_prewalk.md and .pdf (what to find out on the pre-walk; answers typed into the .md are kept; see prewalk.py),
  <slug>_signs.pdf (walk-to grid reference signs, one per leg),
  <slug>_checkpoint_briefing.pdf (staff briefing + a page per checkpoint and marshal, from boilerplate/; see briefing.py),
  <slug>_lic_pack.pdf (contacts, safety information, search log; see lic_pack.py), <slug>.gpx, <slug>_map.png

PDF pipeline (LibreOffice lessons): text pages are separate HTML files that
use HTML table attributes (CSS borders are ignored) and are converted with
soffice writer_web_pdf_Export. Images are dropped by that filter, so the map
and Street View pages are drawn with PIL and merged with pdfunite. Each
text section is shrunk from 9.4pt to 7.8pt until it fits its page budget, and
trailing blank pages are removed.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import argparse, html, json, math, os, re, shutil, subprocess, sys, tempfile
import yaml
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from osgb import gridref
import render_map
from plan_route import route as do_route, NoPath, road_contacts, hav, brg
import osm_fetch

GR_RE = re.compile(r"^[A-Z]{2} \d{3} \d{3}$")
GR_ANY = re.compile(r"\b([HNOST][A-Z]) (\d{3,5}) (\d{3,5})\b")
FB, FR = render_map.FB, render_map.FR
GREEN = "#2d5a27"

# ---------------------------------------------------------------- settings
def load_settings():
    txt = open(os.path.join(KIT, "rules.md")).read()
    m = re.search(r"```yaml\n(.*?)```", txt, re.S)
    return yaml.safe_load(m.group(1)) if m else {}

def merged(h, s):
    """Effective numbers: rules.md settings, then section defaults, then hike.yaml."""
    sec = (s.get("section_defaults") or {}).get(h["hike"].get("section"), {})
    pace = {**s.get("pace", {}), **{k: v for k, v in sec.items() if k.endswith("_kmh")}, **(h.get("pace") or {})}
    ct = h.get("checkpoint_timing") or {}
    teams = h.get("teams") or {}
    return dict(
        pace=pace,
        leg_target=s.get("leg_target_min", [40, 50]),
        leg_max=s.get("leg_hard_max_min", 65),
        toilet_window=s.get("toilet_window_pct", [35, 65]),
        open_before=ct.get("open_before_first_min", s.get("open_before_first_min", 30)),
        close_after=ct.get("close_after_last_min", s.get("close_after_last_min", 15)),
        stop=teams.get("toilet_stop_min") or s.get("toilet_stop_min", {"min": 0, "max": 30}),
        chal_stop=ct.get("challenge_stop_min") or s.get("challenge_stop_min", {"min": 10, "max": 20}),
        teams=teams,
        sig_classes=tuple(s.get("significant_road_classes") or ("trunk", "primary", "secondary", "tertiary")),
        cover_m=s.get("crossing_cover_m", 100),
    )

# ---------------------------------------------------------------- helpers
def md(t):
    """Escape, **bold**, and wrap grid refs as non-breaking bold monospace."""
    t = html.escape(str(t), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return GR_ANY.sub(lambda m: f'<span class="gr">{m.group(1)}&nbsp;{m.group(2)}&nbsp;{m.group(3)}</span>', t)

def hm(mins, start=None):
    mins = int(mins)
    if start:
        h, m = map(int, str(start).split(":"))
        t = h*60 + m + mins
        return f"{(t//60) % 24:02d}:{t % 60:02d}"
    sign = "-" if mins < 0 else "+"
    return f"{sign}{abs(mins)//60}:{abs(mins) % 60:02d}"

def cpmap(h):
    return {c["id"]: c for c in h["checkpoints"]}

def toilet_cp(h):
    return next((c for c in h["checkpoints"] if c.get("toilets") and c["id"] not in ("START", "FINISH")), None)

def short(c):
    return c["name"].split("(")[0].split(",")[0].strip()

# ---------------------------------------------------------------- timings
# Every time = walking time at the pace (planning 4 km/h, fastest and slowest from rules.md; unchanged)
#            + 1 minute for every 10 m of climb (Naismith's rule; downhill adds nothing).
# The climb comes from OS Terrain 50 heights along the routed track (heights.py). add_climb() puts it in E.

def add_climb(h, E, track):
    """Measure the climb along the routed track and keep it in E for the timings."""
    import heights
    E["climb_prof"] = heights.profile(track)
    E["climb_m"] = {}
    cps = h["checkpoints"]
    for a, b in zip(cps, cps[1:]):
        E["climb_m"][b["id"]] = heights.climb_between(E["climb_prof"], a["km"], b["km"])
    return E

def add_climb_from_gpx(h, hd, E):
    """The same, for tools run on their own: use the GPX track the build wrote."""
    import heights
    g = os.path.join(hd, f"{h['hike']['slug']}.gpx")
    if os.path.exists(g): add_climb(h, E, heights.track_from_gpx(g))
    return E

def climb_min_to(h, E, km):
    """Climb minutes from the start to `km`: each whole leg's allowance, plus the part leg up to km."""
    if "climb_m" not in E: return 0
    import heights
    tot, last = 0, 0.0
    for c in h["checkpoints"][1:]:
        if c["km"] <= km + 1e-6: tot += heights.minutes(E["climb_m"][c["id"]]); last = c["km"]
    if km > last + 1e-6 and E.get("climb_prof"):
        tot += heights.minutes(heights.climb_between(E["climb_prof"], last, km))
    return tot

def challenge_cps(h):
    """Checkpoints that run a challenge: every checkpoint between start and finish, except the second
    visit to a place visited twice (that visit is a rest stop). None when checkpoint_challenges is off."""
    if not h.get("checkpoint_challenges"): return []
    cps = h["checkpoints"]; km = {c["id"]: c["km"] for c in cps}; out = []
    for c in cps[1:-1]:
        o = c.get("shared_with")
        if o and o in km and km[o] < c["km"]: continue   # 2nd visit
        out.append(c["id"])
    return out

def dwell(h, E):
    """(shortest, longest) minutes a team spends at each checkpoint: the challenge time at a challenge
    checkpoint, the toilet stop at the toilet checkpoint, the longer of the two where both happen."""
    ch, tc = set(challenge_cps(h)), toilet_cp(h); out = {}
    for c in h["checkpoints"]:
        lo = E["chal_stop"]["min"] if c["id"] in ch else 0; hi = E["chal_stop"]["max"] if c["id"] in ch else 0
        if tc and c["id"] == tc["id"]: lo, hi = max(lo, E["stop"]["min"]), max(hi, E["stop"]["max"])
        out[c["id"]] = (lo, hi)
    return out

def timings(h, E):
    cps = h["checkpoints"]; P = E["pace"]
    teams = E["teams"]; count = teams.get("count"); iv = teams.get("start_interval_min") or 0
    rows, run = [], 0
    import heights
    climb = 0   # climb minutes so far
    D = dwell(h, E); lo = hi = 0   # minutes stopped at checkpoints already passed (shortest, longest)
    for i, c in enumerate(cps):
        if i: lo += D[cps[i-1]["id"]][0]; hi += D[cps[i-1]["id"]][1]
        leg_km = c["km"] - cps[i-1]["km"] if i else 0.0
        walk_min = round(leg_km / P["planning_kmh"] * 60) if i else 0
        climb_m = (E.get("climb_m") or {}).get(c["id"], 0) if i else 0
        climb_min = heights.minutes(climb_m)
        leg_min = walk_min + climb_min
        run += leg_min; climb += climb_min
        earliest = math.floor(c["km"]*60/P["fastest_kmh"]) + climb + lo
        r = dict(id=c["id"], leg_km=leg_km, leg_min=leg_min, walk_min=walk_min, climb_m=climb_m, climb_min=climb_min,
                 run_min=run, km=c["km"], earliest=earliest, open=earliest - E["open_before"], planned=run + lo,
                 stop_min=D[c["id"]])
        if count:
            latest = (count-1)*iv + math.ceil(c["km"]*60/P["slowest_kmh"]) + climb + hi
            r.update(latest=latest, close=latest + E["close_after"])
        rows.append(r)
    by = {r["id"]: r for r in rows}
    for c in cps:  # shared checkpoints: one leader, open at the earliest, close at the latest
        o = c.get("shared_with")
        if o and o in by:
            a, b = by[c["id"]], by[o]
            first, second = (a, b) if a["km"] <= b["km"] else (b, a)
            second["open_shared"] = first["id"]
            if "close" in a:
                first["close"] = max(a["close"], b["close"])
                second["close_shared"] = first["id"]
    return rows

def marshal_timings(h, E):
    """Opening/closing rows for crossing marshals, timed like a checkpoint at the marshal's km."""
    P = E["pace"]
    teams = E["teams"]; count = teams.get("count"); iv = teams.get("start_interval_min") or 0
    rows = []
    D = dwell(h, E)
    for m in h.get("marshals") or []:
        climb = climb_min_to(h, E, m["km"])
        passed = [D[c["id"]] for c in h["checkpoints"] if c["km"] < m["km"] - 1e-6]   # stops before the marshal
        lo, hi = sum(x[0] for x in passed), sum(x[1] for x in passed)
        earliest = math.floor(m["km"]*60/P["fastest_kmh"]) + climb + lo
        r = dict(id=m["id"], km=m["km"], earliest=earliest, open=earliest - E["open_before"],
                 planned=round(m["km"]/P["planning_kmh"]*60) + climb + lo, marshal=True)
        if count:
            latest = (count-1)*iv + math.ceil(m["km"]*60/P["slowest_kmh"]) + climb + hi
            r.update(latest=latest, close=latest + E["close_after"])
        rows.append(r)
    return rows

def check_crossings(h, E, R):
    """Rule 23: every contact with a significant road has an adult supervising it."""
    err, warn = [], []
    track, cum = R["track"], R["_cum"]
    M = {m["id"]: m for m in h.get("marshals") or []}
    sup = {**{c["id"]: c for c in h["checkpoints"]}, **M}
    for m in M.values():
        if not GR_RE.match(m.get("grid_ref", "")) or gridref(m["lat"], m["lon"]) != m["grid_ref"]:
            err.append(f"marshal {m['id']}: grid_ref missing or does not match its coordinates")
        i = min(range(len(track)), key=lambda j: hav(track[j], (m["lat"], m["lon"])))
        if hav(track[i], (m["lat"], m["lon"])) > 60: err.append(f"marshal {m['id']}: not on the route")
        elif abs(cum[i]/1000 - m["km"]) > 0.1: err.append(f"marshal {m['id']}: km {m['km']} but the route gives {cum[i]/1000:.2f}")
    entries = h.get("road_crossings") or []; used = set()
    for x in road_contacts(R, E["sig_classes"]):
        span = 150 + x["along_m"]
        hit = [k for k, e in enumerate(entries) if "lat" in e and hav((e["lat"], e["lon"]), (x["lat"], x["lon"])) <= span]
        where = f"{x['road']} at {x['km']:.2f} km ({x['gr']})"
        if not hit:
            msg = f"MUST: no supervision recorded for the significant road contact {where} (rule 23) - add a road_crossings entry"
            (warn if _excepted(h, "crossing") else err).append(msg); continue
        used.update(hit)
    for k, e in enumerate(entries):
        lab = f"road_crossings: {e.get('road', '?')} {e.get('grid_ref', '')}"
        if "lat" in e and gridref(e["lat"], e["lon"]) != e.get("grid_ref"): err.append(f"{lab}: grid_ref does not match its coordinates")
        if e.get("no_crossing"): continue
        s_ = e.get("supervised_by")
        if s_ not in M: err.append(f"{lab}: supervised_by '{s_}' must be a crossing marshal id - every significant crossing has its own marshal (rule 23)"); continue
        d = hav((sup[s_]["lat"], sup[s_]["lon"]), (e["lat"], e["lon"]))
        if d > E["cover_m"]: err.append(f"{lab}: {s_} is {d:.0f} m away, more than crossing_cover_m {E['cover_m']} m (rule 23)")
        if k not in used and not e.get("manual"): warn.append(f"{lab}: not found on the route (stale?) - set manual: true if you added it by hand")
    return err, warn

# ---------------------------------------------------------------- checks
def get_route(h, hd, E, settings, refresh=False):
    osm = os.path.join(hd, ".osm"); r = h["route"]
    bbox = r.get("osm_bbox")
    age = settings.get("osm_cache_max_age_days", 90)
    if bbox: osm_fetch.ensure(osm, tuple(bbox), age, refresh)
    elif not os.path.exists(os.path.join(osm, "ways.json")):
        sys.exit("No OSM cache and no route.osm_bbox in hike.yaml to fetch one from.")
    try:
        return do_route(osm, r["routing_points"], E["pace"]["planning_kmh"])
    except NoPath as e:
        if refresh or not bbox: sys.exit(f"Routing failed: {e}")
        print(f"Routing failed on the cached data ({e}); refreshing the cache once.")
        return get_route(h, hd, E, settings, refresh=True)

def emergency_check(h, today=None):
    """Warnings for emergency details not checked against NHS / trust pages, or checked over 12 months ago."""
    import datetime
    em = h.get("emergency") or {}; today = today or datetime.date.today()
    if not em.get("hospital"): return ["emergency.hospital is empty: look up the nearest A&E that treats under-17s (nhs.uk)"]
    when = em.get("checked")
    if isinstance(when, str):
        try: when = datetime.date.fromisoformat(when)
        except ValueError: when = None
    if not when or not em.get("sources"):
        return ["emergency details not verified: check them against nhs.uk or the hospital trust, then set emergency.checked and emergency.sources"]
    if (today - when).days > 365:
        return [f"emergency details last checked {when}: over 12 months ago, check them again (hours and services change)"]
    return []

def check(h, hd, E, R):
    err, warn = [], []
    warn += emergency_check(h)
    cps = h["checkpoints"]; ids = [c["id"] for c in cps]; C = cpmap(h)
    if ids[0] != "START" or ids[-1] != "FINISH": err.append("checkpoints must begin with START and end with FINISH")
    for c in cps:
        g = c.get("grid_ref", "")
        if not GR_RE.match(g): err.append(f"{c['id']}: grid_ref '{g}' is not 6-figure 'TQ 333 129' form")
        elif "lat" in c and gridref(c["lat"], c["lon"]) != g:
            err.append(f"{c['id']}: grid_ref {g} but coordinates give {gridref(c['lat'], c['lon'])}")
        if not c.get("vehicle_access") and not str(c.get("access", "")).startswith(("**On foot only:**", "As for")):
            warn.append(f"{c['id']}: foot-only checkpoint - access should start '**On foot only:**' with walk-in distance/time")
        if c.get("shared_with") and C.get(c["shared_with"], {}).get("shared_with") != c["id"]:
            err.append(f"{c['id']}: shared_with {c['shared_with']} is not reciprocated")
    for i in range(1, len(cps)):
        if cps[i]["km"] < cps[i-1]["km"]: err.append(f"{cps[i]['id']}: km goes backwards")
    # legs
    legs = h.get("legs", [])
    want = list(zip(ids, ids[1:]))
    got = [(l["from"], l["to"]) for l in legs]
    if got != want: err.append(f"legs {got} do not match checkpoint order {want}")
    for l in legs:
        for d in l.get("directions", []):
            g = d.get("grid_ref", "")
            if not GR_RE.match(g): err.append(f"leg {l['from']}->{l['to']} {d.get('id')}: grid_ref '{g}' not 6-figure")
            elif "lat" in d and gridref(d["lat"], d["lon"]) != g:
                err.append(f"{d['id']}: grid_ref {g} but coordinates give {gridref(d['lat'], d['lon'])}")
            elif d.get("id") in C and C[d["id"]]["grid_ref"] != g:
                err.append(f"{d['id']} in leg directions: {g} differs from checkpoint {C[d['id']]['grid_ref']}")
            first = re.sub(r"[*]", "", d.get("text", "")).split(" ")[0]
            if d.get("id", "").startswith("T") and not first[:1].isupper():
                warn.append(f"{d['id']}: direction should start with a verb")
    # toilet
    tot = cps[-1]["km"]; tc = toilet_cp(h)
    if not tc: err.append("MUST: no checkpoint has toilets (rule 1)")
    else:
        pct = 100*tc["km"]/tot; lo, hi = E["toilet_window"]
        if not lo <= pct <= hi:
            msg = f"MUST: toilet checkpoint {tc['id']} is at {pct:.1f}% of the route, outside {lo}-{hi}% (rule 1)"
            if not _excepted(h, "toilet"): err.append(msg)
            else: print("NOTE:", msg, "- accepted exception")
    # leg spacing
    for r in timings(h, E)[1:]:
        lo, hi = E["leg_target"]
        if r["leg_min"] > E["leg_max"] and not _excepted(h, r["id"]):
            err.append(f"leg to {r['id']}: {r['leg_min']} min exceeds hard max {E['leg_max']} (rule 10) - add a via checkpoint or record an exception")
        elif not lo <= r["leg_min"] <= hi and not _excepted(h, "guide"):
            warn.append(f"leg to {r['id']}: {r['leg_min']} min, outside the {lo}-{hi} min guide")
    # files
    # the routed line must still match the checkpoint data written in hike.yaml
    for w in R["snaps"]: warn.append("routing point " + w)
    rc = {x["label"]: x for x in R["checkpoints"]}
    for c in cps:
        x = rc.get(c["id"])
        if not x: err.append(f"{c['id']}: not in route.routing_points"); continue
        if abs(x["km"] - c["km"]) > 0.1:
            err.append(f"{c['id']}: hike.yaml says {c['km']} km but the route now gives {x['km']:.2f} km "
                       "(OSM data or routing points changed - review the route and update km/directions)")
        if x["gr"] != c["grid_ref"]:
            err.append(f"{c['id']}: route now snaps to {x['gr']}, hike.yaml says {c['grid_ref']}")
    sv = h.get("streetview") or {}
    if sv.get("enabled"):
        covered = {x for loc in sv.get("locations", []) for x in loc["checkpoints"]}
        for c in cps:
            if c["id"] not in covered and c.get("vehicle_access"): warn.append(f"{c['id']}: no Street View location listed")
        for loc in sv.get("locations", []):
            for hd_ in ("000", "090", "180", "270"):
                p = os.path.join(hd, sv.get("images_dir", "streetview"), f"{loc['prefix']}_h{hd_}.jpg")
                if not os.path.exists(p):
                    (err if loc.get("date") else warn).append(f"Street View image not fetched yet: {p}" + ("" if loc.get("date") else " (documentMyHike fetches it)"))
    for c in cps:
        if (c.get("shared_with") or not c.get("vehicle_access")) and c["id"] not in ("START", "FINISH"):
            if not h.get("leader_notes"): warn.append(f"{c['id']}: shared/foot-only checkpoint but no leader_notes")
    e2, w2 = check_crossings(h, E, R); err += e2; warn += w2
    return err, warn

def _excepted(h, key):
    return any(key.lower() in str(e).lower() for e in (h.get("brief") or {}).get("exceptions") or [])

# ---------------------------------------------------------------- HTML
CSS = """
  @page {{ size: A4; margin: 11mm; }}
  body {{ font-family: "Liberation Sans", Arial, sans-serif; font-size: {fs}pt; color: #111; margin: 0; }}
  h1, h2, h3 {{ font-family: "Liberation Sans", Arial, sans-serif; }}
  h1 {{ font-size: {h1}pt; margin: 0 0 1mm 0; }}
  .sub {{ font-size: {fs}pt; color: #333; margin-bottom: 2mm; }}
  h2 {{ font-size: {h2}pt; margin: 3mm 0 1.5mm 0; color: #2d5a27; border-bottom: 1.5px solid #2d5a27; }}
  h3 {{ font-size: {h3}pt; margin: 2mm 0 0.5mm 0; color: #2d5a27; }}
  table {{ border-collapse: collapse; }}
  th, td {{ vertical-align: top; text-align: left; font-size: {fs}pt; }}
  th {{ background: #e4ecdf; }}
  .cp {{ font-weight: bold; white-space: nowrap; }}
  .wc {{ background: #fff4c7; }}
  .mb {{ background: #e8f0fb; }}
  .tot {{ background: #eeeeee; font-weight: bold; }}
  .gr {{ font-family: "Liberation Mono", monospace; font-weight: bold; white-space: nowrap; }}
  ul {{ margin: 0; padding-left: 4.5mm; }}
  li {{ margin-bottom: 0.5mm; }}
  .small {{ font-size: {sm}pt; color: #444; }}
"""

def doc(title, body, fs):
    css = CSS.format(fs=fs, h1=fs+6.5, h2=fs+1.8, h3=fs+0.8, sm=fs-0.9)
    return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style></head><body>\n{body}\n</body></html>'

def cellp(t):
    """LibreOffice adds an empty line of paragraph spacing inside table cells and ignores a
    zero-margin <p>; wrapping each cell's content in a <div> removes it."""
    return re.sub(r'(<t[dh][^>]*>)(.*?)(</t[dh]>)', r'\1<div>\2</div>\3', t)

def gr(g):
    return f'<span class="gr">{g.replace(" ", "&nbsp;")}</span>'

def os_maps(h, E):
    """The OS Explorer sheet(s) for the route, e.g. 'OS Explorer OL11 Brighton & Hove': looked up from
    the routed track (set in main) or, without one, from the hike's points. Never typed in."""
    if not E.get("os_maps"):
        import os_sheets
        E["os_maps"] = os_sheets.text(os_sheets.for_hike(h))
    return E["os_maps"]

def summary_line(h, E):
    cps = h["checkpoints"]; tot = cps[-1]["km"]; r = h["route"]; tc = toilet_cp(h)
    bits = [h["hike"].get("area", ""), f"{tot:.1f} km ({tot/1.609344:.1f} miles) {h['hike'].get('type', 'circular')}"]
    if r.get("bridleway_pct") is not None: bits.append(f"{r['bridleway_pct']}% bridleway")
    if r.get("road_statement"): bits.append(r["road_statement"])
    if tc: bits.append(f"toilets at {tc['id']} ({100*tc['km']/tot:.0f}% of the way)")
    bits.append(f"Map: {os_maps(h, E)}")
    if h["hike"].get("date"): bits.append(f"Date: {h['hike']['date']}")
    return " · ".join(md(b) for b in bits if b)

def page_checkpoints(h, E, T, warns):
    cps = h["checkpoints"]; P = E["pace"]; by = {r["id"]: r for r in T}
    o = [f'<h1>Scout Hike: {md(h["hike"]["name"])}</h1>', f'<div class="sub">{summary_line(h, E)}</div>',
         '<h2>Checkpoints</h2>',
         '<table width="100%" border="1" cellspacing="0" cellpadding="3">',
         f'<tr><th width="7%">CP</th><th width="12%">Grid ref</th><th>Location</th><th width="21%">Access for leaders</th>'
         f'<th width="7%">Leg</th><th width="9%">Leg time (walk + climb)</th><th width="9%">Running total</th><th width="13%">Give team</th></tr>']
    for i, c in enumerate(cps):
        r = by[c["id"]]
        cls = ' class="wc"' if c.get("toilets") and c["id"] not in ("START", "FINISH") else \
              ' class="mb"' if c.get("shared_with") or not c.get("vehicle_access") else ""
        nxt = f'<b>{cps[i+1]["id"]}</b><br>{gr(cps[i+1]["grid_ref"])}' if i+1 < len(cps) else "–"
        leg = f'{r["leg_km"]:.1f} km' if i else "–"
        lt = (f'<b>{r["leg_min"]} min</b><br><span class="small">{r["walk_min"]} + {r["climb_min"]} climb</span>' if i else "–")
        o.append(f'<tr{cls}><td class="cp">{c["id"]}</td><td>{gr(c["grid_ref"])}</td><td>{md(c.get("location", c["name"]))}</td>'
                 f'<td>{md(c.get("access", ""))}</td><td>{leg}</td><td>{lt}</td><td>{c["km"]:.1f} km<br>{hm(r["run_min"])[1:]}</td><td>{nxt}</td></tr>')
    last = T[-1]; cw = sum(r.get("climb_min", 0) for r in T); cm = sum(r.get("climb_m", 0) for r in T)
    o.append(f'<tr class="tot"><td colspan="4">Total</td><td>{cps[-1]["km"]:.1f} km</td><td>{last["run_min"]} min<br><span class="small">{last["run_min"] - cw} + {cw} climb</span></td>'
             f'<td>{hm(last["run_min"])[1:]}</td><td></td></tr></table>')
    o = [cellp(x) if x.startswith("<tr") or x.startswith("<table") else x for x in o]
    note = (f'**How leg times are worked out:** walking at {P["planning_kmh"]:g} km/h (the planning pace, unchanged) '
            f'**plus 1 minute for every 10 m of climb** on the leg (Naismith\'s rule); going downhill adds nothing. '
            f'This route climbs {cm} m in all, which adds {cw} min. Heights from OS Terrain 50. No stops are included.')
    o.append(f'<p class="small" style="margin:1mm 0 0 0">{md(note)}</p>')
    for n in h.get("leader_notes") or []:
        pts = "".join(f"<li>{md(p)}</li>" for p in n.get("points", []))
        o.append(f'<table width="100%" border="1" cellspacing="0" cellpadding="4" style="margin-top:2mm"><tr><td class="mb" bgcolor="#e8f0fb">'
                 f'<b>{md(n["title"])}</b><ul>{pts}</ul></td></tr></table>')
    xs = h.get("road_crossings") or []
    if xs:
        Mt = {r["id"]: r for r in marshal_timings(h, E)}; M = {m["id"]: m for m in h.get("marshals") or []}
        rows = []
        for x in xs:
            s_ = x.get("supervised_by")
            who = (f'<b>{s_}</b> marshal' if s_ in M else f'<b>{s_}</b> leader') if s_ else "no crossing"
            when = f'in place by <b>{hm(Mt[s_]["open"])}</b>' if s_ in Mt else ""
            extra = md(M[s_].get("access", "")) if s_ in M else md(x.get("no_crossing") or x.get("note", ""))
            rows.append(f'<tr><td>{md(x["road"])}</td><td>{gr(x["grid_ref"])}</td><td>{x["km"]:.1f}</td><td>{who}</td><td>{when}</td><td>{extra}</td></tr>')
        o.append(cellp('<table width="100%" border="1" cellspacing="0" cellpadding="3" style="margin-top:2mm">'
                       '<tr><td colspan="6" class="mb" bgcolor="#efe6f7"><b>Significant road crossings (rule 23): an adult sees every team across.</b></td></tr>'
                       '<tr><th width="21%">Road</th><th width="12%">Grid ref</th><th width="5%">km</th><th width="11%">Supervised by</th><th width="12%">Marshal timing</th><th>Marshal access / note</th></tr>'
                       + "".join(rows) + "</table>"))
    ver = [md(h["route"].get("verification", ""))]
    exc = (h.get("brief") or {}).get("exceptions") or []
    if exc: ver.append("<b>Accepted exceptions to the planning rules:</b> " + "; ".join(md(e) for e in exc) + ".")
    if warns: ver.append("<b>Build checks:</b> " + "; ".join(md(w) for w in warns) + ".")
    o.append('<table width="100%" border="1" cellspacing="0" cellpadding="4" style="margin-top:2mm"><tr><td bgcolor="#fff7ed">'
             '<b>Verification.</b> ' + "<br>".join(v for v in ver if v) + '</td></tr></table>')
    return "\n".join(o)

def page_legs(h, E, T, break_before=None):
    by = {r["id"]: r for r in T}
    o = ['<h2 style="margin-top:0">Leg directions for leaders (T-numbers match the map)</h2>']
    for n, l in enumerate(h["legs"], 1):
        r = by[l["to"]]
        brk = ' style="page-break-before:always"' if n == break_before else ""
        o.append(f'<h3{brk}>Leg {n}: {l["from"]} → {l["to"]} · {r["leg_km"]:.1f} km · {r.get("climb_m", 0)} m climb · {r["leg_min"]} min '
                 f'({r.get("walk_min", r["leg_min"])} walking + {r.get("climb_min", 0)} for the climb) · {md(l.get("effort", ""))}</h3>')
        o.append('<table width="100%" border="1" cellspacing="0" cellpadding="2"><tr><th width="9%">Point</th><th width="13%">Grid ref</th><th width="7%">km</th><th>Instruction</th></tr>')
        for d in l["directions"]:
            o.append(f'<tr><td class="cp">{d["id"]}</td><td>{gr(d["grid_ref"])}</td><td>{d["km"]:.1f}</td><td>{md(d["text"])}</td></tr>')
        o.append("</table>")
    return cellp("\n".join(o))

def page_safety(h, E, T, staff=None):
    import kit_list  # imported here: it imports this module (via briefing)
    staff = staff or {}
    teams = E["teams"]; start = teams.get("first_start"); P = E["pace"]; C = cpmap(h)
    L = ['<h2 style="margin-top:0">Safety notes</h2><ul>' + "".join(f"<li>{md(s)}</li>" for s in h.get("safety", [])) + "</ul>",
         '<h2>Kit list</h2><ul>' + "".join(f"<li>{md(s)}</li>" for s in kit_list.summary_items(h, os_maps(h, E))) + "</ul>"
         + f'<p>Full kit list: {html.escape(h["hike"]["slug"])}_kit_list.pdf</p>']
    em = h.get("emergency") or {}
    eml = ["Follow the Scouts Purple Card (scouts.org.uk/emergencies); it is not repeated here."]
    if em.get("hospital"): eml.append(f"A&amp;E for young people: {md(em['hospital'])}.")
    for x in em.get("extra", []) or []: eml.append(md(x))
    L.append('<h2>Emergency</h2><ul>' + "".join(f"<li>{x}</li>" for x in eml) + "</ul>")
    has_close = "close" in T[0]
    R = ['<h2 style="margin-top:0">Checkpoint opening times</h2>',
         '<table width="100%" border="1" cellspacing="0" cellpadding="2">']
    if not start:
        R.append(f'<tr><td colspan="{6 if has_close else 5}" height="22"><b>First team start time:</b> ____________ &nbsp;(add the offsets below)</td></tr>')
    R.append(f'<tr><th width="32%">CP</th><th>Open by (−{E["open_before"]} min)</th><th>Earliest arrival ({P["fastest_kmh"]:g} km/h)</th>'
             f'<th>Plan ({P["planning_kmh"]:g} km/h)</th>' + (f'<th>Close (+{E["close_after"]} min)</th>' if has_close else "")
             + ('<th width="12%">Clock time to open</th>' if not start else "") + "</tr>")
    Mn = {m["id"]: m for m in h.get("marshals") or []}
    for r in sorted(T[1:] + marshal_timings(h, E), key=lambda r: r["km"]):
        c = Mn[r["id"]] if r.get("marshal") else C[r["id"]]
        op = f'(already open as {r["open_shared"]})' if r.get("open_shared") else f'<b>{hm(r["open"], start)}</b>'
        nm = f'{r["id"]} marshal' if r.get("marshal") else f'{r["id"]} {html.escape(short(c))}'
        row = f'<tr><td>{nm}</td><td>{op}</td><td>{hm(r["earliest"], start)}</td><td>{hm(r["planned"], start)}</td>'
        if has_close: row += f'<td>{"(as " + r["close_shared"] + ")" if r.get("close_shared") else "<b>" + hm(r["close"], start) + "</b>"}</td>'
        if not start: row += "<td></td>"
        R.append(row + "</tr>")
    R.append("</table>")
    tc = toilet_cp(h)
    D = dwell(h, E); ch = challenge_cps(h)
    def stops(k):   # k=0 shortest, 1 longest stop at each checkpoint, as words
        by = {}
        for c in h["checkpoints"][1:-1]:
            if D[c["id"]][k]: by.setdefault(D[c["id"]][k], []).append(c["id"])
        where = lambda ids: "each checkpoint" if ids == ch and len(ids) > 1 else ", ".join(ids)
        return " and ".join(f'{m} min at {where(ids)}' for m, ids in sorted(by.items(), key=lambda x: -len(x[1])))
    shared = any(c.get("shared_with") for c in h["checkpoints"][1:-1])
    why = ([f'challenge stops' + (' (none on a second visit)' if shared else '')] if ch else []) + ([f'the {tc["id"]} toilet stop'] if tc else [])
    expl = [f'<b>Every time here is walking time plus 1 min for every 10 m of climb</b> (Naismith\'s rule; the paces below are unchanged)'
            + (f', plus {" and ".join(why)}' if why else "") + '.',
            f'"Earliest arrival" (first team, {P["fastest_kmh"]:g} km/h) and "Planned" (first team, {P["planning_kmh"]:g} km/h)'
            + (f' stop {stops(0)}' if stops(0) else "") + "."]
    if has_close:
        expl.append(f'Closing allows for {teams["count"]} teams {teams.get("start_interval_min", 0)} min apart, the last at '
                    f'{P["slowest_kmh"]:g} km/h' + (f' stopping {stops(1)}' if stops(1) else "") + ".")
    else:
        expl.append("Set <b>teams.count</b> in hike.yaml to get closing times.")
    if Mn: expl.append("Crossing marshals (M, roads on page 1) arrive like a checkpoint opening.")
    for c in h["checkpoints"]:
        if c.get("walk_in_min"):
            r = next(x for x in T if x["id"] == c["id"])
            go = r["open"] - c["walk_in_min"]
            when = hm(go, start) if start else (f"{-go} min before the first start" if go < 0 else hm(go))
            expl.append(f'The {c["id"]} leader walks in (about {c["walk_in_min"]} min), so sets off by <b>{when}</b>.')
    R.append(f'<p class="small" style="margin:1mm 0 0 0">{" ".join(expl)}</p>')
    R.append('<h2>Checkpoint log</h2><table width="100%" border="1" cellspacing="0" cellpadding="3">'
             '<tr><th width="20%">CP</th><th>Leader / mobile</th><th width="19%">Team in</th><th width="19%">Team out</th></tr>')
    seen = {}
    for c in h["checkpoints"]:
        sid = "/".join(sorted({c["id"], c.get("shared_with") or c["id"]}, key=lambda x: [x != c["id"], x]))
        sid = next((k for k in staff if c["id"] in k.split("/")), sid)
        lead = f'(same leader as {seen[c["shared_with"]]})' if c.get("shared_with") in seen else \
               html.escape(staff.get({"START": "BOOK", "FINISH": "FIN"}.get(c["id"], sid), ""))
        seen[c["id"]] = c["id"]
        R.append(f'<tr><td height="22">{c["id"]}</td><td>{lead}</td><td></td><td></td></tr>')
    R.append('</table><table width="100%" border="1" cellspacing="0" cellpadding="3" style="margin-top:2mm">'
             + "".join(f'<tr><td width="40%" height="20"><b>{k}</b></td><td width="60%">{v}</td></tr>'
                       for k, v in [("Date", html.escape(str(h["hike"].get("date") or ""))), ("Team name / size", ""), ("Start time", ""), ("Home contact", "")])
             + "</table>")
    return ('<table width="100%" border="0" cellspacing="0" cellpadding="0"><tbody><tr><td width="50%" valign="top" style="padding-right:4mm">'
            + "\n".join(L) + '</td><td width="50%" valign="top">' + "\n".join(R) + "</td></tr></tbody></table>")

def team_card(h, E, emergency=""):
    import kit_list  # imported here: it imports this module (via briefing)
    cps = h["checkpoints"]; s = cps[0]; n = len(cps) - 2
    tc = h.get("team_card") or {}
    safety = tc.get("safety") or ["You will cross roads. Stop, gather the whole team, and cross together.",
                                  "Close every gate behind you.", "Stay together. Never split the team."]
    ch = set(challenge_cps(h)); dash = '<td align="center">–</td>'
    chal = lambda c: "<td></td>" if c["id"] in ch else dash
    rows = "".join(f'<tr><td height="30"><b>{i}</b></td><td></td><td></td><td></td><td></td>{chal(cps[i])}<td></td></tr>' for i in range(1, n+1))
    rows += f'<tr><td height="30"><b>Finish</b></td>{dash}<td></td>{dash}<td></td>{dash}<td></td></tr>'
    rows += '<tr><td height="30" colspan="4" align="right"><b>Totals</b></td><td></td>' + ("<td></td>" if ch else dash) + '<td></td></tr>'
    box = lambda k, w="": f'<tr><td width="28%" height="30"><b>{k}</b></td><td>{w}</td></tr>'
    return "\n".join([
        f'<h1>{md(h["hike"]["name"])}: Team card</h1>',
        '<table width="100%" border="1" cellspacing="0" cellpadding="4">' + box("Team number") + box("Team name") + box("Team members") + box("Start time") + "</table>",
        f'<h2>START: {md(short(s))}, {gr(s["grid_ref"])}</h2>',
        '<p><b>How it works:</b> At each checkpoint the leader gives you the grid reference of the next one. Plot it, plan your route, then go.</p>',
        '<h2>Your log</h2><table width="100%" border="1" cellspacing="0" cellpadding="4">'
        '<tr><th width="9%">CP</th><th width="25%">Grid ref given to you</th><th>Time in</th><th>Time out</th><th width="11%">Hike points</th>'
        '<th width="11%">Challenge points</th><th width="12%">Leader initials</th></tr>' + rows + "</table>",
        '<p class="small">Hike points: 20 for each leg walked within the time allowed, less 1 a minute over. '
        + ('Challenge points: out of 20 at each checkpoint with a challenge. ' if ch else '')
        + 'The finish leader adds up the totals.</p>',
        '<table width="100%" border="0" cellspacing="0" cellpadding="0"><tr><td width="50%" valign="top" style="padding-right:4mm">',
        '<h2>Kit</h2><ul>' + "".join(f"<li>{md(k)}</li>" for k in kit_list.summary_items(h, os_maps(h, E))) + "</ul>",
        '</td><td width="50%" valign="top">',
        '<h2>Stay safe</h2><ul>' + "".join(f"<li>{md(k)}</li>" for k in safety) + "</ul>",
        '</td></tr></table>',
        '<h2>Emergency</h2><p><b>Call 999.</b> Tell them the grid reference of the last checkpoint you passed.</p>',
        '<table width="100%" border="1" cellspacing="0" cellpadding="4">'
        + box("Emergency number", f'<span style="font-size:150%"><b>{html.escape(emergency)}</b></span>' if emergency else "")
        + box("Your leader's phone") + "</table>",
    ])

# ---------------------------------------------------------------- walk-to signs
COMPASS8 = ["NORTH", "NORTH-EAST", "EAST", "SOUTH-EAST", "SOUTH", "SOUTH-WEST", "WEST", "NORTH-WEST"]

def arrival_from(R, label, back_m=150):
    """Compass direction (8 points) teams come FROM as they reach the routing point `label`:
    the bearing from that point back to where the track was `back_m` earlier. None at the start.
    150 m is about what a checkpoint leader can see; further back picks up bends they can't."""
    full, cum = R["track"], R["_cum"]
    i = next(i for c, i in zip(R["checkpoints"], R["_cp_idx"]) if c["label"] == label)
    j = i
    while j > 0 and cum[i] - cum[j] < back_m: j -= 1
    return None if j == i else COMPASS8[round(brg(full[i], full[j]) / 45) % 8]

def sign_list(h, R=None):
    """One walk-to sign per leg, in route order. Each is shown at the leg's FROM checkpoint and
    gives the grid ref of its TO checkpoint. A place visited twice (shared_with) gets one sign per
    visit, labelled with the visit number and, given the route R, the direction teams arrive from."""
    cps = h["checkpoints"]; C = cpmap(h); out = []
    for a, b in zip(cps, cps[1:]):
        s = dict(at=a["id"], at_name=short(a), to=b["id"], grid_ref=b["grid_ref"], visit=None, arrive_from=None)
        o = a.get("shared_with")
        if o and o in C:
            s["visit"] = 1 if a["km"] <= C[o]["km"] else 2
            if R is not None: s["arrive_from"] = arrival_from(R, a["id"])
        out.append(s)
    return out

SIGN_CSS = """
  @page { size: A4 landscape; margin: 12mm; }
  body { font-family: "Liberation Sans", Arial, sans-serif; color: #111; margin: 0; }
  p { margin: 0; }
  .at { font-size: 20pt; color: #2d5a27; border-bottom: 2px solid #2d5a27; padding-bottom: 2mm; }
  .walk { font-size: 54pt; font-weight: bold; text-align: center; margin-top: 16mm; }
  .gref { font-family: "Liberation Mono", monospace; font-size: 112pt; font-weight: bold; text-align: center; white-space: nowrap; margin-top: 6mm; }
  .leg { font-size: 44pt; font-weight: bold; text-align: center; color: #2d5a27; margin-top: 6mm; }
  .visit { font-size: 24pt; text-align: center; background: #e8f0fb; margin-top: 6mm; padding: 2mm; }
  .foot { font-size: 12pt; color: #444; margin-top: 10mm; }
"""

def signs_html(h, signs):
    H = h["hike"]; date = H.get("date"); o = []
    for k, s in enumerate(signs):
        brk = ' style="page-break-before: always"' if k else ""
        o.append(f'<p class="at"{brk}>Show at <b>{s["at"]}</b>: {html.escape(s["at_name"])}</p>')
        o.append('<p class="walk">Walk to grid reference</p>')
        o.append(f'<p class="gref">{s["grid_ref"].replace(" ", "&nbsp;")}</p>')
        o.append(f'<p class="leg">{s["at"]} &rarr; {s["to"]}</p>')
        if s["visit"]:
            v = f'{"1st" if s["visit"] == 1 else "2nd"} visit'
            v += f': for teams arriving from the <b>{s["arrive_from"]}</b>' if s["arrive_from"] else ""
            o.append(f'<p class="visit">{v}</p>')
        foot = [html.escape(H["name"])] + ([f"Date: {html.escape(str(date))}"] if date else []) + [f"Sign {k+1} of {len(signs)}"]
        o.append(f'<p class="foot">{" · ".join(foot)}</p>')
    return (f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>Walk-to signs: {html.escape(H["name"])}</title>'
            f'<style>{SIGN_CSS}</style></head><body>\n' + "\n".join(o) + "\n</body></html>")

def build_signs(h, R, out_pdf, tmp):
    """Write the walk-to signs PDF; returns (pages, signs). One landscape A4 page per sign."""
    signs = sign_list(h, R)
    p = os.path.join(tmp, "signs.html"); open(p, "w").write(signs_html(h, signs))
    shutil.copy(soffice(p, tmp), out_pdf)
    return pages(out_pdf), len(signs)

# ---------------------------------------------------------------- PDF
def soffice(html_path, outdir):
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf:writer_web_pdf_Export", "--outdir", outdir, html_path],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.splitext(os.path.join(outdir, os.path.basename(html_path)))[0] + ".pdf"

def pages(pdf):
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", out).group(1))

def page_text(pdf, i):
    return subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout.strip()

def keep_pages(pdf, n, tmp):
    stem = os.path.join(tmp, os.path.basename(pdf)[:-4] + "_p%d.pdf")
    subprocess.run(["pdfseparate", "-l", str(n), pdf, stem], check=True)
    out = pdf[:-4] + "_trim.pdf"
    subprocess.run(["pdfunite", *[stem % i for i in range(1, n+1)], out], check=True)
    return out

def fit(name, title, body, budget, tmp, sizes=(9.4, 9.0, 8.6, 8.2, 7.8), quiet=False):
    """Convert body to PDF, shrinking the font until it fits `budget` pages."""
    for fs in sizes:
        p = os.path.join(tmp, f"{name}.html")
        open(p, "w").write(doc(title, body, fs))
        pdf = soffice(p, tmp); n = pages(pdf)
        while n > budget and len(page_text(pdf, n)) < 5: n -= 1      # trailing blank pages
        if n <= budget:
            return (keep_pages(pdf, n, tmp) if n < pages(pdf) else pdf), fs, True
    if not quiet: print(f"WARNING: section '{name}' still overflows {budget} page(s) at 7.8pt - shorten its text")
    return pdf, sizes[-1], False

A4 = (1240, 1754)  # 150 dpi

def _f(path, s):
    try: return ImageFont.truetype(path, s)
    except OSError: return ImageFont.load_default()

def _wrap(d, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur] if cur else lines

def fit_map(w, h, box_w, box_h):
    """(turn, scale) for a w x h map in a portrait box: turn only a long strip (over 2:1) and only if it grows."""
    upright = min(box_w/w, box_h/h); turned = min(box_w/h, box_h/w)
    return (True, turned) if w > 2*h and turned > upright else (False, upright)

def map_page(map_png, caption, title, out):
    pg = Image.new("RGB", A4, "white"); d = ImageDraw.Draw(pg); M = 70
    d.text((M, M), title, fill=GREEN, font=_f(FB, 34))
    d.line((M, M+48, A4[0]-M, M+48), fill=GREEN, width=3)
    im = Image.open(map_png); capf = _f(FR, 22)
    turn, _ = fit_map(im.width, im.height, A4[0]-2*M, A4[1]-2*M-150)   # decide before the caption grows
    if turn:   # a long linear route: turn the map anticlockwise, so the reader turns the page clockwise
        im = im.rotate(90, expand=True); caption += " Map turned sideways: NORTH is to the LEFT."
    cap = _wrap(d, caption, capf, A4[0]-2*M)
    top, bottom = M+70, A4[1]-M-len(cap)*30-10
    sc = min((A4[0]-2*M)/im.width, (bottom-top)/im.height)
    im = im.resize((int(im.width*sc), int(im.height*sc)), Image.LANCZOS)
    pg.paste(im, ((A4[0]-im.width)//2, top)); d.rectangle(((A4[0]-im.width)//2, top, (A4[0]+im.width)//2, top+im.height), outline="black", width=2)
    y = top + im.height + 14
    for line in cap: d.text((M, y), line, fill="black", font=capf); y += 30
    pg.save(out, resolution=150)

def streetview_pages(h, hd, out_prefix):
    sv = h["streetview"]; C = cpmap(h); idir = os.path.join(hd, sv.get("images_dir", "streetview"))
    locs = sv.get("locations", []); outs = []; M = 60; per = 5
    for k in range(0, len(locs), per):
        pg = Image.new("RGB", A4, "white"); d = ImageDraw.Draw(pg)
        d.text((M, M), "Checkpoint photos (Street View)", fill=GREEN, font=_f(FB, 34))
        d.line((M, M+48, A4[0]-M, M+48), fill=GREEN, width=3)
        d.text((M, M+58), "Dates vary, so vegetation, parking and signs may have changed. Each row looks N, E, S and W.",
               fill=(70, 70, 70), font=_f(FR, 20))
        y = M + 100; fm = _f(FR, 19); tw = A4[0] - 2*M
        def lines(t):   # wrap a caption to the page width (2 lines at most, then trim)
            out, cur = [], ""
            for wd in t.split():
                if d.textlength((cur + " " + wd).strip(), font=fm) <= tw: cur = (cur + " " + wd).strip()
                else: out.append(cur); cur = wd
            out.append(cur)
            if len(out) > 2: out = out[:2]; out[1] = out[1].rstrip(" ,;") + "…"
            return out
        page = locs[k:k+per]
        metas = [lines(f"{l.get('date', '')} · {l.get('source', '')}" + (f" · {l['caption']}" if l.get("caption") else "")) for l in page]
        over = sum(38 + 22*len(m) + 22 for m in metas)   # title, caption lines and the gap below each row
        w = min((A4[0]-2*M-3*12)//4, (A4[1] - M - y - over)//len(page))   # square images; shrink so every row fits
        for loc, meta in zip(page, metas):
            c0 = C[loc["checkpoints"][0]]
            ttl = f"{' / '.join(loc['checkpoints'])} – {short(c0)} – {c0['grid_ref']}"
            d.text((M, y), ttl, fill="black", font=_f(FB, 24))
            for i, ln in enumerate(meta): d.text((M, y+30+22*i), ln, fill=(70, 70, 70), font=fm)
            y += 38 + 22*len(meta)
            hh = 0
            for j, hd_ in enumerate(("000", "090", "180", "270")):
                im = Image.open(os.path.join(idir, f"{loc['prefix']}_h{hd_}.jpg")).convert("RGB")
                im = im.resize((w, int(im.height*w/im.width)), Image.LANCZOS); hh = im.height
                x = M + j*(w+12); pg.paste(im, (x, y))
                d.rectangle((x, y, x+34, y+30), fill=(255, 255, 255)); d.text((x+17, y+15), "NESW"[j], fill="black", font=_f(FB, 22), anchor="mm")
            y += hh + 22
        o = f"{out_prefix}_{k//per}.pdf"; pg.save(o, resolution=150); outs.append(o)
    return outs

# ---------------------------------------------------------------- GPX / map
def markers(h):
    ms = []
    for c in h["checkpoints"]:
        kind = "start" if c["id"] == "START" else "finish" if c["id"] == "FINISH" else "toilet" if c.get("toilets") else "cp"
        ms.append(dict(label=c["id"], lat=c["lat"], lon=c["lon"], kind=kind))
    for m in h.get("marshals") or []:
        ms.append(dict(label=m["id"], lat=m["lat"], lon=m["lon"], kind="marshal"))
    for l in h["legs"]:
        for d in l["directions"]:
            if d["id"].startswith("T") and "lat" in d:
                ms.append(dict(label=d["id"], lat=d["lat"], lon=d["lon"], kind="turn"))
    return ms

def map_caption(h):
    seen, bits = set(), []
    for c in h["checkpoints"]:
        if c["id"] in seen: continue
        o = c.get("shared_with"); ids = [c["id"]] + ([o] if o else [])
        if c["id"] == "START" and h["checkpoints"][-1]["grid_ref"] == c["grid_ref"]: ids = ["START", "FINISH"]
        seen.update(ids)
        lab = "S/F" if ids == ["START", "FINISH"] else "/".join(ids)
        bits.append(f"{lab} {short(c)} {c['grid_ref']}" + (" (toilets)" if c.get("toilets") else ""))
    for m in h.get("marshals") or []: bits.append(f"{m['id']} crossing marshal {short(m)} {m['grid_ref']}")
    turns = [d["id"] for l in h["legs"] for d in l["directions"] if d["id"].startswith("T") and "lat" in d]
    if turns: bits.append(f"{turns[0]}–{turns[-1]} turn points (see leg directions)")
    return "Route in red, arrows show direction. " + " · ".join(bits) + "."

def gpx(h, track, out):
    e = lambda s: html.escape(str(s))
    w, seen = [], set()
    for c in h["checkpoints"]:
        if c["grid_ref"] in seen: continue
        seen.add(c["grid_ref"])
        ids = [x["id"] for x in h["checkpoints"] if x["grid_ref"] == c["grid_ref"]]
        w.append(f'<wpt lat="{c["lat"]:.6f}" lon="{c["lon"]:.6f}"><name>{e("/".join(ids))} {e(short(c))}</name><desc>{e(c["grid_ref"])}</desc></wpt>')
    for m in h.get("marshals") or []:
        w.append(f'<wpt lat="{m["lat"]:.6f}" lon="{m["lon"]:.6f}"><name>{e(m["id"])} marshal {e(short(m))}</name><desc>{e(m["grid_ref"])}</desc></wpt>')
    for l in h["legs"]:
        for d in l["directions"]:
            if d["id"].startswith("T") and "lat" in d:
                w.append(f'<wpt lat="{d["lat"]:.6f}" lon="{d["lon"]:.6f}"><name>{e(d["id"])}</name><desc>{e(d["grid_ref"])} {e(re.sub(r"[*]", "", d["text"]))}</desc></wpt>')
    pts = "".join(f'<trkpt lat="{a:.6f}" lon="{b:.6f}"/>' for a, b in track)
    open(out, "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="hike-kit build_docs" xmlns="http://www.topografix.com/GPX/1/1">\n'
                         f'<metadata><name>{e(h["hike"]["name"])}</name></metadata>\n' + "\n".join(w)
                         + f'\n<trk><name>{e(h["hike"]["name"])}</name><trkseg>{pts}</trkseg></trk>\n</gpx>\n')

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("hike_dir"); ap.add_argument("--check", action="store_true")
    ap.add_argument("--refresh-osm", action="store_true")
    a = ap.parse_args(); hd = os.path.abspath(a.hike_dir)
    h = yaml.safe_load(open(os.path.join(hd, "hike.yaml"))); S = load_settings(); E = merged(h, S)
    R = get_route(h, hd, E, S, a.refresh_osm)
    add_climb(h, E, [tuple(p) for p in R["track"]])
    import os_sheets
    E["os_maps"] = os_sheets.text(os_sheets.for_hike(h, track=[tuple(p) for p in R["track"]]))
    err, warn = check(h, hd, E, R)
    import risk_assessment as RA  # imported here: it imports this module
    ra_base = RA.load_base(hd); e2, w2 = RA.check(h, ra_base); err += e2; warn += w2
    import briefing, staffing as SF
    if (h.get("outputs") or {}).get("checkpoint_briefing", True):
        try:
            e3, w3 = briefing.check(h, E, timings(h, E), marshal_timings(h, E), SF.names(hd, h["hike"]["slug"]), R)
        except Exception as e:  # bad hike data shows up in the errors above; don't hide them
            e3, w3 = [f"checkpoint briefing: {e!r}"], []
        err += e3; warn += w3
    import kit_list
    e5, w5 = kit_list.check(h, E["os_maps"]); err += e5; warn += w5
    if (h.get("route") or {}).get("climb_note"):
        warn.append("route.climb_note is no longer used: the climb is measured from OS Terrain 50 and added to every time; delete it")
    if (h.get("hike") or {}).get("map"):
        warn.append(f"hike.map is no longer used: the map sheets come from the route ({E['os_maps']}); delete it")
    import lic_pack
    if (h.get("outputs") or {}).get("lic_pack", True):
        try:
            e4, w4 = lic_pack.check(h, hd, E, timings(h, E), marshal_timings(h, E))
        except Exception as e:
            e4, w4 = [f"leader in charge pack: {e!r}"], []
        err += e4; warn += w4
    import scoring, joining
    if (h.get("outputs") or {}).get("score_sheets", True):
        e6, w6 = scoring.check(h, E, timings(h, E)); err += e6; warn += w6
    if (h.get("outputs") or {}).get("joining_instructions", True):
        try:
            e7, w7 = joining.check(h, hd, E, timings(h, E))
        except Exception as e:
            e7, w7 = [f"joining instructions: {e!r}"], []
        err += e7; warn += w7
    for x in err: print("ERROR:", x)
    for x in warn: print("WARN: ", x)
    T = timings(h, E)
    print("\nCP       km   leg   run   open  earliest planned" + ("  close" if "close" in T[0] else ""))
    for r in T:
        print(f"{r['id']:<7}{r['km']:5.2f} {r['leg_min']:4d} {hm(r['run_min']):>6} {hm(r['open']):>6} {hm(r['earliest']):>6} {hm(r['planned']):>6}"
              + (f" {hm(r['close']):>6}" if "close" in r else "") + (f"  (shared with {r.get('open_shared')})" if r.get("open_shared") else ""))
    if a.check or err:
        print("\nCHECK", "FAILED" if err else "OK"); sys.exit(1 if err else 0)

    slug = h["hike"]["slug"]; O = h.get("outputs") or {}
    track = [tuple(p) for p in R["track"]]
    map_png = os.path.join(hd, f"{slug}_map.png")
    render_map.render(track, markers(h), map_png); print("wrote", map_png)
    if O.get("gpx", True): gpx(h, track, os.path.join(hd, f"{slug}.gpx")); print("wrote", os.path.join(hd, f"{slug}.gpx"))
    staff = {}
    if O.get("staffing", True):  # editable sheet: names typed into it survive every rebuild
        import staffing
        sp, n, named = staffing.write(h, hd, E, T, marshal_timings(h, E), hm)
        print("wrote", sp, f"({n} people, {named} named)"); staff = staffing.names(hd, slug)
    emergency = staffing.emergency_number(hd, slug) if O.get("staffing", True) else ""
    if O.get("prewalk", True):  # editable pre-walk sheet: answers typed into it survive every rebuild
        import prewalk
        rows = staffing.roles(h, E, T, marshal_timings(h, E), hm) if O.get("staffing", True) else None
        n_named = len([k for k in staff if not k.startswith("removed:") and k != "EMG"]) if rows else None
        pw, n, done = prewalk.write(h, hd, staffing.people(rows) if rows else None, n_named)
        print("wrote", pw, f"({n} items to answer, {done} answered)")
        prewalk.to_pdf(pw, os.path.join(hd, f"{slug}_prewalk.pdf"), h["hike"]["name"])
        print("wrote", os.path.join(hd, f"{slug}_prewalk.pdf"))
    title = f"Scout Hike: {h['hike']['name']}"
    p1, p2, p4 = page_checkpoints(h, E, T, warn), page_legs(h, E, T), page_safety(h, E, T, staff)
    sv_on = bool((h.get("streetview") or {}).get("enabled"))
    tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        if O.get("leader_pack", True):
            parts = []
            pdf, fs, ok = fit("p1", title, p1, 1, tmp); parts.append(pdf); print(f"  p1: {fs}pt{'' if ok else ' OVERFLOW'}")
            # leg directions: one page if it fits at 8.2pt or larger, otherwise two pages
            pdf, fs, ok = fit("p2", title, p2, 1, tmp, sizes=(9.4, 9.0, 8.6, 8.2), quiet=True)
            if not ok:  # break between legs at the row half-way point so no table splits
                rows = [len(l["directions"]) + 2 for l in h["legs"]]; half, acc, k = sum(rows)/2, 0, 1
                for k, r in enumerate(rows, 1):
                    acc += r
                    if acc >= half: break
                pdf, fs, ok = fit("p2", title, page_legs(h, E, T, break_before=k+1), 2, tmp)
            parts.append(pdf); print(f"  p2: {fs}pt, {pages(pdf)} page(s){'' if ok else ' OVERFLOW'}")
            mp = os.path.join(tmp, "p3.pdf"); map_page(map_png, map_caption(h), f"Route map: {h['hike']['name']}", mp); parts.append(mp)
            pdf, fs, ok = fit("p4", title, p4, 1, tmp); parts.append(pdf); print(f"  p4: {fs}pt{'' if ok else ' OVERFLOW'}")
            if sv_on: parts += streetview_pages(h, hd, os.path.join(tmp, "p5"))
            out = os.path.join(hd, f"{slug}_leader_pack.pdf")
            subprocess.run(["pdfunite", *parts, out], check=True); print("wrote", out, f"({pages(out)} pages)")
        if O.get("team_card", True):
            pdf, fs, ok = fit("team_card", f"{h['hike']['name']}: Team card", team_card(h, E, emergency), 1, tmp, sizes=(11, 10.4, 9.8, 9.4, 9.0, 8.6))
            out = os.path.join(hd, f"{slug}_team_card.pdf"); shutil.copy(pdf, out)
            print("wrote", out, f"({fs}pt)")
        if O.get("signs", True):
            out = os.path.join(hd, f"{slug}_signs.pdf"); n, want = build_signs(h, R, out, tmp)
            print("wrote", out, f"({n} pages)" + ("" if n == want else f" WARNING: expected {want}, one per leg"))
        if O.get("checkpoint_briefing", True):
            out = os.path.join(hd, f"{slug}_checkpoint_briefing.pdf")
            n, want, bfs = briefing.build(h, E, T, marshal_timings(h, E), staff, R, out, tmp, emergency)
            print("wrote", out, f"({n} pages, {bfs}pt)" + ("" if n == want else f" WARNING: expected {want}, one per section"))
        if O.get("kit_list", True):
            out = os.path.join(hd, f"{slug}_kit_list.pdf")
            n, _, kfs = kit_list.build(h, E["os_maps"], out, tmp)
            print("wrote", out, f"({n} page{'s' if n != 1 else ''}, {kfs}pt)" + ("" if n == 1 else " WARNING: expected 1 page"))
        if O.get("lic_pack", True):
            out = os.path.join(hd, f"{slug}_lic_pack.pdf")
            n, want, lfs = lic_pack.build(h, hd, E, T, marshal_timings(h, E), out, tmp)
            print("wrote", out, f"({n} pages, {lfs}pt)" + ("" if n == want else f" WARNING: expected {want}, one per section"))
        if O.get("score_sheets", True):
            sp, mp = os.path.join(hd, f"{slug}_score_sheets.pdf"), os.path.join(hd, f"{slug}_master_points.pdf")
            (n, want, sfs), (m, _, mfs) = scoring.build(h, E, T, sp, mp, tmp)
            print("wrote", sp, f"({n} pages, {sfs}pt)" + ("" if n == want else f" WARNING: expected {want}, one per checkpoint"))
            print("wrote", mp, f"({m} page{'s' if m != 1 else ''}, {mfs}pt)" + ("" if m == 1 else " WARNING: expected 1 page"))
        if O.get("joining_instructions", True):
            out = os.path.join(hd, f"{slug}_joining_instructions.pdf")
            n, _, jfs = joining.build(h, hd, E, T, out, tmp)
            print("wrote", out, f"({n} page{'s' if n != 1 else ''}, {jfs}pt)" + ("" if n == 1 else " WARNING: expected 1 page"))
        if O.get("cover", True):
            import cover
            out = os.path.join(hd, f"{slug}_cover.pdf"); _, has_logo = cover.build(h, hd, out)
            print("wrote", out, "(with logo)" if has_logo else "(no logo: put logo.png in the workspace to add one)")
        if O.get("risk_assessment", True) and ra_base is not None:
            out = os.path.join(hd, f"{slug}_risk_assessment.pdf")
            print("wrote", out, f"({RA.build(h, hd, out, ra_base)} pages)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not O.get("map", True): os.remove(map_png)

if __name__ == "__main__":
    main()
