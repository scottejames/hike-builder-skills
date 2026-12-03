"""Map page: a very wide route map is turned sideways so it fills the portrait page.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import os, sys, tempfile, unittest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import build_docs  # noqa: E402


def red_box(pdf_png):
    """Bounding box (w, h) of the pure-red map area on a rendered page."""
    im = Image.open(pdf_png).convert("RGB")
    mask = im.point(lambda v: 255 if v > 200 else 0).split()[0]          # red channel high
    g = im.split()[1].point(lambda v: 255 if v < 60 else 0)               # green channel low
    from PIL import ImageChops
    box = ImageChops.multiply(mask, g).getbbox()
    return box[2] - box[0], box[3] - box[1]


class MapPage(unittest.TestCase):
    def render(self, w, h):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "map.png"); Image.new("RGB", (w, h), (255, 0, 0)).save(src)
            out = os.path.join(d, "p3.png")
            build_docs.map_page(src, "caption", "Route map", out)
            return red_box(out)

    def test_wide_map_is_turned_to_fill_the_page(self):
        bw, bh = self.render(4000, 1000)        # a long east-west linear route
        self.assertGreater(bh, bw)              # map runs down the page
        self.assertGreater(bh, 0.7 * build_docs.A4[1])

    def test_ordinary_map_stays_upright(self):
        bw, bh = self.render(1400, 1000)
        self.assertGreater(bw, bh)


if __name__ == "__main__":
    unittest.main()
