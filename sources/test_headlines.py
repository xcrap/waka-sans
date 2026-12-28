"""Check real display tracking and accented kerning in the compiled fonts."""

from itertools import product
from unicodedata import normalize
import unittest

import pathops
import uharfbuzz as hb

if __package__:
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from test_shaping import STYLES, VARIABLE, outlines, shape


class HeadlineTest(unittest.TestCase):
    def check_ink(self, font, text, tracking):
        buf = shape(font, text)
        paths = list(outlines(font, buf))
        for i, (left, right) in enumerate(zip(paths, paths[1:])):
            # CSS tracking applies after GPOS. For adjacent glyphs only
            # their relative offset matters, including any pair kerning.
            moved = right.transform(translateX=tracking)
            overlap = pathops.op(left, moved, pathops.PathOp.INTERSECTION)
            self.assertEqual(overlap.area, 0, (text, text[i:i+2]))

    def test_display_tracking(self):
        # Letter spacing in a 1000-unit em, as used in the PT and EN titles.
        cases = (
            (520, -42, "Design Código Criação de sites Lojas online Plataformas web Apps web "
                       "à medida Sites de turismo platforms Custom websites Tourism stores"),
            (525, -40, "Feito nos Açores. Made in the Azores."),
            (525, -25, "IA à Waka. AI, our way."),
            (540, -30, "Let’s talk Segure. Listen."),
        )
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for (weight, tracking, text), grade in product(cases, (-100, 0, 100)):
                with self.subTest(style=style, weight=weight, tracking=tracking, grade=grade):
                    font.set_variations({"wght": weight, "opsz": 40, "GRAD": grade})
                    self.check_ink(font, text, tracking)

    def test_lowercase_w(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight in (100, 300, 400, 520, 700, 1000):
                with self.subTest(style=style, weight=weight):
                    font.set_variations({"wght": weight, "opsz": 40})
                    # Allow two units for the rounding of advances and
                    # adjustments at the tightest joins before lowercase w.
                    self.check_ink(font, "tw rw yw", -30)
                    self.check_ink(font, "network software forward everywhere", -16)
                    font.set_variations({"wght": weight, "opsz": 14})
                    for pair in ("tw", "rw", "yw"):
                        regular = shape(font, pair)
                        raw = shape(font, pair, kern=False)
                        self.assertEqual(regular.glyph_positions[0].x_advance,
                                         raw.glyph_positions[0].x_advance)

    def test_accented_pairs(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            font.set_variations({"wght": 700, "opsz": 40})
            for word in ("Táxi", "Técnica", "Tóquio", "TÁXI"):
                unaccented = normalize("NFD", word).replace("\u0301", "")
                plain = shape(font, unaccented).glyph_positions[0].x_advance
                self.assertLess(plain, shape(font, unaccented, kern=False).glyph_positions[0].x_advance)
                for spelling in (word, normalize("NFD", word)):
                    with self.subTest(style=style, word=spelling):
                        actual = shape(font, spelling).glyph_positions[0].x_advance
                        self.assertAlmostEqual(actual, plain, delta=1)
            for weight, size, grade in product((100, 250, 300, 325, 400, 560, 700, 1000),
                                               (9, 14, 24, 32, 40), (-100, 0, 100)):
                with self.subTest(style=style, weight=weight, size=size, grade=grade):
                    font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                    self.check_ink(font, "Tã Tí Tì Tî Tï Tĩ Tī Tĭ fí fì fî fï fĩ fī fĭ", 0)
