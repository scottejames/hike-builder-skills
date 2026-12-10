# Hike documentation style

This file defines exactly what **documentMyHike** produces and how it's written. `tools/build_docs.py` builds the layout from `hike.yaml`. The wording rules below apply to every text field in `hike.yaml`. That covers checkpoint locations, access notes, leader notes and leg directions, so the wording is right before the build runs. Edit this file to change the documents. If you change the page structure, update `build_docs.py` to match.

## Outputs (in the hike folder)

| File | Contents | Pages |
|---|---|---|
| `<slug>_leader_pack.pdf` | The leader pack, described below | 5 (4 without Street View; +1 when leg directions need 2 pages) |
| `<slug>_team_card.pdf` | One card. Print one per team | 1 |
| `<slug>_risk_assessment.pdf` | Event risk assessment: the group's base hazards plus this route's own risks (needs `risk-assessment.yaml` in the workspace) | 3–4, landscape |
| `<slug>_signs.pdf` | Walk-to grid reference signs: one per leg, shown at the checkpoint teams leave from | one per leg, landscape |
| `<slug>_checkpoint_briefing.pdf` | Staff briefing, then a page for each staffed place and each crossing marshal, with its site risk assessment | 1 + one per place + one per marshal |
| `<slug>_staffing.md` | Staffing sheet: one row per person needed, with columns for names, mobiles and notes that the user fills in | – |
| `<slug>.gpx` | Route track, checkpoints and turn points, for OS Maps import | – |
| `<slug>_map.png` | Contour map with checkpoint and turn markers | – |
| `streetview/` | 4 Street View images per checkpoint location (N, E, S, W) | – |

## Leader pack, page by page

1. **Checkpoints.** The page has, in order:
   - **Title:** "Scout Hike: <name>".
   - **Summary line:** area · distance in km (and miles) · circular or linear · bridleway % · road statement · which CP has the toilets · OS map.
   - **Checkpoint table:** CP · Grid ref · Location · Access for leaders · Leg · Leg time · Running total · Give team. The toilet row is shaded yellow and shared checkpoints are shaded blue. A total row ends the table.
   - **Timing note:** one line explaining the pace and the climb allowance.
   - **Leader-note boxes:** one blue box for each shared or foot-only checkpoint.
   - **Road crossings box:** every significant road crossing with grid ref, km, who supervises it (checkpoint leader or marshal), the marshal's in-place time and parking (rule 23).
   - **Verification box:** one orange box saying how the route was checked and what still needs checking on the day.
2. **Leg directions.** One page if it fits at 8.2 pt or larger, otherwise two pages (the pack then has 6 pages). One table per leg, with columns Point · Grid ref · km · Instruction. Each leg heading reads "Leg n: FROM → TO · x.x km · nn min · effort".
3. **Map.** The full-page map, with a caption naming each marker. A map more than twice as wide as it is tall (a long linear route) is turned sideways, and the caption says "NORTH is to the LEFT".
4. **Safety, kit, emergency, opening and closing times, checkpoint log.** Two columns. Safety, kit and emergency go on the left. Opening and closing times and the log go on the right.
5. **Street View photos.** One row per location: 4 images, looking N, E, S and W, each row with a title and the capture date and source. This page is included only when `streetview.enabled` is true.

Each section must fit its pages. The build script shrinks the font, down to a 7.8 pt minimum, before it lets a section overflow, and it reports any section that still overflows.

## Risk assessment (landscape)

