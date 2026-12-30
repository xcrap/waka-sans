"""Measure optical details after variation, including precomposed accents."""

from itertools import product
from unicodedata import normalize
import unittest

from fontTools.pens.recordingPen import RecordingPen
import pathops
import uharfbuzz as hb

if __package__:
    from .test_shaping import STYLES, VARIABLE, shape
else:
    from test_shaping import STYLES, VARIABLE, shape


def drawing(font, char):
    pen = RecordingPen()
    font.draw_glyph_with_pen(font.get_nominal_glyph(ord(char)), pen)
    return pen.value


def slice_bounds(font, char, x):
    path = pathops.Path()
    font.draw_glyph_with_pen(font.get_nominal_glyph(ord(char)), path.getPen())
    strip = pathops.Path()
    strip.moveTo(x, 0)
    strip.lineTo(x, 520)
    strip.lineTo(x + 1, 520)
    strip.lineTo(x + 1, 0)
    strip.close()
    cut = pathops.op(path, strip, pathops.PathOp.INTERSECTION)
    return [c.bounds for c in cut.contours]


def a_aperture(font, char):
    """Measure directly below the terminal, since the bowl rises to the right."""
    x, y = [pts[0] for op, pts in drawing(font, char) if op == "lineTo"][1]
    return y - max(t for _, _, _, t in slice_bounds(font, char, x - 1) if t < y)


def s_apertures(font, char):
    """Measure from each inner tip to the actual curve of the spine."""
    lower, upper = [pts[0] for op, pts in drawing(font, char) if op == "lineTo"][:2]
    bottom = min(b for _, b, _, _ in slice_bounds(font, char, lower[0] - 1) if b > lower[1])
    top = max(t for _, _, _, t in slice_bounds(font, char, upper[0]) if t < upper[1])
    return bottom - lower[1], upper[1] - top


class OpticalTest(unittest.TestCase):
    def test_text_apertures(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            # Measured openings of a (upright, italic), €, 5 and the tighter s tip.
            for weight, size, a, euro, five, s in (
                (400, 14, (148, 113), 91, 149, 90), (700, 14, (148, 117), 90, 122, 82),
                (1000, 9, (154, 130), 82, 102, 76), (1000, 14, (142, 115), 82, 95, 71),
                (1000, 19, (134, 105), 69, 82, 59), (1000, 24, (125, 95), 56, 69, 47),
                (1000, 40, (125, 98), 56, 69, 47),
            ):
                font.set_variations({"wght": weight, "opsz": size})
                with self.subTest(style=style, weight=weight, size=size):
                    for char in "aàáâãäåāăą":
                        self.assertAlmostEqual(a_aperture(font, char), a[STYLES.index(style)],
                                               delta=1, msg=char)
                    for char in "sśşšș":
                        gaps = s_apertures(font, char)
                        self.assertGreaterEqual(min(gaps), s - 1, char)
                        if weight == 1000 and size >= 14:
                            self.assertLessEqual(max(gaps), s + 5, char)

                    bars = [p[0][1] for op, p in drawing(font, "€") if op == "lineTo"]
                    self.assertAlmostEqual(bars[6] - bars[0], euro, delta=1)
                    for features in ({}, {"tnum": True}, {"ss02": True}):
                        info, = shape(font, "5", **features).glyph_infos
                        pen = RecordingPen()
                        font.draw_glyph_with_pen(info.codepoint, pen)
                        flag = [p[0][1] for op, p in pen.value if op == "lineTo"][4]
                        shoulder = max(y for op, p in pen.value if op == "qCurveTo" for _, y in p)
                        self.assertAlmostEqual(flag - shoulder, five, delta=1)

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

    def test_small_counters(self):
        # Measure actual white inside the contours, including the join
        # between the top of the bar and the arch in e.
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size, height, degree, percent in (
                (400, 14, 147, 133, 177), (700, 14, 114, 132, 146),
                (900, 12, 111, 128, 139), (1000, 12, 100, 123, 129),
                (1000, 14, 96, 123, 129), (1000, 24, 72, 95, 107),
            ):
                font.set_variations({"wght": weight, "opsz": size})
                for char in "eéêě°%":
                    with self.subTest(style=style, weight=weight, size=size, char=char):
                        ink = pathops.Path()
                        font.draw_glyph_with_pen(font.get_nominal_glyph(ord(char)), ink.getPen())
                        path = pathops.simplify(ink, clockwise=True)
                        holes = [c.bounds for c in path.contours if not c.clockwise]
                        self.assertEqual(len(holes), 2 if char == "%" else 1)
                        for left, bottom, right, top in holes:
                            if char == "%":
                                self.assertGreaterEqual(right - left, percent - 1)
                            elif char == "°":
                                self.assertAlmostEqual(right - left, degree, delta=1)
                            else:
                                self.assertAlmostEqual(top - bottom, height, delta=1)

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
