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
    def test_matching_tabular_columns(self):
        for extension, folder in (("ttf", VARIABLE), ("woff2", ROOT / "fonts/webfonts")):
            upright, italic = (load_font(folder / Path(name).with_suffix("." + extension))
                               for name in STYLES)
            for weight, size, grade in product(range(100, 1001, 100), (9, 14, 24, 37, 40),
                                                (-100, 0, 100)):
                loc = {"wght": weight, "opsz": size, "GRAD": grade}
                upright.set_variations(loc)
                italic.set_variations(loc)
                with self.subTest(format=extension, location=loc):
                    expected = advances(upright, "0")[0]
                    for face in (upright, italic):
                        for zero in (False, True):
                            widths = advances(face, "0123456789\u2007", tnum=True, zero=zero)
                            self.assertEqual(widths, [expected] * 11)

    def test_numeric_spaces(self):
        spaces = "\u2007\u2008\u2009\u202f"
        for path in FAMILY_FILES:
            font = load_font(ROOT / path)
            samples = [(100, 9, -100), (400, 14, 0), (560, 37, 100),
                       (700, 24, -100), (1000, 40, 100)]
            for loc in samples if font.face.has_var_data else [None]:
                if loc:
                    font.set_variations(dict(zip(("wght", "opsz", "GRAD"), loc)))
                with self.subTest(path=path, location=loc):
                    nominal = [font.get_nominal_glyph(ord(c)) for c in spaces]
                    self.assertTrue(all(nominal))
                    self.assertEqual(len(set(nominal)), 4)
                    for stable, tabular in product((False, True), repeat=2):
                        options = {"ss02": stable, "tnum": tabular}
                        buf = shape(font, spaces, **options)
                        self.assertTrue(all(p.area == 0 for p in outlines(font, buf)))
                        self.assertEqual(advances(font, spaces, **options),
                                         advances(font, "0.", tnum=True, ss02=stable) + [167, 167])
                        if stable:
                            self.assertEqual(advances(font, "37°44′26″", **options),
                                             [700, 700, 360, 700, 700, 300, 700, 700, 520])
                        else:
                            self.assertEqual([g.codepoint for g in buf.glyph_infos], nominal)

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
                                           ("≈5", 1300), ("≥5", 1300), ("+€12,50", 4490),
                                           ("1.200,50\u00A0€", 5810), ("37°44′26″", 5380),
                                           ("12′30″", 3620), ("1\u202F200,50\u2009€", 5624),
                                           ("\u20071\u2008200,50", 5440)):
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
                    for text in ("08:30", "($1.200,50)(€1.300,99)", "±5% 10/20",
                                 "37°44′26″", "12′30″", "0′0″0", "≈5 0≈0 +€12,50"):
                        paths = list(outlines(font, shape(font, text, ss02=True, zero=True)))
                        for a, b in zip(paths, paths[1:]):
                            self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)