- **Source:** the workspace `risk-assessment.yaml` (the group's base event RA, private) merged with the hike's `risk_assessment:` section. Built by `tools/risk_assessment.py`, which `build_docs.py` calls.
- **Header:** title, a route summary line with the nearest A&E, and boxes for person doing the RA, date, next review, event date and pre-walk date (blank when not set, to fill in by hand).
- **Event hazards:** every base hazard with who is at risk and its controls. The fourth column holds this route's notes (`changes.<hazard id>`), shaded yellow, pointing to the route risks.
- **Route-specific risks:** numbered R1, R2 and so on: hazard, who is at risk, controls. Name the place, the leg and the checkpoint. Cover roads walked and crossed, water, railways, foot-only checkpoints, exposure, steep ground, livestock, distance, and anything on the pre-walk list that affects safety.
- **Sign-off:** Leader in Charge, signature and date.

## Staffing sheet (Markdown)

Written by `tools/staffing.py` on every build (`outputs.staffing`, default true). One person per row:

- **LIC** leader in charge, at the event base.
- **BOOK** booking-in leader: runs the START, then books teams in at the finish.
- **FIN** finish leader.
- **CP1, CP2 …** one checkpoint leader per checkpoint. A shared checkpoint (e.g. CP1/CP3) is one row.
- **M1, M2 …** one crossing marshal per significant road crossing (rule 23). A checkpoint leader never doubles as a marshal.

Columns: ID · Role · Location · Grid ref · In place by · Until · Name · Mobile · Notes. Times match the leader pack's opening and closing times. The user edits Name, Mobile and Notes and writes under "## Planning notes". A rebuild keeps those (matched by ID); a role that disappears after a route change moves to "## Removed roles". Names filled in here appear in the leader pack's checkpoint log and on the website. The `.md` is the only local copy; `publish_site.py` renders it to a landscape PDF (`<slug>_staffing.pdf`) for the website at deploy time and never uploads the `.md`.

## Walk-to signs (landscape, one page per leg)

Big signs that the start and each checkpoint display, telling teams where to walk next. Built from the checkpoint list, so they always match the leader pack's "Give team" column. Turn them off with `outputs.signs: false`.

- **Top line:** "Show at <CP>: <short name>", so each leader can find their own sign.
- **Body:** "Walk to grid reference", then the next checkpoint's grid ref in very large bold monospace, then the leg ("CP1 → CP2") in green.
- **Place visited twice** (`shared_with`): one sign per visit, with a blue band reading "1st visit: for teams arriving from the NORTH". The direction is worked out from the last 150 m of the route before the checkpoint, and should agree with the leader note.
- **Footer:** hike name, the date when set, and "Sign n of N".

## Checkpoint briefing (portrait, one page per section)

The standard wording lives in `boilerplate/` at the top of the repo (see its README). Edit the wording there; `tools/briefing.py` only fills in each hike's values, so every hike's briefing reads the same. All pages use one font size, the largest at which every page fits.

- **Page 1, general briefing** (`checkpoint-briefing.md`): leader in charge (from the staffing sheet), before the day, on the day, welfare check, checkpoint kit, emergency. The challenge rules appear only when `checkpoint_challenges: true`. When no first start time is set, a line explains the +h:mm times.
- **One page per staffed place** (`checkpoint-page.md`): START, each checkpoint (a place visited twice is one page, "CP1 / CP3") and FINISH. Grid ref, what3words (from `tools/w3w.py`), where, parking, in place by and until (the same as the staffing sheet), the grid ref to give (the same as the signs; both visits for a shared place), staff name and mobile, toilet stop and foot-only notes, the **site risk assessment**, leader notes naming the place, and role notes for the start, the last checkpoint ("phone for your lift") and the finish.
- **Site risk assessment:** description, landowner, hazards, who is at risk, controls and comments from `site_ra`. The build adds what it knows: each supervised road crossing within `crossing_cover_m` of the place **along the route** (and who sees teams across), and "no vehicle access" for a foot-only place. Anything still unknown prints as an empty, taller box to fill in on the pre-walk.
- **One page per crossing marshal** (`marshal-page.md`): road, grid ref, parking, times, and the marshal's job.

## Team card (1 page)

- **Header:** title "<name>: Team card", with boxes for team name, team members and start time.
- **Start:** "START: <start name>, <grid ref>". This is the only route information on the card.
- **How it works:** "At each checkpoint the leader gives you the grid reference of the next one. Plot it, plan your route, then go."
- **Log table:** one row per checkpoint, with columns CP · Grid ref given to you · Time in · Time out · Leader initials. The rows are numbered but not named, so the card gives nothing away.
- **Kit list and safety rules:** in general terms, such as "you will cross roads: stop, gather, cross together".
- **Emergency:** 999, plus boxes for the leaders' phone numbers.
- **No map, route line, checkpoint names or directions.**

## Wording rules

- **Grid references:** always 6-figure, written `TQ 333 129` in bold monospace and never split across lines. A grid reference stands alone as an identifier; don't write "GR".
- **Distances:** km to 1 decimal place in tables. Summaries give km and miles, e.g. "9.4 km (5.9 miles)". Metres for anything under 1 km in directions, e.g. "about 150 m ahead".
- **Times:** leg times in whole minutes, e.g. "46 min". Running and planned times as h:mm offsets, e.g. "+0:46", or clock times once `teams.first_start` is set. Use the 24-hour clock.
- **Directions:** each instruction starts with a verb ("Turn", "Bear", "Follow", "Cross", "Take"). Turn words and compass words are in capitals and bold, e.g. **LEFT**, **RIGHT**, **STRAIGHT OVER**, **NORTH**. Name what teams will see: track type, woods, farm buildings, signs. Give one action per row, plus at most one "ignore side paths" note.
- **Road crossings:** always written as "**Cross <road name> together**", and repeated in the safety notes. At a significant road, say who supervises: "with marshal **M1**" or "watched by the CP3 leader".
- **Checkpoint location:** what the place is, plus the facilities there. Toilets in bold.
- **Access for leaders:** which road to arrive by and where to park. For a checkpoint reachable only on foot, start with "**On foot only:**" and give the walk-in distance and time from the nearest parking.
- **Uncertainty:** anything not confirmed by data or by the user ends with "check on the pre-walk". Every route is pre-walked, and the verification box lists these pre-walk checks. Never state opening hours, parking or gate details that haven't been verified.
- **Language:** British English, written plainly for adult leaders. Team cards are written for 10–14 year olds: short sentences, "you", no jargon.

## Colours and type

- **Body:** Liberation Sans 9.4 pt, which the build may shrink to 7.8 pt to fit. Headings are dark green, #2d5a27.
- **Shading:** toilet checkpoint #fff4c7 · shared or foot-only checkpoint #e8f0fb · verification box #fff7ed · total row #eeeeee.
- **Map markers:** start/finish green · toilet checkpoint orange · other checkpoints blue · crossing marshals purple (M1, M2 …) · turns white circles labelled T1, T2 and so on.
