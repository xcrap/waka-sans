"""Proof shortcut and status symbols as shaped text, including their counters."""

from itertools import product
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges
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
SYMBOLS = "⌘⌥⇧⌃↵⏎⇥⌫⌦⎋✓✕★☆"
# True for clockwise outlines and False for counters in the variable TTFs.
WINDING = {
    "⌘": (True, False, False, False, False, False),
    "⌥": (True, True), "⇧": (True, False), "⇥": (True, True),
    "⌫": (True, False, True), "⌦": (True, False, True),
    "⎋": (True, True), "☆": (True, False),
}


class SymbolTest(unittest.TestCase):
    def test_release_coverage(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                ranges = intersectUnicodeRanges(map(ord, SYMBOLS))
                self.assertTrue(ranges <= font["OS/2"].getUnicodeRanges())
                f = load_font(ROOT / path)
                buf = shape(f, SYMBOLS)
                ids = [g.codepoint for g in buf.glyph_infos]
                self.assertEqual(len(set(ids)), len(SYMBOLS))
                self.assertNotIn(0, ids)
                self.assertEqual(ids, [f.get_nominal_glyph(ord(c)) for c in SYMBOLS])
                widths = dict(zip(SYMBOLS, (p.x_advance for p in buf.glyph_positions)))
                self.assertEqual(widths["★"], widths["☆"])
                self.assertEqual(widths["⌫"], widths["⌦"])
                for c, p in zip(SYMBOLS, outlines(f, buf)):
                    self.assertGreater(p.area, 0, c)
                    self.assertEqual(len(list(p.contours)), len(WINDING.get(c, (True,))), c)

    def test_variable_outlines(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for size, grade in product((9, 14, 19, 24, 40), (-100, 0, 100)):
                previous = dict.fromkeys(SYMBOLS, 0)
                for weight in (100, 300, 400, 560, 700, 900, 1000):
                    font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                    with self.subTest(style=style, weight=weight, size=size, grade=grade):
                        for c, p in zip(SYMBOLS, outlines(font, shape(font, SYMBOLS))):
                            winding = WINDING.get(c, (True,))
                            self.assertEqual(tuple(s.clockwise for s in p.contours), winding, c)
                            # Resolving overlaps must preserve every contour and its ink.
                            simple = pathops.simplify(p)
                            self.assertEqual(len(list(simple.contours)), len(winding), c)
                            self.assertAlmostEqual(simple.area, p.area, delta=3, msg=c)
                            self.assertGreater(p.area, previous[c], c)
                            previous[c] = p.area
                        self.assertGreater(previous["★"], previous["☆"])
                        text = "⇧⌘P ⌃⌥S ⌘⇥ W⌘T f⏎j T⌫A ⌦⎋ ↵✓✕ ★★★★☆"
                        run = list(outlines(font, shape(font, text)))
                        for a, b in zip(run, run[1:]):
                            self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)


if __name__ == "__main__":
    unittest.main()
