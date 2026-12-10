# Boilerplate

The standard wording for hike documents. Each file holds the text that is the same for every hike; `documentMyHike` fills in the hike's own details and builds the PDF. Edit the wording here, rebuild the hikes, and every document changes together.

| File | Used for |
|---|---|
| `checkpoint-briefing.md` | Page 1 of `<slug>_checkpoint_briefing.pdf`: the briefing every checkpoint leader and marshal reads |
| `checkpoint-page.md` | One page per staffed place: start, each checkpoint (a place visited twice is one page) and finish |
| `marshal-page.md` | One page per crossing marshal |

## Template syntax

Plain Markdown, plus:

- **`{{name}}`** puts in a hike value. A value that isn't known prints as a line to fill in by hand (in a table, as an empty taller box).
- **`{{#if name}} … {{/if}}`** keeps the text only when the value is set (true, or not empty). **`{{#unless name}} … {{/unless}}`** keeps it only when it isn't. They can sit inside a line or wrap whole lines, but can't be nested.
- Supported Markdown: `#` and `##` headings, `- ` bullets, blank-line paragraphs, `**bold**`, and tables (`| a | b |`). A table whose second line is `|---|---|` has a header row; without it, every row is a plain row.
- Grid references (`TQ 333 129`) are set in bold monospace automatically.

A value name the build doesn't know is an error, so a typo shows up in `build_docs.py --check`. The names each file can use are listed at the top of it.
