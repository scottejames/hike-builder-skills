# Hike kit

The tools, rules and templates behind the **/planAHike**, **/planFromGpx**, **/documentMyHike** and **/publishHikes** skills. For installation and the MCP servers they need, see the [project README](../README.md).

- **/planAHike** interviews you, designs and checks a route, shows you a route preview, then writes `<workspace>/<slug>/hike.yaml`.
- **/planFromGpx** does the same from a GPX route you already have: it keeps to your line, explains each rule breach with a suggested fix, and stops with NOT POSSIBLE if the GPX leaves OpenStreetMap paths walkers may use.
- **/documentMyHike** reads a `hike.yaml` and builds the leader pack PDF, the team card, the walk-to signs, the checkpoint briefing, the leader-in-charge pack, the risk assessment PDF, the kit list, the staffing sheet, the pre-walk sheet, a GPX file, the map and, if enabled, Street View photos.
- **/publishHikes** puts every documented hike on the leaders' password-protected website.

## Files you edit

| File | What it controls |
|---|---|
| `../boilerplate/*.md` | The standard wording of the checkpoint briefing and leader-in-charge pack; each hike fills in its own details |
| `rules.md` | Planning rules (MUST / SHOULD) and the numbers the scripts use: paces, leg times, toilet window, opening and closing margins |
| `documentation-style.md` | Exactly what the documents contain and how they're worded |
| `<workspace>/known-huts.yaml` | Scout huts you have access to (started from `known-huts.example.yaml`; kept out of the repo) |
| `<workspace>/risk-assessment.yaml` | Your group's base event risk assessment; each hike adds its own route risks (kept out of the repo) |
| `hike-template.yaml` | The `hike.yaml` format, annotated |

## Tools (`tools/`)

| Script | Purpose |
|---|---|
| `osm_fetch.py --around LAT,LON --radius-km 4 --out DIR/.osm [--refresh]` | Fills the OSM cache from Overpass, with mirrors and retries. It re-fetches when the cache is missing, stale, or covers a different area |
| `facilities.py DIR/.osm` | Lists scout huts, toilets, parking, cafés and water, plus points where bridleways meet roads, with grid refs |
| `plan_route.py DIR/.osm "START@..;CP1@..;FINISH@.." --junctions` | Bridleway-preferring router. Reports legs, surfaces, decision points and lost-risk. Saves nothing |
| `gpx_route.py ROUTE.gpx --osm DIR/.osm [--checkpoints "CP1@..;CP2@.."]` | Matches a GPX to OSM paths and prints the routing points that reproduce it, its waypoints and candidate checkpoint places along it. Prints NOT POSSIBLE (exit 2) where the GPX leaves paths walkers may use, or a checkpoint is off the route |
| `render_map.py DIR/.osm "points" out.png` | Quick contour map of a set of routing points |
| `preview.py DIR candidate.yaml --open` | 2-page route preview PDF (table, breaches, pre-walk checks, map) shown before any route decision |
| `osgb.py LAT,LON` | 6-figure OS grid reference |
| `build_docs.py DIR [--check] [--refresh-osm]` | Re-routes from `hike.yaml`, validates it, and builds all outputs |
| `risk_assessment.py DIR [--check]` | Builds the event risk assessment PDF from the workspace base RA plus the hike's `risk_assessment:` section (`build_docs.py` runs it) |
| `w3w.py DIR [--refresh]` | Fills in each checkpoint's what3words address in `hike.yaml` from its lat/lon (key `W3W_API_KEY` in `<workspace>/.env`; at most 4 requests a second, one per distinct place; each answer checked) |
| `lic_pack.py DIR` | Builds the leader-in-charge pack PDF (contacts, safety information, search log) from `boilerplate/lic-*.md` (`build_docs.py` runs it) |
| `briefing.py DIR` | Builds the checkpoint briefing PDF from the `boilerplate/` templates and the hike's values (`build_docs.py` runs it) |
| `scoring.py DIR` | Builds the score sheets and master points PDFs from `boilerplate/score-sheet.md` and `master-points.md` (`build_docs.py` runs it) |
| `hikedata.py DIR` | Writes `<slug>_hikedata.json` for the hike check-in system: checkpoints, teams and leg times allowed, taken from the same timings as the score sheets (`build_docs.py` runs it) |
| `cover.py DIR` | Draws the front page PDF: workspace `logo.png` if present, event title, date (`build_docs.py` runs it) |
| `joining.py DIR` | Builds the joining instructions PDF from `boilerplate/joining-instructions.md` (`build_docs.py` runs it) |
| `kit_list.py DIR` | Builds the kit list PDF from `boilerplate/kit-list.md`, filling in only the map sheet (`build_docs.py` runs it) |
| `heights.py fetch` / `heights.py DIR` | Downloads OS Terrain 50 once into `~/.cache/hike-kit/`; prints the climb on each leg. Every leg time is walking at the pace + 1 min per 10 m of climb (Naismith's rule) |
| `prewalk.py DIR` | Writes the pre-walk sheet `<slug>_prewalk.md` (and `build_docs.py` also prints `<slug>_prewalk.pdf`), keeping answers already filled in (`build_docs.py` runs it) |
| `staffing.py DIR` | Writes the staffing sheet `<slug>_staffing.md`, keeping names, mobiles and notes already filled in (`build_docs.py` runs it) |
| `publish_site.py [--out DIR] [--deploy]` | Builds the leaders' website from every documented hike; `--deploy` uploads it to AWS Amplify (settings in `<workspace>/.env`) |
| `bin/mcp-with-env CMD...` | Starts an MCP server with keys from `~/.config/mcp/.env` (see `mcp.env.example`); `install.sh` copies it to `~/.local/bin` |

## Rebuilding a hike by hand

```
python3 hike-kit/tools/build_docs.py <slug> --check
python3 hike-kit/tools/build_docs.py <slug>
```

Map tiles are cached in `hike-kit/.tilecache/`. The cache is safe to delete.

## Tests

```
python3 -m unittest discover -s hike-kit/tests
```

## Worked example

`examples/ditchling-stanmer.yaml` is a complete 9.4 km hike on the South Downs. To build it, copy it to `<workspace>/ditchling-stanmer/hike.yaml` and run `build_docs.py ditchling-stanmer`. The OSM cache is fetched automatically. Street View is enabled in the example, so either fetch the photos with /documentMyHike or set `streetview.enabled: false`.

## What lives in a hike folder

Keep only material a person adjusts or reads:
- **`hike.yaml`:** the single source. The route line is re-routed from `route.routing_points` on every run and is never stored.
- **`streetview/`:** fetched photos, which cost money to re-fetch.
- **`.osm/`:** a disposable OpenStreetMap cache, re-fetched from `route.osm_bbox` when it's missing, older than `osm_cache_max_age_days`, or covers a different area.
- **Outputs:** the leader pack PDF, the team card PDF, the walk-to signs PDF, the checkpoint briefing PDF, the leader-in-charge pack PDF, the risk assessment PDF, the kit list PDF, the cover, the joining instructions PDF, the score sheets and master points PDFs, the pre-walk PDF, the GPX file, the check-in JSON and the map PNG.
- **`<slug>_staffing.md`:** the staffing sheet. It's generated, but you fill in names and mobiles and rebuilds keep them, so treat it as source.
- **`<slug>_prewalk.md`:** the pre-walk sheet, likewise: answers typed into it are kept. `<slug>_prewalk.pdf` is its printable copy.

