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
| `<slug>_lic_pack.pdf` | Leader-in-charge pack: contacts, safety information, search log | 3 |
| `<slug>_staffing.md` | Staffing sheet: one row per person needed, with columns for names, mobiles and notes that the user fills in | – |
| `<slug>_kit_list.pdf` | The kit list, the same for every hike (`boilerplate/kit-list.md`); only the OS map sheet is filled in | 1 |
| `<slug>_cover.pdf` | Front page: logo (if the workspace has one), event title, hike name, date, section. Put it in front of whichever pack you print | 1 |
| `<slug>_joining_instructions.pdf` | For parents and young people: where and when, distance, map, collecting, kit, safety | 1 |
| `<slug>_score_sheets.pdf` | A score sheet for each checkpoint after the start (each visit to a shared place has its own) and the finish | one per checkpoint |
| `<slug>_master_points.pdf` | Every team's totals and position, with the points available worked out | 1 |
| `<slug>_prewalk.md` / `.pdf` | Pre-walk sheet: only what is still unknown, to find out on the pre-walk. The user fills in the `.md`; the PDF is to print and carry. Not on the website | 2, landscape |
| `<slug>.gpx` | Route track, checkpoints and turn points, for OS Maps import | – |
| `<slug>_hikedata.json` | Hike data for the hike check-in system: hike, teams, checkpoints in route order (with challenge flags) and each leg's walk, climb and time allowed, the same time allowed as the score sheets (`tools/hikedata.py`, `outputs.hikedata`, default true) | – |
| `<slug>_map.png` | Contour map with checkpoint and turn markers | – |
| `streetview/` | 4 Street View images per checkpoint location (N, E, S, W) | – |

## Leader pack, page by page

1. **Checkpoints.** The page has, in order:
   - **Title:** "Scout Hike: <name>".
   - **Summary line:** area · distance in km (and miles) · circular or linear · bridleway % · road statement · which CP has the toilets · OS map.
   - **Checkpoint table:** CP · Grid ref · Location · Access for leaders · Leg · Leg time (walk + climb, e.g. "52 min / 42 + 10 climb") · Running total · Give team. The toilet row is shaded yellow and shared checkpoints are shaded blue. A total row ends the table.
   - **Timing note:** "How leg times are worked out": walking at 4 km/h (the planning pace, unchanged) plus 1 minute for every 10 m of climb; the route's total climb and the minutes it adds.
   - **Leader-note boxes:** one blue box for each shared or foot-only checkpoint.
   - **Road crossings box:** every significant road crossing with grid ref, km, who supervises it (checkpoint leader or marshal), the marshal's in-place time and parking (rule 23).
   - **Verification box:** one orange box saying how the route was checked and what still needs checking on the day.
2. **Leg directions.** One page if it fits at 8.2 pt or larger, otherwise two pages (the pack then has 6 pages). One table per leg, with columns Point · Grid ref · km · Instruction. Each leg heading reads "Leg n: FROM → TO · x.x km · nn m climb · nn min (nn walking + n for the climb) · effort".
3. **Map.** The full-page map, with a caption naming each marker. A map more than twice as wide as it is tall (a long linear route) is turned sideways, and the caption says "NORTH is to the LEFT".
4. **Safety notes, opening and closing times.** Two columns: the hike's safety notes on the left, opening and closing times and how they are worked out on the right. Kit is on the kit list, A&E and emergency contacts are in the leader-in-charge pack, and each team's times are on its team card and the score sheets, so none of them is repeated here.
5. **Street View photos.** One row per location: 4 images, looking N, E, S and W, each row with a title and the capture date and source. This page is included only when `streetview.enabled` is true.

Each section must fit its pages. The build script shrinks the font, down to a 7.8 pt minimum, before it lets a section overflow, and it reports any section that still overflows.

## Risk assessment (landscape)

