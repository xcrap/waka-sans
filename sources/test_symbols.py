"""Proof interface and text symbols as shaped text, including their counters."""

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
RAISED = "⁺⁻⁼⁽⁾"
LOWERED = "₊₋₌₍₎"
# True for clockwise outlines and False for counters in the variable TTFs.
WINDING = {
    "⌘": (True, False, False, False, False, False),
    "⌥": (True, True), "⇧": (True, False), "⇥": (True, True),
    "⌫": (True, False, True), "⌦": (True, False, True),
    "⎋": (True, True), "☆": (True, False),
}


class SymbolTest(unittest.TestCase):
    def test_scientific_features(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path):
                font = load_font(ROOT / path)

                def ids(text, **features):
                    return [g.codepoint for g in shape(font, text, **features).glyph_infos]

                text = RAISED + LOWERED + "℃℉№ʼΔ"
                gids = ids(text)
                self.assertEqual(gids, [font.get_nominal_glyph(ord(c)) for c in text])
                self.assertEqual(len(set(gids)), len(text))
                self.assertNotIn(0, gids)
                self.assertEqual(ids("ΔT OʼConnor"), ids("∆T O’Connor"))
                self.assertNotEqual(ids("ʼ"), ids("ʻ"))
                for tag, encoded in (("sups", "⁽⁻³⁾⁼⁻³⁺⁰"), ("subs", "₍₋₃₎₌₋₃₊₀"),
                                     ("sinf", "₍₋₃₎₌₋₃₊₀")):
                    for features in ({}, dict(tnum=True, zero=True, ss02=True, case=True)):
                        self.assertEqual(ids("(−3)=-3+0", **{tag: True}, **features), ids(encoded))

    def test_text_symbols(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size, grade in product((100, 300, 400, 560, 700, 1000),
                                               (9, 14, 24, 37, 40), (-100, 0, 100)):
                font.set_variations(dict(wght=weight, opsz=size, GRAD=grade))
                with self.subTest(style=style, weight=weight, size=size, grade=grade):
                    for char, sequence in (("℃", "°C"), ("℉", "°F")):
                        single, parts = shape(font, char), shape(font, sequence)
                        # The two uncombined advances round separately.
                        self.assertAlmostEqual(single.glyph_positions[0].x_advance,
                                               sum(p.x_advance for p in parts.glyph_positions),
                                               delta=2)
                        compressed, = outlines(font, single)
                        unpacked = [p for part in outlines(font, parts) for p in part.points]
                        self.assertEqual(len(compressed.points), len(unpacked))
                        for (x, y), (a, b) in zip(compressed.points, unpacked):
                            self.assertAlmostEqual(x, a, delta=2)
                            self.assertEqual(y, b)

                    for signs, axis in ((RAISED, 526), (LOWERED, 99)):
                        for char, path in zip(signs, outlines(font, shape(font, signs))):
                            self.assertAlmostEqual((path.bounds[1] + path.bounds[3]) / 2,
                                                   axis, delta=2, msg=char)
                            ink = pathops.simplify(path)
                            self.assertGreater(ink.area, 0)
                            self.assertEqual(len(list(ink.contours)), 2 if char in "⁼₌" else 1)
                    numero, = outlines(font, shape(font, "№"))
                    self.assertEqual(len(list(pathops.simplify(numero).contours)), 4)
                    text = "10⁻³ m·s⁻² Ca²⁺ x⁽²⁺¹⁾ A₍₃₋₂₎ 24℃ 75℉ №8 ΔT OʼConnor"
                    run = list(outlines(font, shape(font, text)))
                    for a, b in zip(run, run[1:]):
                        self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)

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
