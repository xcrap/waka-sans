"""Check the new Latin forms and orphan mark rendering in the exported fonts."""

import unittest
from itertools import product
from pathlib import Path
from unicodedata import normalize

import pathops

if __package__:
    from .build import FAMILY_FILES
    from .test_numbers_ot import load_font
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from build import FAMILY_FILES
    from test_numbers_ot import load_font
    from test_shaping import STYLES, VARIABLE, outlines, shape


ROOT = Path(__file__).resolve().parents[1]
ACCENTED = "ǍǎǓǔǦǧȞȟǨǩǮǯǾǿŜŝ"
VISIBLE = ACCENTED + "ǤǥŦŧƷʒſʻ◌"


class CoverageTest(unittest.TestCase):
    def test_release_coverage(self):
        for filename in FAMILY_FILES:
            with self.subTest(filename=filename):
                font = load_font(ROOT / filename)
                run = shape(font, VISIBLE)
                ids = [g.codepoint for g in run.glyph_infos]
                self.assertEqual(ids, [font.get_nominal_glyph(ord(c)) for c in VISIBLE])
                self.assertNotIn(0, ids)
                self.assertEqual(len(set(ids)), len(VISIBLE))
                for char, path in zip(VISIBLE, outlines(font, run)):
                    self.assertGreater(path.area, 0, char)
                for separator in ("\u2028", "\u2029"):
                    run = shape(font, separator)
                    self.assertGreater(run.glyph_infos[0].codepoint, 0)
                    self.assertEqual(run.glyph_positions[0].x_advance, 0)
                    self.assertEqual(next(outlines(font, run)).area, 0)

    def test_accents_and_strokes(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size, grade in product((100, 300, 400, 560, 800, 1000),
                                               (9, 14, 32, 40), (-100, 0, 100)):
                font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                with self.subTest(style=style, weight=weight, size=size, grade=grade):
                    for char in ACCENTED:
                        raw = normalize("NFD", char)
                        base = shape(font, raw[0])
                        run = shape(font, raw)
                        self.assertEqual([g.codepoint for g in run.glyph_infos],
                                         [font.get_nominal_glyph(ord(char))], char)
                        self.assertAlmostEqual(run.glyph_positions[0].x_advance,
                                               base.glyph_positions[0].x_advance, delta=1, msg=char)
                        accent = list(next(outlines(font, run)).contours)[-1]
                        body = next(outlines(font, base))
                        self.assertGreater(accent.bounds[1], body.bounds[3], char)
                    for char in "ǤǥŦŧƷʒſ":
                        path = next(outlines(font, shape(font, char)))
                        simple = pathops.simplify(path)
                        self.assertEqual(len(list(simple.contours)), 2 if char == "ǥ" else 1, char)
                        if char in "Ʒʒſ":
                            self.assertAlmostEqual(simple.area, path.area, delta=3, msg=char)
                        else:
                            # The bar actually crosses the stem.
                            self.assertGreater(path.area, simple.area, char)
                        if char == "ʒ":
                            self.assertLess(path.bounds[1], -190)

    def test_dotted_circle(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size, grade in product((100, 400, 700, 1000), (9, 14, 40), (-100, 100)):
                font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                with self.subTest(style=style, weight=weight, size=size, grade=grade):
                    circle = next(outlines(font, shape(font, "◌")))
                    self.assertEqual(len(list(pathops.simplify(circle).contours)), 12)
                    for mark in ("\u0301", "\u030C", "\u0308", "\u0326", "\u0327", "\u0328"):
                        run = shape(font, "◌" + mark)
                        self.assertEqual(len(run.glyph_infos), 2)
                        self.assertEqual(run.glyph_positions[1].x_advance, 0)
                        base, accent = outlines(font, run)
                        left, bottom, right, top = accent.bounds
                        self.assertGreater(left, base.bounds[0] - 25)
                        self.assertLess(right, base.bounds[2] + 25)
                        if ord(mark) < 0x0326:
                            self.assertGreater(bottom, base.bounds[3])
                        else:
                            self.assertLess(bottom, base.bounds[1])
                            self.assertLess(top, base.bounds[3] / 3)


if __name__ == "__main__":
    unittest.main()
