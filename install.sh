#!/usr/bin/env bash
# Install the hikeBuilder skills into a workspace folder (default: ~/Projects/hiking).
#   ./install.sh [WORKSPACE]
# Creates symlinks back to this repo, so `git pull` here updates every workspace:
#   WORKSPACE/hike-kit                  -> REPO/hike-kit
#   WORKSPACE/.claude/skills/<skill>    -> REPO/skills/<skill>
# and creates your private files (never committed):
#   WORKSPACE/.env             API keys (mode 600), from hike-kit/env.example
#   WORKSPACE/known-huts.yaml  scout huts you can use, from hike-kit/known-huts.example.yaml
# and sets up the MCP servers for this workspace only (only files that don't exist yet):
#   WORKSPACE/.mcp.json        which servers to start, from templates/mcp.json
#   ~/.local/bin/mcp-with-env  starts a server with keys loaded, from hike-kit/bin/mcp-with-env
#   ~/.config/mcp/.env         MCP API keys (mode 600), from hike-kit/mcp.env.example
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
WS="${1:-$HOME/Projects/hiking}"
mkdir -p "$WS/.claude/skills"
WS="$(cd "$WS" && pwd)"

link() {  # link SRC DST, replacing an old symlink but never a real file or folder
  if [ -L "$2" ]; then ln -sfn "$1" "$2"
  elif [ -e "$2" ]; then echo "  skip: $2 exists and is not a symlink"; return
  else ln -s "$1" "$2"; fi
  echo "  linked $2"
}
echo "Workspace: $WS"
link "$REPO/hike-kit" "$WS/hike-kit"
for s in "$REPO"/skills/*/; do s="${s%/}"; link "$s" "$WS/.claude/skills/$(basename "$s")"; done

if [ ! -e "$WS/.env" ]; then
  (umask 077; cp "$REPO/hike-kit/env.example" "$WS/.env"); echo "  created $WS/.env - add your API keys"
fi
if [ ! -e "$WS/known-huts.yaml" ]; then
  cp "$REPO/hike-kit/known-huts.example.yaml" "$WS/known-huts.yaml"; echo "  created $WS/known-huts.yaml"
fi
if [ ! -e "$WS/.mcp.json" ]; then
  cp "$REPO/templates/mcp.json" "$WS/.mcp.json"; echo "  created $WS/.mcp.json"
fi
if [ ! -e "$HOME/.local/bin/mcp-with-env" ]; then
  mkdir -p "$HOME/.local/bin"; install -m 755 "$REPO/hike-kit/bin/mcp-with-env" "$HOME/.local/bin/mcp-with-env"
  echo "  installed ~/.local/bin/mcp-with-env"
fi
if [ ! -e "$HOME/.config/mcp/.env" ]; then
  (umask 077; mkdir -p "$HOME/.config/mcp"; cp "$REPO/hike-kit/mcp.env.example" "$HOME/.config/mcp/.env")
  echo "  created ~/.config/mcp/.env - add your API keys"
fi

echo "Checking requirements:"
ok=1
for c in python3 soffice pdfunite pdfseparate pdftotext pdfinfo fc-match; do
  if command -v "$c" >/dev/null; then echo "  ok   $c"; else echo "  MISSING $c"; ok=0; fi
done
for m in yaml PIL; do
  if python3 -c "import $m" 2>/dev/null; then echo "  ok   python: $m"; else echo "  MISSING python module: $m"; ok=0; fi
done
# osgb is read for its Explorer sheet data only (the kit has its own osgb.py, so don't import it by name)
if python3 -c "import importlib.util,sys,os; sys.path=[p for p in sys.path if p and os.path.realpath(p)!=os.path.realpath('hike-kit/tools')]; s=importlib.util.find_spec('osgb'); sys.exit(0 if s and os.path.exists(os.path.join(os.path.dirname(s.origin),'maps-explorer.txt')) else 1)" 2>/dev/null; then
  echo "  ok   python: osgb (OS Explorer sheet index)"
else echo "  MISSING python package osgb: python3 -m pip install --user osgb"; ok=0; fi
if [ -f "${XDG_CACHE_HOME:-$HOME/.cache}/hike-kit/terrain50/terr50_gagg_gb.zip" ]; then echo "  ok   OS Terrain 50 heights"
else echo "  MISSING OS Terrain 50 heights (for climb times): python3 hike-kit/tools/heights.py fetch"; ok=0; fi
if command -v fc-match >/dev/null && ! fc-match "Liberation Sans" | grep -qi liberation; then
  echo "  WARN Liberation Sans font not found (documents will use a fallback font)"
fi
# MCP servers named in .mcp.json (osm-nic and refconv are required, os-maps optional)
check() {  # check NAME PATH REQUIRED
  if [ -e "$2" ]; then echo "  ok   MCP server: $1"
  elif [ "$3" = required ]; then echo "  MISSING MCP server: $1 ($2, see README)"; ok=0
  else echo "  WARN optional MCP server not installed: $1 ($2)"; fi
}
check osm-nic "$HOME/.local/opt/mcp/ni-c-osm-mcp/dist/index.js" required
check refconv "$HOME/.local/bin/refconv-mcp" required
check os-maps "$HOME/.local/opt/mcp/os-maps-mcp/server.py" optional
[ "$ok" = 1 ] && echo "Done. Start Claude Code in $WS, approve the servers in .mcp.json, and run /planAHike." || echo "Install the missing items above (see README)."
