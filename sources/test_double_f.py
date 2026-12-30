"""Proof contextual f before f, fi and fl and the unligated alternative."""

from itertools import product
from pathlib import Path
import unittest

import pathops

if __package__:
    from .build import FAMILY_FILES
    from .test_numbers_ot import load_font
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from build import FAMILY_FILES
    from test_numbers_ot import load_font
    from test_shaping import STYLES, VARIABLE, outlines, shape


class DoubleFTest(unittest.TestCase):
    def test_context_and_alternates(self):
        for file in FAMILY_FILES:
            font = load_font(Path(__file__).resolve().parents[1] / file)

            def ids(text, **features):
                return [g.codepoint for g in shape(font, text, **features).glyph_infos]

            with self.subTest(file=file):
                plain, = ids("f")
                short, second = ids("ff")
                self.assertEqual(second, plain)
                self.assertNotIn(short, (0, plain))
                self.assertEqual(ids("fff"), [short, short, plain])
                for ss01, pair in product((False, True), ("fi", "fl")):
                    final, = ids(pair, ss01=ss01)
                    self.assertEqual(ids("f" + pair, ss01=ss01), [short, final])
                    self.assertEqual(ids("f" + pair, liga=False),
                                     [plain, plain, *ids(pair[-1])])
                # The shorter first hook must inherit incoming kerning.
                for first in ("A", "Á", "v", "s", "7"):
                    self.assertEqual(shape(font, first + "ff").glyph_positions[0].x_advance,
                                     shape(font, first + "f").glyph_positions[0].x_advance)

    def test_crossbars(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size, grade in product(range(100, 1001, 100), (9, 14, 24, 32, 40),
                                                (-100, 0, 100)):
                font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                for text, liga in product(("ff", "ffi", "ffl"), (True, False)):
                    with self.subTest(style=style, weight=weight, size=size,
                                      grade=grade, text=text, liga=liga):
                        left, right, *_ = outlines(font, shape(font, text, liga=liga))
                        right = right.transform(translateX=-30 if size == 40 else 0)
                        overlap = pathops.op(left, right, pathops.PathOp.INTERSECTION)
                        self.assertEqual(overlap.area, 0)
                        normal, = outlines(font, shape(font, "f"))
                        if liga:
                            self.assertLess(left.area, normal.area)
                        else:
                            self.assertEqual(left.area, normal.area)
