#!/usr/bin/env python3
"""Build a hike's kit list: <slug>_kit_list.pdf, one page, from boilerplate/kit-list.md.

Usage:
  kit_list.py HIKE_DIR        (build_docs.py also writes it on every build)

The kit list is the same for every hike; only the OS map sheet(s), worked out from the route by
os_sheets.py, are filled in.
Change the wording in boilerplate/kit-list.md (and the short version on the team card and leader
pack in boilerplate/kit-summary.md), never per hike.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import briefing  # noqa: E402

def ctx(h, maps):
    """maps: the OS map text from os_sheets.text(), e.g. 'OS Explorer OL11 Brighton & Hove'."""
    H = h["hike"]
    return dict(hike_name=H["name"], date=str(H["date"]) if H.get("date") else "", map=maps)

def summary_items(h, maps):
    """The short kit list as items, for the team card and the leader pack."""
    text = briefing.render(briefing.load("kit-summary.md"), ctx(h, maps))
    return [l[2:].strip() for l in text.splitlines() if l.startswith("- ")]

def check(h, maps):
    err, warn = [], []
    try:
        for name in ("kit-list.md", "kit-summary.md"): briefing.render(briefing.load(name), ctx(h, maps))
    except KeyError as e:
        err.append(f"boilerplate: {name} uses {{{{{e.args[0]}}}}}, which the build doesn't supply")
    except FileNotFoundError as e:
        err.append(f"boilerplate: missing {e.filename}")
    if h.get("kit"):
        warn.append("kit: in hike.yaml is no longer used (the kit list is boilerplate/kit-list.md); delete it")
    return err, warn

def build(h, maps, out_pdf, tmp):
    body = briefing.to_html(briefing.render(briefing.load("kit-list.md"), ctx(h, maps)))
    return briefing.build_pages(f"Kit list: {h['hike']['name']}", [body], out_pdf, tmp, prefix="kit",
                                sizes=(11, 10.5, 10.0, 9.4, 9.0))

def main():
    import tempfile, shutil, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        out = os.path.join(hd, f"{h['hike']['slug']}_kit_list.pdf")
        import os_sheets
        print("wrote", out, build(h, os_sheets.text(os_sheets.for_hike(h, hd)), out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