- **Source:** the workspace `risk-assessment.yaml` (the group's base event RA, private) merged with the hike's `risk_assessment:` section. Built by `tools/risk_assessment.py`, which `build_docs.py` calls.
- **Header:** title, a route summary line with the A&E for young people, and boxes for person doing the RA, date, next review, event date and pre-walk date (blank when not set, to fill in by hand).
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
- **EMG** the emergency phone (not a person: Mobile is the number on the team cards, Name who carries it); **ITC** InTouch contact (the Purple Card's "designated InTouch contact": Group or District Lead Volunteer), on call; **LFA** lead first aider; **SR1, SR2** search & rescue drivers.

Columns: ID · Role · Location · Grid ref · In place by · Until · Name · Mobile · Notes. Times match the leader pack's opening and closing times. The user edits Name, Mobile and Notes and writes under "## Planning notes". A rebuild keeps those (matched by ID); a role that disappears after a route change moves to "## Removed roles". Names filled in here appear in the checkpoint briefing, the leader-in-charge pack and on the website. The `.md` is the only local copy; `publish_site.py` renders it to a landscape PDF (`<slug>_staffing.pdf`) for the website at deploy time and never uploads the `.md`.

## Kit list (1 page)

Wholly boilerplate: `boilerplate/kit-list.md`, built by `tools/kit_list.py` (`outputs.kit_list`, default true). The only hike value is the OS Explorer sheet, or sheets if the route crosses a sheet edge, looked up from the routed track by `tools/os_sheets.py` (see below). Sections: everyone wears, everyone carries, not allowed, each team carries. It must cover what the risk assessment promises (hi-vis, waterproofs and a spare warm layer, water, a team first aid kit, 2 survival bags, a phone with the emergency number). It is the only kit list: the joining instructions point to it, and no other document repeats it. There is no per-hike `kit:` list; `--check` warns if a hike still has one.

## Timings: walking pace plus climb (Naismith's rule)

**The base pace has not changed.** Every time in every document is worked out the same way:

> **time = walking time at the pace + 1 minute for every 10 m of climb**

- **Walking time** uses the paces in `rules.md`, exactly as before: 4 km/h planning (leg times, running total, "planned"), 5 km/h fastest (earliest arrival, opening times), 3 km/h slowest (latest arrival, closing times).
- **Climb** is added on top, the same for every pace: 1 minute for every 10 m of ascent on the leg (Naismith's rule). Going downhill adds nothing. A flat leg's time is unchanged.
- **Heights** come from OS Terrain 50 (Ordnance Survey open data, a height every 50 m), read by `tools/heights.py` from a cached download (`python3 hike-kit/tools/heights.py fetch`, 162 MB, once). The climb is measured every 25 m along the routed track; a rise counts once it reaches 3 m, so the grid's small ups and downs don't add up to a climb that isn't there. Half minutes round up (85 m → 9 min).
- **Opening, closing and marshal times** carry the climb from the start to that point, so a checkpoint after a big climb opens and closes later.
- **Every document says so:** the checkpoint table shows each leg as walk + climb, the leg headings give the climb in metres and minutes, page 4 starts with "Every time here is walking time plus 1 min for every 10 m of climb", and the planner and route preview show the same split.
- **Stops at checkpoints** are added after the checkpoint, never to the leg time: the toilet stop (`toilet_stop_min`) at the toilet checkpoint, and, when `checkpoint_challenges` is on, the challenge time (`challenge_stop_min`, 10 min for earliest and planned, 20 min for closing) at each challenge checkpoint. Where both happen, the longer one counts. The second visit to a shared place is a rest stop and adds nothing. Page 4 names every stop.
- There is no hand-written climb note any more (`route.climb_note` is retired; `--check` warns if a hike still has one).

## Scoring (score sheets and master points)

Built by `tools/scoring.py` from `boilerplate/score-sheet.md` and `master-points.md` (`outputs.score_sheets`, default true).

- **Hike points**, every leg: 20 if the time taken is no more than the time allowed, less 1 for each whole minute over, never below 0. **Time taken** = time in at this checkpoint − time out at the one before (both on the team card), so time stopped at checkpoints doesn't count. **Time allowed** = the leader pack's leg time (walking at the planning pace + Naismith climb).
- **Challenge points:** 0–20 at each challenge checkpoint (see Timings). A place visited twice runs its challenge on the first visit; the second visit scores hike points only.
- **Score sheet**, one page per checkpoint after the start and the finish: a short header (the leg scored there, its time allowed in h:mm as walk + climb, how to work out time taken, when it scores 0), then **one table**. Its first two columns are the ready reckoner for that leg: time taken, starting at the time allowed ("0:34 or less") and going up a minute a row, beside hike points from 20 down to 1. The other columns are a team per row: team no., arrival, departure, hike points, challenge points (only where a challenge runs) and signed. At least 20 rows, so the reckoner is complete; team numbers 1 to `teams.count` (1–20 when it isn't set).
- **Team card:** a team number box, and hike points and challenge points columns (a dash where no challenge runs, and on the finish row) with a totals row.
- **Master points** (1 page): points available, worked out as 20 × legs + 20 × challenge checkpoints, never typed in; the rules; a row per team for hike points, challenge points, total and position. Equal totals share a position.

## Front page (1 page)

`tools/cover.py` (`outputs.cover`, default true) draws one A4 page, like the map page: the logo, then the event title (`event.title`, else the hike name) in very large type, the hike name under it when there's an event title, the date (or "Date to be confirmed") and the section. Nothing else. The logo is `logo.png` or `logo.jpg` in the workspace (the folder holding the hike folders), never in the repo: use only a logo your group is allowed to use. Without one the page is text only and the build says so. The event title is a pre-walk Default.

## Joining instructions (1 page)

For parents and young people, from `boilerplate/joining-instructions.md`, built by `tools/joining.py` (`outputs.joining_instructions`, default true). Every value comes from the hike or the code the other documents use: start and finish names, grid refs and what3words; team start time and interval; finish times: the first team's earliest arrival, the last team's expected arrival (its start plus the page 4 Plan time) and the last team's latest, worst-case arrival (the same as page 4: slowest pace, longest stops); distance in km and miles and the climb; the OS map sheets; "phone when you leave the last checkpoint, about N minutes before the finish"; a pointer to the kit list file (the list itself is not repeated); the leader in charge and the emergency phone from the staffing sheet; medical needs and a photo notice. Without `teams.first_start`, times are given as "2 h 46 min after the first team starts" and `--check` warns. Map-reading difficulty (`event.difficulty`) and challenge theme (`event.challenge_theme`) print only when set; both are pre-walk Defaults. Leader-facing location and parking notes are left out.

## OS map sheets

Never typed in or guessed: there is no `hike.map` field (`--check` warns if a hike still has one). `tools/os_sheets.py` looks up every point of the routed track in the OS Explorer sheet index (from the `osgb` package, installed with `python3 -m pip install --user osgb`) and picks the fewest sheets that cover the whole route, using the current OL number where the index also holds an old one (OL11, not 122). The leader pack summary line, the kit list, the joining instructions and the website print the result. The website uses the hike's GPX track.

## Pre-walk sheet (Markdown, plus a PDF to carry)

Written by `tools/prewalk.py` on every build (`outputs.prewalk`, default true). It is the list of what to find out on the pre-walk, and it is kept **as small as possible**: anything with a sensible default is a default, not a question, and a **blank answer always means "fine as written" or "the default stands"**. Sections, each left out when empty:

- **People** (one line under the intro): the staffing headcount and how many are named. Names and mobiles go on the staffing sheet, never here.
- **Must answer** (no default): hike date, first team start, pre-walk date, and the number of teams if `teams.count` is null. A row goes once `hike.yaml` has the value.
- **Route checks:** every sentence that asks for a pre-walk check (matching "pre-walk", "not yet confirmed/arranged/booked", "unconfirmed", "not known" or "confirm before") in checkpoint `location` and `access`, marshal `access`, road crossing `note`, leg directions, `safety` and `route.verification`, in that order. Only the matching sentence is shown (with the sentence before it if it's a bare "Check on the pre-walk."; safety notes in full). A sentence already listed is not repeated. Risk assessment text, leader notes and the brief are never read: they repeat the same checks.
- **Each place:** one row per checkpoint place still without a `site_ra` (a shared or same-grid place, e.g. CP1/CP3 or START/FINISH, is one row): mobile signal, landowner, hazards. Blank means signal OK, landowner not recorded, nothing hazardous.
- **Challenges** (when `checkpoint_challenges` is on): one row per checkpoint that runs a challenge (every checkpoint except the start, the finish and the second visit to a shared place) and has no `challenge` yet: what teams do, and the kit the leader brings. It goes on that checkpoint's briefing page.
- **Defaults:** number of teams, start interval, checkpoint challenges (on in the template), and, while unset, RA assessor (the leader in charge), RA date (the pre-walk date) and next review (12 months after the RA date). Write in "Change to" only to change one.

A rebuild regenerates the rows but keeps every answer (matched by ID) and anything under "## Notes". An answer whose row has gone (the hike changed, or the value is now in `hike.yaml`) moves to "## Earlier answers"; the user deletes each once dealt with.

**Row IDs** are stable and say where the answer belongs in `hike.yaml`, so the event step (the future skill that turns a planned hike into an event) can write the answers back:

| ID | Goes to |
|---|---|
| `date`, `first_start`, `teams`, `interval` | `hike.date`, `teams.first_start`, `teams.count`, `teams.start_interval_min` |
| `prewalk_date`, `ra_assessor`, `ra_date`, `ra_review` | `risk_assessment.prewalk_date`, `.assessor`, `.date`, `.next_review` |
| `challenges` | `checkpoint_challenges` |
| `<CP>.location`, `<CP>.access` | that checkpoint's `location` / `access` (rewrite the sentence with what was found) |
| `<M>.access` | that marshal's `access` |
| `crossing.<supervisor>` (`.2`, `.3` … if one supervisor has several) | that `road_crossings` entry's `note` |
| `leg<n>.<point>` | leg n's direction row for that point |
| `safety<k>` | the k-th `safety` note |
| `route` | `route.verification` |
| `title`, `difficulty`, `theme` | `event.title` (front page), `event.difficulty`, `event.challenge_theme` (joining instructions) |
| `challenge.<CP>` | that checkpoint's `challenge` (Challenge) and `challenge_kit` (Kit) |
| `site.<ids>` (e.g. `site.CP1/CP3`) | `site_ra` of those checkpoints (Signal and Hazards → `hazards`, Landowner → `landowner`) |

## Walk-to signs (landscape, one page per leg)

Big signs that the start and each checkpoint display, telling teams where to walk next. Built from the checkpoint list, so they always match the leader pack's "Give team" column. Turn them off with `outputs.signs: false`.

- **Top line:** "Show at <CP>: <short name>", so each leader can find their own sign.
- **Body:** "Walk to grid reference", then the next checkpoint's grid ref in very large bold monospace, then the leg ("CP1 → CP2") in green.
- **Place visited twice** (`shared_with`): one sign per visit, with a blue band reading "1st visit: for teams arriving from the NORTH". The direction is worked out from the last 150 m of the route before the checkpoint, and should agree with the leader note.
- **Footer:** hike name, the date when set, and "Sign n of N".

## Checkpoint briefing (portrait, one page per section)

The standard wording lives in `boilerplate/` at the top of the repo (see its README). Edit the wording there; `tools/briefing.py` only fills in each hike's values, so every hike's briefing reads the same. All pages use one font size, the largest at which every page fits.

- **Page 1, general briefing** (`checkpoint-briefing.md`): leader in charge (from the staffing sheet), before the day, on the day, welfare check, checkpoint kit, emergency. The challenge rules appear only when `checkpoint_challenges: true`. When no first start time is set, a line explains the +h:mm times.
- **One page per staffed place** (`checkpoint-page.md`): START, each checkpoint (a place visited twice is one page, "CP1 / CP3") and FINISH. Grid ref, what3words (from `tools/w3w.py`), where, parking, in place by and until (the same as the staffing sheet), the grid ref to give (the same as the signs; both visits for a shared place), staff name and mobile, toilet stop and foot-only notes, **"Your challenge"** (what teams do and what the leader brings, from `challenge` / `challenge_kit`; empty boxes until the pre-walk; a place visited twice says its second visit is a rest stop), the **site risk assessment**, leader notes naming the place, and role notes for the start, the last checkpoint ("phone for your lift") and the finish.
- **Site risk assessment:** description, landowner, hazards, who is at risk, controls and comments from `site_ra`. The build adds what it knows: each supervised road crossing within `crossing_cover_m` of the place **along the route** (and who sees teams across), and "no vehicle access" for a foot-only place. Anything still unknown prints as an empty, taller box to fill in on the pre-walk.
- **One page per crossing marshal** (`marshal-page.md`): road, grid ref, parking, times, and the marshal's job.

## Scouts procedures are linked, never copied

The documents carry only what is unique to this event: names, mobiles, the emergency phone, places, times and how our own checkpoints run. Procedures the Scouts own are not repeated: emergencies (the Purple Card, scouts.org.uk/emergencies), reporting incidents and near misses (scouts.org.uk/safetyreporting) and safeguarding (the Yellow Card). Where a document needs them it links to them in one line. A copy would go out of date when the Scouts change the card; a link doesn't. Exception: the team card keeps "Call 999, give the grid reference", because it is the only instruction a team carries. `test_lic_pack.py` checks that no procedure wording creeps back into `boilerplate/` or page 4.

## Leader-in-charge pack (portrait, 3 pages)

Wording in `boilerplate/lic-*.md`; `tools/lic_pack.py` fills in the hike's values. One font size for all pages.

1. **Contacts:** the emergency phone number, then every role on the staffing sheet in its order, with name, mobile, where and times. Empty names and mobiles print as boxes to write in.
2. **Safety information:** links to the Scouts procedures, then who's on call (InTouch contact, lead first aider, search & rescue drivers), the places a vehicle can reach (checkpoints with vehicle access, each place once), the A&E for young people and the minor injuries unit. No procedure.
3. **Search log:** a blank form, one per missing team.

## Emergency care (A&E)

`emergency.hospital` is the nearest A&E **that treats under-17s** (some, like Princess Royal in Haywards Heath, are 17 and over), printed as "A&E for young people" in the leader-in-charge pack only (risk assessment responses refer to it by that name). `emergency.extra` holds the nearest minor injuries unit or urgent treatment centre, with hours and ages, and any note (e.g. a nearer adults-only A&E). Every fact comes from nhs.uk or the hospital trust's own pages, never from memory: `emergency.sources` lists them and `emergency.checked` gives the date. `--check` warns when either is missing or the check is over 12 months old. Don't repeat hospital details or drive times elsewhere in the hike (risk assessment responses point to "A&E for young people").

## Emergency number

The **EMG** row of the staffing sheet is the emergency phone: its Mobile is the number, its Name who carries it. Team cards, the checkpoint briefing and the leader-in-charge pack print the EMG number, or the leader in charge's mobile if EMG is empty, or a box to fill in.

## Team card (1 page)

- **Header:** title "<name>: Team card", with boxes for team number, team name, team members and start time.
- **Start:** "START: <start name>, <grid ref>". This is the only route information on the card.
- **How it works:** "At each checkpoint the leader gives you the grid reference of the next one. Plot it, plan your route, then go."
- **Log table:** one row per checkpoint, with columns CP · Grid ref given to you · Time in · Time out · Hike points · Challenge points · Leader initials, then a totals row (see Scoring). The rows are numbered but not named, so the card gives nothing away.
- **Emergency:** "Call 999, give the grid reference", then the emergency number from the staffing sheet.
- **Nothing else.** No map, route line, checkpoint names or directions, and no kit list or safety rules: the kit list goes out with the joining instructions and is checked before the start, and the safety notes are for leaders, on leader pack page 4. `--check` warns if a hike still has a `team_card.safety` list.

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
