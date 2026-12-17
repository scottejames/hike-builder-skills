# hikeBuilder

Claude Code skills for planning a **scout checkpoint hike** in Great Britain and producing its paperwork.

- **`/planAHike`** asks you about the area, distance, section, teams and toilet stop. It then designs a route on bridleways using OpenStreetMap data, checks it against your editable planning rules, and opens a **route preview PDF** (map, checkpoint table, rule breaches, pre-walk checks) for you to approve. The approved hike is saved as a single `hike.yaml`.
- **`/planFromGpx <route.gpx>`** starts from a route you have already drawn. It matches the GPX to OpenStreetMap paths, checks it against the same rules, suggests checkpoints, and for each rule it breaks says where and suggests a fix or an exception, then saves the same `hike.yaml`. If part of the GPX is not on a mapped path walkers may use, it says so and stops: it never re-routes to make the route fit.
- **`/documentMyHike`** turns that `hike.yaml` into:
  - **a leader pack PDF:** checkpoint table with 6-figure grid refs, leg-by-leg directions, a contour map, opening and closing times for staggered starts, safety and kit notes, and Street View photos of each checkpoint
  - **a one-page team card**
  - **walk-to grid reference signs**: one big landscape sign per leg for the start and each checkpoint to display, with separate signs for each visit to a place visited twice
  - **an event risk assessment PDF**: your group's base risk assessment (kept privately in the workspace as `risk-assessment.yaml`) plus the hazards unique to the route
  - **a checkpoint briefing**: one page every checkpoint leader and marshal reads, then a page for each checkpoint (times, grid ref to give, parking, site risk assessment, what to do at the start, last checkpoint and finish) and each marshal. The standard wording is in [`boilerplate/`](boilerplate/), so you edit it once for every hike
  - **a leader-in-charge pack**: contacts for everyone on the day, safety information (who is on call, where a vehicle can reach, A&E), and a blank search log. Procedures (emergencies, reporting, safeguarding) are the Scouts' own: the documents link to scouts.org.uk instead of copying them
  - **a staffing sheet** (`<slug>_staffing.md`): every person needed (leader in charge, InTouch contact, lead first aider, search & rescue drivers, booking-in leader who also runs the start, finish leader, one per checkpoint, one marshal per significant road crossing) with place and in-place time. You fill in names and mobiles; rebuilds keep them. The website gets a PDF of it
  - **a kit list** (one page): the same standard list for every hike, from [`boilerplate/kit-list.md`](boilerplate/kit-list.md), with the hike's OS map filled in
  - **a front page** for the printed packs: your logo (put `logo.png` in the workspace), the event title and the date
  - **joining instructions** (one page) for parents and young people: where and when, finish times, distance, map, collecting, kit and safety
  - **score sheets** (one per checkpoint, with a ready reckoner for its leg) and a **master points sheet**: 20 hike points a leg less 1 a minute over the time allowed, and up to 20 for each checkpoint challenge
  - **a pre-walk sheet** (`<slug>_prewalk.md`, with a PDF to print): only what is still unknown (date, start time, every "check on the pre-walk" note, signal and landowner at each place) with sensible defaults for everything else. A blank answer means fine as written; rebuilds keep your answers. Not published
  - **a GPX file** for OS Maps
  - **a hike data file** (`<slug>_hikedata.json`): the checkpoints, teams and each leg's time allowed (the same as on the score sheets), for loading into a hike check-in system that tracks teams on the day. Turn it off with `outputs.hikedata: false`
- **`/publishHikes`** (optional) publishes every documented hike to a small password-protected website on AWS Amplify Hosting, so other leaders can view the routes and download the packs. It needs the AWS CLI and a one-off setup described in [`skills/publishHikes/SKILL.md`](skills/publishHikes/SKILL.md).

