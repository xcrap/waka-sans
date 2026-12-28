"""Verify number features in the shipped fonts, including decompressed webfonts."""

from io import BytesIO
from pathlib import Path
from unicodedata import normalize
import unittest

from fontTools.ttLib import TTFont
import uharfbuzz as hb

if __package__:
    from .build import FAMILY_FILES
    from .spacing import InkProfile
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from build import FAMILY_FILES
    from spacing import InkProfile
    from test_shaping import STYLES, VARIABLE, outlines, shape


ROOT = Path(__file__).resolve().parents[1]
DIGITS = "0123456789"


def load_font(path):
    if path.suffix == ".woff2":
        data = BytesIO()
        with TTFont(path) as font:
            font.flavor = None
            font.save(data)
        return hb.Font(hb.Face(data.getvalue()))
    return hb.Font(hb.Face(path.read_bytes()))


class NumbersTest(unittest.TestCase):
    def test_features(self):
        for filename in FAMILY_FILES:
            font = load_font(ROOT / filename)

            def glyphs(text, **features):
                result = [g.codepoint for g in shape(font, text, **features).glyph_infos]
                self.assertNotIn(0, result, text)
                return result

            with self.subTest(font=filename):
                for tag in ("subs", "sinf"):
                    self.assertEqual(glyphs(DIGITS, **{tag: True}), glyphs("₀₁₂₃₄₅₆₇₈₉"))
                    self.assertEqual(glyphs("CO2 H2O", **{tag: True}), glyphs("CO₂ H₂O"))
                for tag in ("numr", "dnom"):
                    small = glyphs(DIGITS, **{tag: True})
                    self.assertEqual(len(set(small)), 10)
                    self.assertTrue(set(small).isdisjoint(glyphs(DIGITS)))
                for raw, fraction in (("1/2", "½"), ("1/4", "¼"), ("3/4", "¾")):
                    self.assertEqual(glyphs(raw, frac=True), glyphs(fraction))
                for raw in ("1/20", "11/24", "5/8", "17/32", "1/1024", "1/20000",
                            "0123456789/9876543210"):
                    a, b = raw.split("/")
                    expected = glyphs(a, numr=True) + glyphs("⁄") + glyphs(b, dnom=True)
                    self.assertEqual(glyphs(raw, frac=True), expected, raw)
                    self.assertEqual(glyphs(raw, frac=True, tnum=True), expected, raw)
                    self.assertEqual(glyphs(a + "⁄" + b), expected, raw)
                    self.assertEqual(glyphs(raw), glyphs(a) + glyphs("/") + glyphs(b))
                for text in ("1/2/2026", "01/2026", "2026/01", "30/04/1999", "A1/2", "1/2_3",
                             "1/34567/9"):
                    self.assertEqual(glyphs(text, frac=True), glyphs(text), text)
                self.assertEqual(glyphs("1/2/2026, 3/4", frac=True), glyphs("1/2/2026, ¾"))
                self.assertEqual(glyphs("1a 2o 3.o 14.A 15.O 6.a", ordn=True),
                                 glyphs("1ª 2º 3.º 14.ª 15.º 6.ª"))
                for text in ("1AM 2anos 12oz 2a3", "2Ação 3o_ano", "1.º 2.ª", "A12O ID_1A",
                             "Seat 12A Lugar 9O Cabo 10A", "A12.a ID_1.O 2.Ano"):
                    self.assertEqual(glyphs(text, ordn=True), glyphs(text), text)
                self.assertEqual(font.get_nominal_glyph(ord("Ω")), font.get_nominal_glyph(ord("Ω")))
                self.assertEqual(glyphs("4,7 kΩ"), glyphs(normalize("NFC", "4,7 kΩ")))

    def test_unicode_fractions(self):
        for filename in FAMILY_FILES:
            font = load_font(ROOT / filename)
            samples = [(100, 9), (300, 24), (400, 14), (560, 37), (700, 14), (1000, 40)]
            for location in samples if font.face.has_var_data else [None]:
                if location:
                    font.set_variations({"wght": location[0], "opsz": location[1]})
                for char in "⅓⅔⅛⅜⅝⅞":
                    with self.subTest(font=filename, char=char, location=location):
                        single = shape(font, char)
                        parts = shape(font, normalize("NFKD", char))
                        self.assertEqual(len(single.glyph_infos), 1)
                        self.assertNotEqual(single.glyph_infos[0].codepoint, 0)
                        self.assertEqual(single.glyph_infos[0].codepoint, font.get_nominal_glyph(ord(char)))
                        self.assertEqual(len(parts.glyph_infos), 3)
                        # The three advances and two kern values round separately.
                        width = sum(p.x_advance for p in parts.glyph_positions)
                        self.assertAlmostEqual(single.glyph_positions[0].x_advance, width, delta=3)
                        a, b = [[c.bounds for p in outlines(font, buf) for c in p.contours]
                                for buf in (single, parts)]
                        self.assertEqual(len(a), len(b))
                        for left, right in zip(a, b):
                            for x, y in zip(left, right):
                                self.assertAlmostEqual(x, y, delta=3)

    def test_metrics_and_slash_clearance(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            vf = TTFont(VARIABLE / style)
            self.addCleanup(vf.close)
            for weight, size in ((100, 9), (300, 24), (400, 14), (560, 37), (1000, 40)):
                font.set_variations({"wght": weight, "opsz": size})
                with self.subTest(style=style, weight=weight, size=size):
                    def measurements(tag):
                        buf = shape(font, DIGITS, **{tag: True})
                        return [(pos.x_advance, path.bounds[1]) for pos, path in
                                zip(buf.glyph_positions, outlines(font, buf))]

                    for n, d, s in zip(measurements("numr"), measurements("dnom"),
                                       measurements("subs")):
                        self.assertEqual(n[0], d[0])
                        self.assertEqual(d[0], s[0])
                        self.assertGreater(n[1], 300)
                        self.assertLess(abs(d[1]), 20)
                        self.assertLess(s[1], -50)
                    gs = vf.getGlyphSet(location={"wght": weight, "opsz": size})
                    gaps = ([], [])
                    for digit in DIGITS:
                        buf = shape(font, digit + "⁄" + digit)
                        ink = [InkProfile(gs, vf.getGlyphName(g.codepoint)) for g in buf.glyph_infos]
                        for gaps_at_side, a, b, pos in zip(gaps, ink, ink[1:], buf.glyph_positions):
                            rows = a.right.keys() & b.left.keys()
                            gaps_at_side.append(pos.x_advance - max(a.right[y] - b.left[y] for y in rows))
                    # Interpolated contours can move slightly between masters.
                    for side in gaps:
                        self.assertGreater(min(side), 0)
                        self.assertLess(max(side) - min(side), 10)
