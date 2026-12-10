# Boilerplate

The standard wording for hike documents (the checkpoint briefing, the leader-in-charge pack, the kit list, scoring and the joining instructions). Each file holds the text that is the same for every hike; `documentMyHike` fills in the hike's own details and builds the PDF. Edit the wording here, rebuild the hikes, and every document changes together.

| File | Used for |
|---|---|
| `checkpoint-briefing.md` | Page 1 of `<slug>_checkpoint_briefing.pdf`: the briefing every checkpoint leader and marshal reads |
| `checkpoint-page.md` | One page per staffed place: start, each checkpoint (a place visited twice is one page) and finish |
| `marshal-page.md` | One page per crossing marshal |
| `lic-contacts.md` | Leader in charge pack, page 1: the emergency phone and every role on the staffing sheet with names and mobiles |
| `lic-safety-plan.md` | Page 2: safety information: links to the Scouts procedures, who's on call, where a vehicle can reach, A&E |
| `lic-search-log.md` | Page 3: blank search log, one per missing team |
| `kit-list.md` | `<slug>_kit_list.pdf`: the full kit list (everyone wears, carries, not allowed, team kit). Only the map sheet changes per hike |
| `score-sheet.md` | `<slug>_score_sheets.pdf`: one page per checkpoint and the finish (a ready reckoner beside a row per team) |
| `master-points.md` | `<slug>_master_points.pdf`: points available, rules, every team's totals and position |
| `joining-instructions.md` | `<slug>_joining_instructions.pdf`: the one page for parents and young people |
| `kit-summary.md` | The short kit list on the team card and leader pack page 4 |

## No copied procedures

Wording here is only what's unique to our events. Never copy a Scouts procedure (the Purple Card, incident reporting, the Yellow Card) into a template: link to it (scouts.org.uk/emergencies, scouts.org.uk/safetyreporting). A test fails if known procedure wording appears.

## Template syntax

Plain Markdown, plus:

- **`{{name}}`** puts in a hike value. A value that isn't known prints as a line to fill in by hand (in a table, as an empty taller box).
- **`{{#if name}} … {{/if}}`** keeps the text only when the value is set (true, or not empty). **`{{#unless name}} … {{/unless}}`** keeps it only when it isn't. They can sit inside a line or wrap whole lines, but can't be nested.
- Supported Markdown: `#` and `##` headings, `- ` bullets, blank-line paragraphs, `**bold**`, and tables (`| a | b |`). A table whose second line is `|---|---|` has a header row; without it, every row is a plain row. Dashes of different lengths (`|--|------|`) set the column widths in proportion. An empty cell prints as a taller box to write in.
- Grid references (`TQ 333 129`) are set in bold monospace automatically.

A value name the build doesn't know is an error, so a typo shows up in `build_docs.py --check`. The names each file can use are listed at the top of it.
