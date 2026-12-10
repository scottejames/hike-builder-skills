#!/usr/bin/env python3
"""Front page for the printed packs: <slug>_cover.pdf, one portrait page.

Usage (build_docs.py runs it; this is for a quick look):
  cover.py HIKE_DIR

Logo (if any), the event title, the hike name, section and date, in large type, and nothing else.
- Logo: logo.png or logo.jpg in the workspace (the folder holding the hike folders). It is
  never in the repo: use only a logo your group is allowed to use. Without one the page is text only.
- Title: event.title in hike.yaml (e.g. "Training Hike"); without it, the hike name is the title.
- Date: hike.date, or "Date to be confirmed".
The cover is its own PDF, like every other document; put it in front of whichever pack you print.
"""
import sys; sys.dont_write_bytecode = True  # no __pycache__ next to the tools
import os, shutil
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import build_docs as B  # noqa: E402

LOGOS = ("logo.png", "logo.jpg", "logo.jpeg")
LOGO_H = 260     # logo height on the page, px at 150 dpi (about 44 mm)

def logo(hd):
    """The workspace logo file, or None."""
    ws = os.path.dirname(os.path.abspath(hd))
    return next((os.path.join(ws, n) for n in LOGOS if os.path.exists(os.path.join(ws, n))), None)

def lines(h):
    """[(text, size px, bold, colour, gap above px)] for the page, top to bottom."""
    H = h["hike"]; ev = h.get("event") or {}
    out = [(ev.get("title") or H["name"], 84, True, "black", 0)]
    if ev.get("title"): out.append((H["name"], 46, False, B.GREEN, 40))
    out.append((str(H["date"]) if H.get("date") else "Date to be confirmed", 70, True, "black", 140))
    if H.get("section"): out.append((H["section"], 34, False, "black", 30))
    return out

def build(h, hd, out_pdf, tmp=None):
    """Write the cover PDF (one A4 page drawn like the map page). Returns (pages, has logo)."""
    W, Hh = B.A4; M = 120
    pg = Image.new("RGB", B.A4, "white"); d = ImageDraw.Draw(pg)
    lp = logo(hd); y = 230
    if lp:
        im = Image.open(lp).convert("RGBA"); sc = min(LOGO_H / im.height, (W - 2*M) / im.width)
        im = im.resize((int(im.width*sc), int(im.height*sc)), Image.LANCZOS)
        pg.paste(im, ((W - im.width)//2, y), im); y += im.height
    y = max(y + 160, 640)
    for text, size, bold, colour, gap in lines(h):
        f = B._f(B.FB if bold else B.FR, size); y += gap
        for line in B._wrap(d, text, f, W - 2*M):
            d.text(((W - d.textlength(line, font=f)) / 2, y), line, fill=colour, font=f); y += int(size * 1.25)
    pg.save(out_pdf, resolution=150)
    return 1, bool(lp)

def main():
    import tempfile, yaml
    hd = os.path.abspath(sys.argv[1]); h = yaml.safe_load(open(os.path.join(hd, "hike.yaml")))
    tmp = tempfile.mkdtemp(prefix="hikedocs_")
    try:
        out = os.path.join(hd, f"{h['hike']['slug']}_cover.pdf")
        print("wrote", out, build(h, hd, out, tmp))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
