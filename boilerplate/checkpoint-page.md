<!--
Values: hike_name, date, offsets, label (e.g. CP1 / CP3), name, grid_ref, w3w, location, access, open, close,
give (grid ref to hand out; both visits for a place visited twice), staff,
ra_description, ra_landowner, ra_hazards, ra_who, ra_controls, ra_comments,
notes (leader notes for this place), toilets, toilet_max (longest toilet stop, min), start, finish, last_cp, foot_only, walk_in,
interval (minutes between team starts), to_finish (walking time from the last checkpoint to the finish)
-->
# {{label}}: {{name}}

{{hike_name}}{{#if date}} · {{date}}{{/if}}{{#if offsets}} · times are from the first team's start{{/if}}

| | |
|---|---|
| **Grid reference** | {{grid_ref}} |
| **what3words** | {{w3w}} |
| **Where** | {{location}} |
| **Getting there and parking** | {{access}} |
| **In place by** | {{open}} |
| **Until** | {{close}} |
| **Give teams** | {{give}} |
| **Staff (name, mobile)** | {{staff}} |

{{#if toilets}}**Toilet stop:** teams may stop here for up to {{toilet_max}} min.{{/if}}

{{#if foot_only}}**On foot only:** allow about {{walk_in}} min to walk in, and leave early enough to be in place by your opening time.{{/if}}

## Site risk assessment

| | |
|---|---|
| **Description** | {{ra_description}} |
| **Landowner** | {{ra_landowner}} |
| **Hazards** | {{ra_hazards}} |
| **Who is at risk** | {{ra_who}} |
| **Controls** | {{ra_controls}} |
| **Comments** | {{ra_comments}} |

Empty boxes are filled in on the pre-walk.
{{#if notes}}
## Notes for this checkpoint (from the leader pack)

{{notes}}
{{/if}}{{#if start}}
## At the start

- Book each team in: team name, members, and two mobile numbers with ringers on full volume.
- Give each team its team card and point out the emergency section.
- Check each team has plotted the first grid reference and knows its route.
- Start teams {{interval}} min apart.
{{/if}}{{#if last_cp}}
## Last checkpoint

- Tell each team to phone for its lift as it leaves: the finish is about {{to_finish}} min away.
{{/if}}{{#if finish}}
## At the finish

- Collect every team card and note the finish time.
- Make sure every young person leaves with an adult who is expected to collect them. Never be alone with one young person.
- Phone the leader in charge when the last team is in.
{{/if}}
