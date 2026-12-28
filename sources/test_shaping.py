"""Verify the ink and substitutions actually produced by a shaping engine."""

from itertools import product
from pathlib import Path
import unittest

import pathops
import uharfbuzz as hb


VARIABLE = Path(__file__).resolve().parents[1] / "fonts" / "variable"
STYLES = ("WakaSans[GRAD,opsz,wght].ttf", "WakaSans-Italic[GRAD,opsz,wght].ttf")


def shape(font, text, **features):
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, features)
    return buffer


def outlines(font, buffer):
    x = y = 0
    for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
        path = pathops.Path()
        font.draw_glyph_with_pen(info.codepoint, path.getPen())
        yield path.transform(translateX=x + pos.x_offset, translateY=y + pos.y_offset)
        x += pos.x_advance
        y += pos.y_advance


class ShapingTest(unittest.TestCase):
    def test_punctuation_ink(self):
        grid = list(product(range(100, 1001, 100), (9, 14, 24, 32, 40)))
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size in grid + [(560, 37)]:
                font.set_variations({"wght": weight, "opsz": size})
                for pair in ("(j", "(Í", "&A", "-f", "-t"):
                    with self.subTest(style=style, weight=weight, size=size, pair=pair):
                        buf = shape(font, pair)
                        self.assertEqual(len(buf.glyph_infos), 2)
                        self.assertTrue(all(info.codepoint for info in buf.glyph_infos))
                        left, right = outlines(font, buf)
                        overlap = pathops.op(left, right, pathops.PathOp.INTERSECTION)
                        self.assertEqual(overlap.area, 0)

    def test_text_features(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))

            def glyphs(text, **features):
                ids = [g.codepoint for g in shape(font, text, **features).glyph_infos]
                self.assertNotIn(0, ids)
                return ids

            with self.subTest(style=style):
                text = "foo_arrow_down_bar"
                self.assertEqual(glyphs(text), [font.get_nominal_glyph(ord(c)) for c in text])
                self.assertEqual(len(glyphs("arrow_down", dlig=True)), 1)
                self.assertEqual(glyphs("0123456789", sups=True), glyphs("⁰¹²³⁴⁵⁶⁷⁸⁹"))
                for raw, fraction in (("1/2", "½"), ("1/4", "¼"), ("3/4", "¾")):
                    self.assertEqual(glyphs(raw, frac=True), glyphs(fraction))