The planning rules include toilets at halfway, no walking along roads, bridleways preferred, checkpoints a leader can drive to, and extra checkpoints where teams could get lost. They live in [`hike-kit/rules.md`](hike-kit/rules.md). The wording and layout of the documents is set in [`hike-kit/documentation-style.md`](hike-kit/documentation-style.md). Both files are yours to edit.

## How it fits together

```
hikeBuilder/            <- this repo (public)
  skills/planAHike/  skills/planFromGpx/  skills/documentMyHike/  skills/publishHikes/
  hike-kit/             tools, rules, style spec, templates, worked example
  boilerplate/          standard wording for documents (checkpoint briefing, leader-in-charge pack)
  install.sh

~/Projects/hiking/      <- your workspace (private, never pushed)
  .claude/skills/*  -> symlinks to hikeBuilder/skills/*
  hike-kit          -> symlink to hikeBuilder/hike-kit
  .mcp.json             the MCP servers this workspace uses (from templates/mcp.json)
  .env                  private workspace settings, e.g. the leaders' site (mode 600)
  known-huts.yaml       scout huts you can use
  <hike-name>/          one folder per hike: hike.yaml + its PDFs, GPX, map, photos
```

Your huts and hikes stay in the workspace. MCP servers are installed once, centrally, and only switched on where a `.mcp.json` names them:

```
~/.local/opt/mcp/<server>/   third-party MCP servers (cloned and built)
~/.local/bin/                refconv-mcp (uv tool install) and mcp-with-env
~/.config/mcp/.env           MCP API keys (mode 600)
~/.local/share/mcp/<server>/ files the servers write (Street View images, routes)
```
 A `git pull` in this repo updates every workspace linked to it.

## Install

### 1. System requirements

