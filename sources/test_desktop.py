"""Verify variable font selection and the optical-size origin."""

from pathlib import Path
import unittest

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
import uharfbuzz as hb

if __package__:
    from . import build
else:
    import build


ROOT = Path(__file__).resolve().parents[1]


def advances(path):
    font = hb.Font(hb.Face(path.read_bytes()))
    buf = hb.Buffer()
    buf.add_str("Reservas para São Miguel · Açores · 125 €")
    buf.guess_segment_properties()
    hb.shape(font, buf)
    return [p.x_advance for p in buf.glyph_positions]


def x_height(font, size):
    glyphs = font.getGlyphSet(location={"opsz": size})
    pen = BoundsPen(glyphs)
    glyphs["x"].draw(pen)
    return pen.bounds[3]


class DesktopTest(unittest.TestCase):
    def test_styles(self):
        seen = set()
        for path in build.FONTS["Variable"]:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                names, fvar = font["name"], font["fvar"]
                defaults = {a.axisTag: a.defaultValue for a in fvar.axes}
                self.assertEqual(defaults, {"wght": 400, "opsz": 14, "GRAD": 0})
                self.assertCountEqual(
                    [i.coordinates for i in fvar.instances],
                    [{"wght": w, "opsz": 14, "GRAD": 0} for w in range(100, 901, 100)],
                )
                mac = names.getName(4, 1, 0, 0).toUnicode()
                self.assertEqual(mac, build.FAMILY)
                self.assertEqual(names.getName(4, 3, 1, 0x409).toUnicode(),
                                 mac + " " + names.getDebugName(2))
                for instance in fvar.instances:
                    style = names.getDebugName(instance.subfamilyNameID)
                    ps = names.getDebugName(instance.postscriptNameID)
                    self.assertNotIn(ps, seen)
                    seen.add(ps)
                    static = ROOT / "fonts/ttf" / (ps + ".ttf")
                    with TTFont(static) as desktop:
                        self.assertEqual(mac + " " + style, desktop["name"].getDebugName(4))
                        self.assertEqual(instance.coordinates["wght"], desktop["OS/2"].usWeightClass)
                    if instance.coordinates == defaults:
                        self.assertEqual(ps, names.getDebugName(6))
                        self.assertEqual(advances(ROOT / path), advances(static))

    def test_optical_sizes(self):
        # A change to fvar alone would give the old 9 pt outlines at 14 pt.
        for path, source in zip(build.FONTS["Variable"], build.SOURCES):
            with TTFont(ROOT / path) as font, TTFont(ROOT / source) as original:
                axis = next(a for a in font["fvar"].axes if a.axisTag == "opsz")
                self.assertEqual((axis.minValue, axis.maxValue), (9, 40))
                for size in (9, 11, 14, 18, 24, 32, 40):
                    with self.subTest(path=path, size=size):
                        self.assertAlmostEqual(x_height(font, size),
                                               x_height(original, size), delta=1)
