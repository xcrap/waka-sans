"""Grade changes stroke thickness without changing layout."""

from itertools import product
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont
import pathops

if __package__:
    from .build import FONTS
    from .test_numbers_ot import load_font
    from .test_shaping import outlines, shape
else:
    from build import FONTS
    from test_numbers_ot import load_font
    from test_shaping import outlines, shape


ROOT = Path(__file__).resolve().parents[1]
VARIABLES = FONTS["Variable"] + FONTS["Web"]


def layout(font, text, **features):
    run = shape(font, text, **features)
    return [(g.codepoint, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for g, p in zip(run.glyph_infos, run.glyph_positions)]


class GradeTest(unittest.TestCase):
    def test_metadata(self):
        for path in VARIABLES:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                axis = next(a for a in font["fvar"].axes if a.axisTag == "GRAD")
                self.assertEqual((axis.minValue, axis.defaultValue, axis.maxValue), (-100, 0, 100))
                self.assertEqual(font["name"].getDebugName(axis.axisNameID), "Grade")
                stat = font["STAT"].table
                index = [a.AxisTag for a in stat.DesignAxisRecord.Axis].index("GRAD")
                self.assertTrue(any(v.Format == 1 and v.AxisIndex == index
                                    and v.Value == 0 and v.Flags & 2
                                    for v in stat.AxisValueArray.AxisValue))
        for path in FONTS["TTF"] + FONTS["OTF"]:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                self.assertNotIn("fvar", font)

    def test_stroke_joins(self):
        for path in VARIABLES:
            font = load_font(ROOT / path)
            for weight, size, grade in product((100, 125, 400, 1000), (9, 14, 24, 40), (-100, 0, 100)):
                font.set_variations(dict(wght=weight, opsz=size, GRAD=grade))
                for char, ink in zip("₹a5s€", outlines(font, shape(font, "₹a5s€"))):
                    with self.subTest(path=path, weight=weight, size=size, grade=grade, char=char):
                        self.assertEqual(len(list(pathops.simplify(ink).contours)), 2 if char == "a" else 1)

    def test_widths_and_ink(self):
        # Include composites, marks, discretionary features and tight kerning.
        for path in VARIABLES:
            font = load_font(ROOT / path)
            count = font.face.glyph_count
            def metrics():
                return ([font.get_glyph_h_advance(i) for i in range(count)],
                        font.get_font_extents("ltr"),
                        layout(font, "Waka · Projetos · Azores · Táxi · A\u0303 · O\u0328 · ⇧⌘P"),
                        layout(font, "12′30″ · 21st · −5 °C · (PDL) · Ílhavo",
                               ss01=True, ss02=True, ordn=True, zero=True, case=True),
                        layout(font, "08:00–09:00 AZ-07 17/32", tnum=True, frac=True))
            for weight, size in product((100, 300, 400, 525, 700, 900, 1000), (9, 14, 24, 40)):
                with self.subTest(path=path, weight=weight, size=size):
                    loc = {"wght": weight, "opsz": size}
                    font.set_variations(loc)
                    neutral = metrics()
                    ink = []
                    for grade in (-100, -50, 0, 50, 100):
                        font.set_variations(dict(loc, GRAD=grade))
                        self.assertEqual(metrics(), neutral)
                        ink.append(sum(p.area for p in outlines(font, shape(font, "Waka Sans 5€"))))
                    self.assertTrue(all(b > a for a, b in zip(ink, ink[1:])), ink)
