"""Verify optional number styles in the actual desktop and variable files."""

from itertools import product
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont
import pathops

if __package__:
    from .build import FAMILY_FILES
    from .figures import CELLS
    from .test_numbers_ot import load_font
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from build import FAMILY_FILES
    from figures import CELLS
    from test_numbers_ot import load_font
    from test_shaping import STYLES, VARIABLE, outlines, shape


ROOT = Path(__file__).resolve().parents[1]


def advances(font, text, **features):
    return [p.x_advance for p in shape(font, text, **features).glyph_positions]


class FiguresTest(unittest.TestCase):
    def test_feature_combinations(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as tt:
                stable = next(r.Feature for r in tt["GSUB"].table.FeatureList.FeatureRecord
                              if r.FeatureTag == "ss02")
                self.assertEqual(tt["name"].getDebugName(stable.FeatureParams.UINameID),
                                 "Stable numbers")
                font = load_font(ROOT / path)

                def ids(text, **features):
                    result = [g.codepoint for g in shape(font, text, **features).glyph_infos]
                    self.assertNotIn(0, result, text)
                    return result

                # Both options are off by default. Tabular figures retain
                # their own advance unless the stable set takes precedence.
                digits = "0123456789"
                self.assertEqual(ids(digits), [font.get_nominal_glyph(ord(c)) for c in digits])
                self.assertEqual(len(set(advances(font, digits, tnum=True))), 1)
                self.assertEqual(ids("IlO", ss01=True, zero=True, ss02=True), ids("IlO", ss01=True))
                self.assertEqual(ids("1/20", frac=True, ss02=True, zero=True), ids("1/20", frac=True))
                for style in ({}, {"tnum": True}, {"ss02": True}):
                    self.assertNotEqual(ids("0", **style), ids("0", zero=True, **style))
                    text = "A0T07.02/0,0V"
                    self.assertEqual(advances(font, text, zero=True, **style),
                                     advances(font, text, **style))
                for chars, width in CELLS:
                    self.assertEqual(advances(font, chars, ss02=True), [width] * len(chars))
                    self.assertEqual(ids(chars, ss02=True, zero=True, tnum=True),
                                     ids(chars, ss02=True, zero=True))

    def test_stability_and_counters(self):
        # Compare whole runs as well as cells. In particular a pair lookup
        # must not silently change the width of a formatted price.
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size in product(range(100, 1001, 100), (9, 14, 24, 32, 40)):
                font.set_variations({"wght": weight, "opsz": size})
                with self.subTest(style=style, weight=weight, size=size):
                    for text, expected in (("12:34:56", 4740), ("08:00:00", 4740),
                                           ("€1.200,50", 5560), ("$1,200.50", 5560),
                                           ("1.200,50\u00A0€", 5810)):
                        for zero in (False, True):
                            widths = advances(font, text, ss02=True, tnum=True, zero=zero)
                            self.assertEqual(sum(widths), expected, text)
                    for options in ({}, {"tnum": True}, {"ss02": True}):
                        plain, = outlines(font, shape(font, "0", **options))
                        cut, = outlines(font, shape(font, "0", zero=True, **options))
                        for a, b in zip(plain.bounds, cut.bounds):
                            self.assertAlmostEqual(a, b, delta=.01)
                        self.assertGreater(cut.area, plain.area)
                        _, first, second = cut.contours
                        self.assertGreater(min(first.area, second.area), 0)
                        self.assertEqual(pathops.op(first, second, pathops.PathOp.INTERSECTION).area, 0)
                    for text in ("08:30", "($1.200,50)(€1.300,99)", "±5% 10/20"):
                        paths = list(outlines(font, shape(font, text, ss02=True, zero=True)))
                        for a, b in zip(paths, paths[1:]):
                            self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)
