"""Regression tests for the joins and spacing of Waka Sans W and w."""

import unittest
from pathlib import Path

from fontTools.pens.recordingPen import RecordingPen
from fontTools.ttLib import TTFont


FONTS = Path(__file__).resolve().parents[1] / "fonts" / "variable"


class ThinJoinsTest(unittest.TestCase):
    def test_w_feet(self):
        for suffix in ("", "-Italic"):
            with TTFont(FONTS / f"WakaSans{suffix}[GRAD,opsz,wght].ttf") as font:
                for size in (9, 14, 24, 32, 40):
                    glyphs = font.getGlyphSet(location={"wght": 100, "opsz": size})
                    for name in ("W", "w"):
                        with self.subTest(style=suffix, opsz=size, glyph=name):
                            pen = RecordingPen()
                            glyphs[name].draw(pen)
                            pts = [args[0] for op, args in pen.value if args]
                            # In Thin, each inner join sits higher above the
                            # baseline than the width of the foot beneath it.
                            for left, join, right in ((0, 3, 15), (12, 7, 11)):
                                width = pts[right][0] - pts[left][0]
                                self.assertEqual(pts[left][1], pts[right][1])
                                self.assertGreater(width, 0)
                                self.assertGreater(pts[join][1] - pts[left][1], width)

    def test_left_bearings(self):
        # The default and all desktop cuts must report the same left edge
        # as the drawn outline, including W/w with an accent.
        for folder in ("variable", "ttf"):
            for path in (FONTS.parent / folder).glob("*.ttf"):
                with TTFont(path) as font:
                    for base in ("W", "w"):
                        for suffix in ("", "grave", "acute", "dieresis", "circumflex"):
                            name = base + suffix
                            with self.subTest(path=path.name, glyph=name):
                                self.assertEqual(font["hmtx"][name][1], font["glyf"][name].xMin)

    def test_spacing(self):
        for path in sorted(FONTS.glob("*.ttf")):
            with TTFont(path) as font:
                for weight in (100, 200, 300, 400, 700, 1000):
                    for size in (9, 14, 24, 32, 40):
                        loc = {"wght": weight, "opsz": size}
                        glyphs = font.getGlyphSet(location=loc)
                        for name in ("W", "w"):
                            with self.subTest(font=path.name, location=loc, glyph=name):
                                glyph = glyphs[name]
                                pen = RecordingPen()
                                glyph.draw(pen)
                                pts = [args[0] for op, args in pen.value if args]
                                # Protect the space between the tips in WW and ww.
                                left, right = pts[1][0], pts[10][0]
                                self.assertGreater(glyph.width + left - right, 0)
                                for mark in ("acute", "grave", "dieresis", "circumflex"):
                                    self.assertAlmostEqual(glyphs[name + mark].width, glyph.width)
                                if name == "W" and size == 40:
                                    # W and the ascender of h end at the same height here.
                                    pen = RecordingPen()
                                    glyphs["h"].draw(pen)
                                    stem = min(x for _, args in pen.value for x, y in args
                                               if y == pts[10][1])
                                    self.assertGreater(glyph.width + stem - right, 0)


if __name__ == "__main__":
    unittest.main()
