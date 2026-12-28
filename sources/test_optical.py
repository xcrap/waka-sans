"""Measure optical details after variation, including precomposed accents."""

from itertools import product
from unicodedata import normalize
import unittest

from fontTools.pens.recordingPen import RecordingPen
import uharfbuzz as hb

if __package__:
    from .test_shaping import STYLES, VARIABLE, shape
else:
    from test_shaping import STYLES, VARIABLE, shape


def drawing(font, char):
    pen = RecordingPen()
    font.draw_glyph_with_pen(font.get_nominal_glyph(ord(char)), pen)
    return pen.value


class OpticalTest(unittest.TestCase):
    def test_e_aperture(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            # Regular and the display cut keep their original apertures.
            for weight, size, gap in ((400, 14, 87), (700, 9, 99), (700, 14, 82),
                                      (700, 19, 70), (700, 40, 58), (1000, 14, 66)):
                font.set_variations({"wght": weight, "opsz": size})
                for char in "eéêě":
                    with self.subTest(style=style, weight=weight, size=size, char=char):
                        # First and last straight edges of the base contour.
                        edges = [pts[0][1] for op, pts in drawing(font, char) if op == "lineTo"]
                        self.assertAlmostEqual(edges[0] - edges[4], gap, delta=1)

    def test_tilde_wave_and_clearance(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size in product((100, 400, 700, 1000), (9, 14, 19, 24, 40)):
                font.set_variations({"wght": weight, "opsz": size})
                for char in "ãõÃÕẽẼ\u0303\u02dc":
                    with self.subTest(style=style, weight=weight, size=size, char=char):
                        path = drawing(font, char)
                        mark = max(i for i, (op, _) in enumerate(path) if op == "moveTo")
                        if mark:
                            top = max(y for _, pts in path[:mark] for _, y in pts)
                            bottom = min(y for _, pts in path[mark:] for _, y in pts)
                            self.assertGreaterEqual(bottom - top, 30)
                            info, = shape(font, normalize("NFD", char)).glyph_infos
                            self.assertEqual(info.codepoint, font.get_nominal_glyph(ord(char)))
                        # Horizontal tangents on both sides of the wave.
                        extrema = sorted(pts[-1] for op, pts in path[mark:]
                                         if op == "qCurveTo" and pts[0][1] == pts[-1][1])
                        self.assertEqual(len(extrema), 4)
                        for (_, crest), (_, trough) in zip(extrema[:2], extrema[2:]):
                            if size <= 14 and weight >= 400:
                                self.assertGreaterEqual(crest - trough, 57 if weight == 400 else 66)
                            elif size >= 24:
                                self.assertAlmostEqual(crest - trough, 47, delta=4)

    def test_g_display_terminal(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size in product((700, 900, 1000), (24, 32, 40)):
                font.set_variations({"wght": weight, "opsz": size})
                for char in "gğģġ":
                    with self.subTest(style=style, weight=weight, size=size, char=char):
                        path = drawing(font, char)
                        # The tip must stay below the bottom of the bowl at y=0.
                        tip = next(pts[0][1] for op, pts in path if op == "lineTo")
                        self.assertLessEqual(tip, -21)
                        if size == 40:
                            self.assertLessEqual(tip, -24)
                            self.assertAlmostEqual(path[0][1][0][1], -212, delta=1)


if __name__ == "__main__":
    unittest.main()
