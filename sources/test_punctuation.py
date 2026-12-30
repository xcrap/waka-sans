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


class AlignmentTest(unittest.TestCase):
    def check_alignment(self, font, features):
        for text in ("08:45:00", "12 − 5 = 7", "0+1×2÷3≠4", "0 ±1< 7>0≤2≥1",
                     "3\u00a0+\u00a05", "1\u2007=\u20082", "3\u2009×\u202f4",
                     "−5 °C", "+351", "+4,8%", "±2", "(−0,5) 1+2",
                     "≥5 ≤ 0 >5 < 10 ≈25 2≈3 5 ≈ 6", "≤−5 ≥ ±1",
                     "+€12,50 +12,50 € −$0 ±£ 5 ≈ €\u202f20 ≥¥100",
                     "−₹5 ≤₽50 >₺0 ±₨6 ≈ 5", "‘≥5’ ‘+€20’"):
            normal = shape(font, text, **features)
            raw = shape(font, text, calt=False, **features)
            self.assertEqual(len(normal.glyph_infos), len(text))
            for ch, info, pos, orig in zip(text, normal.glyph_infos, normal.glyph_positions,
                                           raw.glyph_positions):
                self.assertEqual(pos.x_advance, orig.x_advance)
                if ch in ":+−×÷=≠±<>≤≥≈":
                    ink = font.get_glyph_extents(info.codepoint)
                    self.assertAlmostEqual(ink.y_bearing + ink.height / 2 + pos.y_offset,
                                           350, delta=2, msg=text)
        title = "«PDL–LIS» ‹A—B› AZ-07 (PDL) [LIS] {AZ}"
        raw = shape(font, title, **features)
        caps = shape(font, title, case=True, **features)
        for ch, info, pos, orig in zip(title, caps.glyph_infos, caps.glyph_positions,
                                       raw.glyph_positions):
            self.assertEqual(orig.y_offset, 0)
            self.assertEqual(pos.x_advance, orig.x_advance)
            if ch in "«»‹›–—-()[]{}":
                ink = font.get_glyph_extents(info.codepoint)
                self.assertAlmostEqual(ink.y_bearing + ink.height / 2 + pos.y_offset,
                                       350, delta=2, msg=ch)
        for text in ("Time: 9", "a:b 1:b a:1", "A+B C = 2 3−A", "B-52", "12: 30",
                     "A+1 C++17 X−2", "+ 1", "A≥5 a<5 A+€10 _≈2 €+VAT ≥X",
                     "texto (com) [mais] {sinais}"):
            self.assertFalse(any(p.y_offset for p in shape(font, text, **features).glyph_positions))

    def test_context_and_case(self):
        if __package__:
            from .build import FAMILY_FILES
            from .test_numbers_ot import load_font
        else:
            from build import FAMILY_FILES
            from test_numbers_ot import load_font
        for path in FAMILY_FILES:
            font = load_font(VARIABLE.parents[1] / path)
            grid = product((100, 400, 560, 700, 1000), (9, 14, 33, 40)) if "[" in path else [(0, 0)]
            for weight, size in grid:
                if weight:
                    font.set_variations({"wght": weight, "opsz": size})
                for features in ({}, {"tnum": True}, {"ss02": True, "zero": True},
                                 {"ss02": True, "tnum": True, "zero": True}):
                    with self.subTest(path=path, weight=weight, size=size, features=features):
                        self.check_alignment(font, features)

    def test_tabular_dash_clearance(self):
        samples = ("08:00–09:00", "AZ-07", "2026-01-01", "0—0")
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size, case, zero in product((100, 300, 400, 700, 1000),
                                                    (14, 32, 38, 40), (False, True), (False, True)):
                font.set_variations({"wght": weight, "opsz": size})
                options = dict(tnum=True, case=case, zero=zero)
                for text in samples:
                    with self.subTest(style=style, weight=weight, size=size, text=text, **options):
                        buf = shape(font, text, **options)
                        raw = shape(font, text, calt=False, **options)
                        self.assertEqual([p.x_advance for p in buf.glyph_positions],
                                         [p.x_advance for p in raw.glyph_positions])
                        paths = list(outlines(font, buf))
                        for a, b in zip(paths, paths[1:]):
                            self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)
                        for stable in (False, True):
                            # Proportional and stable figures retain their original bearings.
                            untouched = shape(font, text, ss02=stable, tnum=stable, case=case, zero=zero)
                            self.assertFalse(any(p.x_offset for p in untouched.glyph_positions))

    def test_delimiter_ink(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))
            for weight, size, grade, case in product((100, 300, 350, 400, 700, 1000),
                                                     (9, 24, 40), (0, 100), (False, True)):
                font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                with self.subTest(style=style, weight=weight, size=size, grade=grade, case=case):
                    buf = shape(font, "(Í) [AZ] {PDL} (j) [j] {j} [ì] [í] {ì} {í}", case=case)
                    paths = list(outlines(font, buf))
                    for a, b in zip(paths, paths[1:]):
                        self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0)