- [Claude Code](https://claude.com/claude-code)
- Python 3 with **PyYAML** and **Pillow**, plus **osgb** (`python3 -m pip install --user osgb`) for its OS Explorer sheet index, so the map sheets are looked up from the route rather than guessed
- **OS Terrain 50** heights (Ordnance Survey open data, free): `python3 hike-kit/tools/heights.py fetch` downloads it once (162 MB) into `~/.cache/hike-kit/`. Leg times are walking at 4 km/h **plus 1 minute for every 10 m of climb** (Naismith's rule), so hilly legs get the extra time they need
- **LibreOffice** (`soffice`), used headless to make the PDFs
- **poppler-utils** (`pdfunite`, `pdfseparate`, `pdftotext`, `pdfinfo`)
- **fontconfig** and the **Liberation Sans** font

| Platform | Install command |
|---|---|
| Fedora | `sudo dnf install python3-pyyaml python3-pillow libreoffice-writer poppler-utils liberation-sans-fonts fontconfig` |
| Debian / Ubuntu | `sudo apt install python3-yaml python3-pil libreoffice-writer poppler-utils fonts-liberation fontconfig` |
| macOS (Homebrew) | `brew install poppler fontconfig && brew install --cask libreoffice font-liberation && pip3 install pyyaml pillow` |
| All platforms | `python3 -m pip install --user osgb` |

### 2. Clone and link into a workspace

```sh
git clone https://github.com/scottejames/hike-builder-skills.git ~/Projects/hikeBuilder
~/Projects/hikeBuilder/install.sh ~/Projects/hiking     # the workspace folder; created if missing
```

`install.sh` links the skills and kit into the workspace and creates your private `.env`, `known-huts.yaml` and `.mcp.json`. It installs `~/.local/bin/mcp-with-env` and creates `~/.config/mcp/.env` if they don't exist yet. It also checks the requirements. Run it again at any time; it never overwrites your own files.

### 3. Add your API keys

Edit `~/.config/mcp/.env`. This is the only place MCP keys are kept; `mcp-with-env` loads it when Claude Code starts each server.

| Key | Needed for | Get one |
|---|---|---|
| `GOOGLE_MAPS_API_KEY` | Street View photos and coverage checks (refconv) | Google Cloud console: enable **Street View Static API**. Images are billed per request; the coverage check is free |
| `OS_API_KEY` | UK place search (os-maps, optional) | [OS Data Hub](https://osdatahub.os.uk/) (OS Names API) |

### 4. Install the MCP servers

Install the servers once, centrally. You don't register them with `claude mcp add`: the workspace's `.mcp.json` names them, so they only load when Claude Code runs in the workspace. Keys never go into `.mcp.json`, `~/.claude.json` or a server's own folder.

#### Required

| Name in `.mcp.json` | Repository | Used for | API key |
|---|---|---|---|
| `osm-nic` | [github.com/ni-c/osm-mcp](https://github.com/ni-c/osm-mcp) | Geocoding the start, scout huts near the route (`club=scout`), reverse geocoding, and walking-route cross-checks | none |
| `refconv` | [github.com/scottejames/RefConvMCP](https://github.com/scottejames/RefConvMCP) | OS grid reference conversion, Street View coverage checks and photos | `GOOGLE_MAPS_API_KEY` |

```sh
# osm-nic: clone and build (needs Node.js)
git clone https://github.com/ni-c/osm-mcp.git ~/.local/opt/mcp/ni-c-osm-mcp
cd ~/.local/opt/mcp/ni-c-osm-mcp && npm ci && npm run build

# refconv: install as a command in ~/.local/bin (needs uv)
uv tool install git+https://github.com/scottejames/RefConvMCP.git
```

#### Optional

| Name in `.mcp.json` | Repository | Used for | API key |
|---|---|---|---|
| `os-maps` | [github.com/mgrinstein/os-maps-mcp](https://github.com/mgrinstein/os-maps-mcp) | Ordnance Survey place-name search for UK villages, farms and hills | `OS_API_KEY` |

```sh
git clone https://github.com/mgrinstein/os-maps-mcp.git ~/.local/opt/mcp/os-maps-mcp
cd ~/.local/opt/mcp/os-maps-mcp
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python "mcp[cli]<2" httpx python-dotenv pyproj
```

If you skip it, delete the `os-maps` entry from your workspace `.mcp.json`.

#### Not needed

These were tried during development. The skills don't depend on them:

- **[vemonet/openroute-mcp](https://github.com/vemonet/openroute-mcp):** foot-hiking routing works, but each call returns about 25k tokens and `search_pois` fails. The kit's own router replaces it.
- **[jagan-shanmugam/open-streetmap-mcp](https://github.com/jagan-shanmugam/open-streetmap-mcp):** its OSRM "foot" routing returns car routes. Its Overpass calls also fail with HTTP 406 because they send no User-Agent.

Start Claude Code in the workspace once and approve the servers in `.mcp.json` when asked. Then `claude mcp list` (run in the workspace) should show them **Connected**.

### 5. Use it

```sh
cd ~/Projects/hiking && claude
> /planAHike                   # or: /planFromGpx path/to/route.gpx
> /documentMyHike <hike-name>
> /publishHikes                # optional: update the leaders' website
```

To try the worked example, copy `hike-kit/examples/ditchling-stanmer.yaml` to `~/Projects/hiking/ditchling-stanmer/hike.yaml` and run `/documentMyHike ditchling-stanmer`.

## Data sources and licences

- **Paths and facilities:** © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL), downloaded from the public Overpass API. Downloads are cached per hike and limited to occasional requests; please keep it that way.
- **Map tiles:** © [OpenTopoMap](https://opentopomap.org) (CC-BY-SA), cached locally under `hike-kit/.tilecache/`. Follow their tile usage policy.
- **Street View images:** © Google and photo contributors, fetched with your own key under Google's terms. They stay in your workspace and are not part of this repo.
- **Data accuracy:** routes and facilities come from community data. **Pre-walk every route.** The leader pack lists everything that still needs checking on the pre-walk.

## Licence

[MIT](LICENSE). The licence covers the code and documents in this repo. The map, OpenStreetMap and Street View data the tools download stay under their own licences (see above).
