"""Shape ordinary text and check ink in both variable and desktop builds."""

from itertools import product
import unittest

import pathops
import uharfbuzz as hb

if __package__:
    from .test_shaping import STYLES, VARIABLE, outlines, shape
else:
    from test_shaping import STYLES, VARIABLE, outlines, shape


SAMPLES = (
    '"Índice"', '"saí"', "'Índice'", "'saí'", "«Índice»", "“Índice”",
    "`índice`", "`saí`", r"C:\jogos", "sao_jorge", "a|j", "@Xavier",
    "start—finish", "June–July", "3…1", "Açaí™", "€í", "ºí", "ªí", "°í",
)
ALTERNATES = ('"Ílhavo"', "(Ilhéu)", "Ilha–Ilha", "l’Île")


class PunctuationTest(unittest.TestCase):
    def check_strings(self, font, **location):
        for text in SAMPLES + ALTERNATES:
            alternate = text in ALTERNATES
            with self.subTest(text=text, ss01=alternate, **location):
                buf = shape(font, text, ss01=alternate)
                self.assertNotIn(0, [g.codepoint for g in buf.glyph_infos])
                paths = list(outlines(font, buf))
                for left, right in zip(paths, paths[1:]):
                    overlap = pathops.op(left, right, pathops.PathOp.INTERSECTION)
                    self.assertEqual(overlap.area, 0)

    def test_variable_strings(self):
        grid = list(product(range(100, 1001, 100), (9, 14, 24, 32, 40)))
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size in grid + [(325, 39.5), (560, 37)]:
                font.set_variations({"wght": weight, "opsz": size})
                self.check_strings(font, style=style, weight=weight, size=size)

    def test_desktop_strings(self):
        for extension in ("ttf", "otf"):
            paths = sorted((VARIABLE.parent / extension).glob("*." + extension))
            self.assertEqual(len(paths), 20)
            for path in paths:
                self.check_strings(hb.Font(hb.Face(path.read_bytes())), style=path.name)
