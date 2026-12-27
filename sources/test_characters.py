"""Proof coverage and the opt-in forms in every released format."""

from itertools import product
from pathlib import Path
import unittest

from fontTools.ttLib import TTFont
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
COORDINATES = "37°44′26″N 25°40′12″W"


class CharacterTest(unittest.TestCase):
    def test_inventory_and_alternates(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                cmap = font.getBestCmap()
                self.assertEqual(len(cmap), 424)
                for char, source in zip("‐‑μ", "--µ"):
                    self.assertEqual(cmap[ord(char)], cmap[ord(source)])
                self.assertEqual(len({cmap[ord(c)] for c in "′″'\""}), 4)
                records = font["GSUB"].table.FeatureList.FeatureRecord
                feature = next(r.Feature for r in records if r.FeatureTag == "ss01")
                self.assertEqual(font["name"].getDebugName(feature.FeatureParams.UINameID),
                                 "Distinct I and l")
                f = load_font(ROOT / path)

                def ids(text, **features):
                    result = [g.codepoint for g in shape(f, text, **features).glyph_infos]
                    self.assertNotIn(0, result, text)
                    return result

                plain = COORDINATES + " check‑in CO₂ H₂O 10 μm 10 µm 0123456789"
                self.assertEqual(ids(plain, ss01=True), ids(plain))
                for letter in "IlÍÌÎÏĨĪĬĮİĲĺļľŀłﬂ":
                    self.assertEqual(ids(letter), [font.getGlyphID(cmap[ord(letter)])])
                    self.assertNotEqual(ids(letter, ss01=True), ids(letter))
                self.assertEqual(ids("fl", ss01=True), ids("ﬂ", ss01=True))
                self.assertEqual(ids("I\u0301", ss01=True), ids("Í", ss01=True))

    def test_ink_and_spacing(self):
        for style in STYLES:
            font = load_font(VARIABLE / style)
            for weight, size in product(range(100, 1001, 100), (9, 14, 24, 32, 40)):
                font.set_variations({"wght": weight, "opsz": size})
                with self.subTest(style=style, weight=weight, size=size):
                    paths = list(outlines(font, shape(font, "Il1", ss01=True)))
                    self.assertGreater(paths[0].area, paths[1].area)
                    self.assertEqual(len(set(round(p.area) for p in paths)), 3)
                    prime, = outlines(font, shape(font, "″"))
                    self.assertEqual(len(list(prime.contours)), 2)
                    left, right = prime.contours
                    self.assertEqual(pathops.op(left, right, pathops.PathOp.INTERSECTION).area, 0)
                    for text in (COORDINATES, "5′11″ 122°25′9.2″W f′(x) A′B′",
                                 "Ilha ll lt l’ ly ill l) TI I. IlI1lI AZ-I7 AZ-l7 Île"):
                        paths = list(outlines(font, shape(font, text, ss01=True)))
                        for a, b in zip(paths, paths[1:]):
                            self.assertEqual(pathops.op(a, b, pathops.PathOp.INTERSECTION).area, 0, text)
