#!/usr/bin/env python3
"""Hike data export: <slug>_hikedata.json, the hike data the hike check-in system (CheckingIn) loads.

Usage (build_docs.py writes it; this is for a quick look):
  hikedata.py HIKE_DIR        writes <slug>_hikedata.json (climb from the <slug>.gpx the build wrote)

Format (schema 1; CheckingIn docs/contracts.md section 1 is the contract):
  hike         {name, slug, date ("YYYY-MM-DD" or null), section}
  teams        {count, start_interval_min, first_start ("HH:MM" or null)}
  checkpoints  in route order, START first and FINISH last:
               {id, name, grid_ref, w3w, lat, lon, km, toilets, challenge}
               challenge follows build_docs.challenge_cps (all false when checkpoint_challenges is off)
  legs         one per consecutive pair of checkpoints: {from, to, km, walk_min, climb_min, allowed_min}
               taken from build_docs.timings, the same rows the leader pack and the score sheets use,
               so allowed_min is always the score sheet's time allowed (walk_min + climb_min).
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import datetime, json, os

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402

SCHEMA = 1

def _date(v):
    if not v: return None
    if isinstance(v, (datetime.date, datetime.datetime)): return v.strftime("%Y-%m-%d")
    return str(v)

def _hhmm(v):
    """first_start as "HH:MM". YAML may read an unquoted 09:30 as minutes (570)."""
    if v is None or v == "": return None
    if isinstance(v, int): return f"{v // 60:02d}:{v % 60:02d}"
    hh, mm = str(v).strip().split(":")[:2]
    return f"{int(hh):02d}:{int(mm):02d}"

def data(h, E, T):
    """The check-in record as a dict. T is build_docs.timings(h, E)."""
    H, teams = h["hike"], h.get("teams") or {}
    cps, ch, by = h["checkpoints"], set(B.challenge_cps(h)), {r["id"]: r for r in T}
    return {
        "schema": SCHEMA,
        "hike": {"name": H["name"], "slug": H["slug"], "date": _date(H.get("date")), "section": H.get("section")},
        "teams": {"count": teams.get("count"), "start_interval_min": teams.get("start_interval_min"),
                  "first_start": _hhmm(teams.get("first_start"))},
        "checkpoints": [{"id": c["id"], "name": c["name"], "grid_ref": c.get("grid_ref"), "w3w": c.get("w3w"),
                         "lat": c.get("lat"), "lon": c.get("lon"), "km": c["km"], "toilets": bool(c.get("toilets")),
                         "challenge": c["id"] in ch} for c in cps],
        "legs": [{"from": a["id"], "to": b["id"], "km": round(by[b["id"]]["leg_km"], 2),
                  "walk_min": by[b["id"]]["walk_min"], "climb_min": by[b["id"]]["climb_min"],
                  "allowed_min": by[b["id"]]["leg_min"]} for a, b in zip(cps, cps[1:])],
    }

def write(h, E, T, out):
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data(h, E, T), f, indent=2, ensure_ascii=False); f.write("\n")
    return out

def main():
    import yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    E = B.add_climb_from_gpx(h, hd, B.merged(h, B.load_settings()))
    print("wrote", write(h, E, B.timings(h, E), os.path.join(hd, f"{h['hike']['slug']}_hikedata.json")))

if __name__ == "__main__":
    main()
