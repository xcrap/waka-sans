"""Protect the default a, k, t, y and R in the delivered font formats."""

import unittest
from itertools import product
from math import radians, tan
from unicodedata import normalize

import pathops
from fontTools.ttLib import TTFont

if __package__:
    from .test_numbers_ot import load_font
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from test_numbers_ot import load_font
    from test_shaping import STYLES, VARIABLE, outlines, shape


LETTERS = "aktyR"
WEIGHTS = (*range(100, 1001, 100), 560, 780)


def ink(font, char):
    return next(outlines(font, shape(font, char)))


def contours(font, char):
    union = pathops.simplify(ink(font, char))
    return sorted(union.contours, key=lambda c: c.area)


class LetterformTest(unittest.TestCase):
    def test_default_drawing(self):
        for style in STYLES:
            with self.subTest(style=style), TTFont(VARIABLE / style) as font:
                glyf = font["glyf"]
                slant = tan(radians(-font["post"].italicAngle))
                a, k, t, y, r = (glyf[name].coordinates for name in LETTERS)
                self.assertEqual((a[8][1], a[9][1]), (316, 352))
                self.assertEqual((k[10][1], k[11][1]), (96, 0))
                for i, j in ((8, 9), (11, 10)):
                    self.assertEqual(t[j][1], 672)
                    dx = (t[j][1] - t[i][1]) * slant
                    self.assertAlmostEqual(t[j][0] - t[i][0], dx, delta=1)
                self.assertEqual(len(y), 15)
                for i in (0, 1):
                    self.assertEqual(y[i][1], glyf["j"].coordinates[i][1])
                self.assertEqual(r[:22], glyf["P"].coordinates[:])
                self.assertEqual(r[23][1], 331)

    def test_variable_outlines(self):
        for style in STYLES:
            desktop = load_font(VARIABLE / style)
            web = load_font(VARIABLE.parent / "webfonts" / style.replace(".ttf", ".woff2"))
            text = "Waka Rota type á ã ą ķ ţ ť ỳ ý ŷ ÿ ỹ Ř Ŕ Ŗ"
            for w, o, g in product(WEIGHTS, (9, 14, 24, 40), (-100, 0, 100)):
                with self.subTest(style=style, weight=w, size=o, grade=g):
                    for font in (desktop, web):
                        font.set_variations({"wght": w, "opsz": o, "GRAD": g})

                    def run(font, sample):
                        buf = shape(font, sample)
                        return [(i.codepoint, p.x_advance, p.x_offset, p.y_offset)
                                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

                    self.assertEqual(run(desktop, text), run(web, text))
                    self.assertEqual(run(desktop, text), run(desktop, normalize("NFD", text)))
                    for char in LETTERS:
                        path = ink(desktop, char)
                        self.assertEqual(list(path), list(ink(web, char)), char)
                        contours = list(pathops.simplify(path).contours)
                        self.assertEqual(len(contours), 2 if char in "aR" else 1, char)
                        self.assertTrue(all(c.area > 20 for c in contours), char)
                    for pair in ("ks", "ķś", "Ąy", "ţý", "īỹ", "k⅞", "ŷī", "Rý", "ky", "ty"):
                        a, b = outlines(desktop, shape(desktop, pair))
                        overlap = pathops.op(a, b, pathops.PathOp.INTERSECTION)
                        self.assertEqual(overlap.area, 0, pair)
                    for base, accent in product("tţț", "\u0301\u030b\u0307"):
                        stem, mark = outlines(desktop, shape(desktop, base + accent))
                        self.assertGreater(mark.bounds[1] - stem.bounds[3], 25, base + accent)

    def test_static_exports(self):
        variables = [load_font(VARIABLE / name) for name in STYLES]
        for ext in ("ttf", "otf"):
            paths = sorted((VARIABLE.parent / ext).glob("*." + ext))
            self.assertEqual(len(paths), 20)
            for path in paths:
                with TTFont(path) as tt:
                    vf = variables[int(bool(tt["post"].italicAngle))]
                    vf.set_variations({"wght": tt["OS/2"].usWeightClass, "opsz": 14, "GRAD": 0})
                static = load_font(path)
                for char in LETTERS + "ãķţýŘ":
                    with self.subTest(file=path.name, char=char):
                        before = shape(vf, char).glyph_positions[0].x_advance
                        after = shape(static, char).glyph_positions[0].x_advance
                        self.assertAlmostEqual(before, after, delta=1)
                        # Allow for rounding to whole units and cubic conversion.
                        source, result = contours(vf, char), contours(static, char)
                        self.assertEqual(len(source), len(result))
                        for a, b in zip(source, result):
                            for x, y in zip(a.bounds, b.bounds):
                                self.assertAlmostEqual(x, y, delta=2)
                            self.assertAlmostEqual(a.area, b.area, delta=a.area * .04)


if __name__ == "__main__":
    unittest.main()
