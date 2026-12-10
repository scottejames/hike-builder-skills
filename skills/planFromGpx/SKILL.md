---
name: planFromGpx
description: Plan a scout checkpoint hike from a route someone has already drawn, given as a GPX file. Matches it to OpenStreetMap paths, checks it against hike-kit/rules.md, suggests checkpoints and fixes, and writes <workspace>/<slug>/hike.yaml for documentMyHike. Stops and says so if the GPX can't be followed on mapped paths.
disable-model-invocation: true
---

# Plan a hike from a GPX

Usage: `/planFromGpx <path/to/route.gpx> [slug]`. The route is the user's: keep to it. Apply the rules and **explain** every breach, with a suggested change, but change the line only when the user agrees.

This skill shares most of its steps with `/planAHike`. Read `skills/planAHike/SKILL.md` (in this repository, linked into the workspace's `.claude/skills/`) and follow the steps it names here. Work in the workspace, which is the current directory.

## Impossible means stop

If something can't be done as asked, say so plainly and **stop**. Never bend it to fit:
- `gpx_route.py` prints **NOT POSSIBLE** and exits with status 2 when part of the GPX is not on a path walkers may use in OpenStreetMap, a checkpoint is more than 200 m from the route, or the mapped paths don't join the way the GPX goes. Show the user its list of places (km, grid refs, reason) and stop. Don't re-route around the gap, don't raise `--tolerance` to get past it, and don't edit the GPX. The user decides what happens next (for example, fix the path in OpenStreetMap, or redraw that part of the route).
- The same goes for anything later in the plan: if a rule can't be met on this route, say which and why, rather than quietly changing the route.

## 0. Load the rules

As planAHike step 0: read `hike-kit/rules.md`, `known-huts.yaml` and `hike-kit/hike-template.yaml`.

## 1. Short interview

Use AskUserQuestion, at most 4 questions per call. The GPX already gives the area, distance and shape, so ask only:
- section (Scouts 10–14, Cubs, Explorers)
- number of teams and start interval (default 8 teams, 10 min apart)
- Street View checkpoint photos (yes by default; Google bills about 4 images per location)
- a slug, if not given (default: a short form of the start place name)

Write a draft `<slug>/hike.yaml` right away with `hike` and `brief`. Record the GPX file name in `brief.source_gpx` and the answers in `brief`. Never copy the GPX into the hike folder: `documentMyHike` writes `<slug>.gpx` there and would overwrite it.

## 2. Match the GPX to OpenStreetMap

Run `python3 hike-kit/tools/gpx_route.py <file.gpx> --osm <slug>/.osm --known-huts known-huts.yaml`.
- It fetches OSM around the track and prints `route.osm_bbox`: record it in `hike.yaml`.
- **NOT POSSIBLE:** stop (see above).
- Otherwise it prints ROUTING POINTS (START, shaping points, FINISH), the GPX waypoints with their km along the route, and CANDIDATE PLACES within 200 m of the route (road access, parking, toilets, huts, cafés and pubs) with km and % of the distance.

## 3. Check the route against the rules

Run `python3 hike-kit/tools/plan_route.py <slug>/.osm "<routing points>" --junctions` and read it as planAHike step 3.4 does: road metres, bridleway share, ROAD CONTACTS (rule 23: each needs a supervising adult), LOST-RISK and REVISIT junctions, and the climb.

## 4. Suggest checkpoints

Choose checkpoints along the route, in walking order:
- GPX waypoints first, when they are on the route and look like checkpoints (a name such as CP1, or a place).
- Then candidate places: the toilet checkpoint inside `toilet_window_pct` of the distance (rule 1), road-access points and car parks for vehicle checkpoints, REVISIT junctions as shared checkpoints, road contacts as checkpoints where that saves a marshal.
- Aim for legs of 40–50 min, as planAHike step 3.3 does.

Re-run `gpx_route.py` with `--checkpoints "CP1@lat,lon;CP2@lat,lon;..."` (in walking order; a place visited twice is listed twice). It places each checkpoint on the route and prints the new ROUTING POINTS. Then run `plan_route.py ... --junctions` again on them for the legs.

## 5. Explain breaches, suggest fixes

For each rule the route breaks, give:
- where it happens (km and grid ref), and which rule
- a suggestion: a checkpoint or marshal that meets it, or a nearby change to the line (try it with shaping points in `plan_route.py` and give the difference in km and minutes), or "keep it as an exception" with the reason it can't be avoided
- if no change can meet a MUST rule, say so: it can only be kept with the user's explicit OK (recorded in `brief.exceptions`)

Never apply a change to the line yourself: the user picks.

## 6. Preview, then ask

As planAHike step 4: write `<scratchpad>/candidate_A.yaml` with the routing points, checkpoints, rule_breaches (each with its suggestion), lost_risk, prewalk_checks and options, run `preview.py ... --open`, check page 1 fits, and ask the user to approve, adjust or try something else. Show a re-routed alternative as candidate B only when the user asks for one. Iterate until approved. Record each approved breach in `brief.exceptions` (with the words "toilet" or "guide" where planAHike says) and copy the prewalk_checks into `route.verification`.

## 7. Write hike.yaml, validate, clean up

Follow planAHike steps 5, 6 and 7 exactly: legs and directions from the DECISION POINTS, road crossings and marshals, leader notes, safety, emergency (looked up, never from memory), risk assessment, staffing, briefing, Street View; then `build_docs.py <slug> --check` until CHECK OK; then delete every working file so the hike folder holds only `hike.yaml` and `.osm/`. The user's GPX stays where it was.

**Done when:** `--check` prints CHECK OK, `hike.yaml` holds the full brief (with `brief.source_gpx`), the folder is clean, and you tell the user to run **/documentMyHike <slug>**.
