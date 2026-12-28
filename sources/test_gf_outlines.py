"""Verify the shipped TrueType contours, including variation of the components."""

import unittest
from itertools import product

import pathops
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import OVERLAP_COMPOUND, flagOverlapSimple

if __package__:
    from .test_shaping import STYLES, VARIABLE
else:
    from test_shaping import STYLES, VARIABLE


class OutlineTest(unittest.TestCase):
    def test_components_and_overlaps(self):
        for style in STYLES:
            with self.subTest(style=style), TTFont(VARIABLE / style) as font:
                glyf = font["glyf"]
                for name in font.getGlyphOrder():
                    if glyf[name].isComposite():
                        for component in glyf[name].components:
                            self.assertFalse(glyf[component.glyphName].isComposite(), name)
                # Exercise both flag types, including glyphs whose overlaps
                # occur outside the default. The counter of O is not one.
                self.assertTrue(glyf["notequal"].flags[0] & flagOverlapSimple)
                self.assertTrue(glyf["uni00B5"].flags[0] & flagOverlapSimple)
                self.assertFalse(glyf["O"].flags[0] & flagOverlapSimple)
                self.assertTrue(glyf["aacute"].components[0].flags & OVERLAP_COMPOUND)
                self.assertFalse(glyf["colon.ss02"].components[0].flags & OVERLAP_COMPOUND)

    def test_default_alignment(self):
        for style in STYLES:
            with self.subTest(style=style), TTFont(VARIABLE / style) as font:
                glyf = font["glyf"]
                self.assertEqual(glyf["uni21E7"].yMin, 0)
                self.assertEqual([glyf["questiondown"].coordinates[i][1]
                                  for i in (15, 16)], [0, 0])
                caps = ["estimated", "quoteright", "quotedblright", "uni20BA", "uni2076"]
                if not font["post"].italicAngle:
                    caps.extend(("uni030B", "hungarumlaut", "circumflex"))
                    for name in ("Iogonek", "Iogonek.ss01"):
                        self.assertEqual(glyf[name].components[1].y, 0, name)
                for name in caps:
                    self.assertEqual(glyf[name].yMax, font["OS/2"].sCapHeight, name)

    def test_variable_contours(self):
        for style in STYLES:
            font = hb.Font(hb.Face((VARIABLE / style).read_bytes()))

            def path(name, font=font):
                result = pathops.Path()
                font.draw_glyph_with_pen(font.get_glyph_from_name(name), result.getPen())
                return result

            for weight, size, grade in product((100, 400, 560, 1000), (9, 14, 40), (-100, 0, 100)):
                font.set_variations({"wght": weight, "opsz": size, "GRAD": grade})
                with self.subTest(style=style, weight=weight, size=size, grade=grade):
                    for name in ("quotedblleft.ss08", "quotedblright.ss08"):
                        winding = tuple(c.clockwise for c in path(name).contours)
                        self.assertEqual(winding, (True, False, False), name)
                    for name in ("colon", "hyphen", "uni20A8"):
                        # The alternate's wider cell only translates the ink.
                        regular, alternate = path(name).points, path(name + ".ss02").points
                        self.assertEqual(len(regular), len(alternate))
                        shift = alternate[0][0] - regular[0][0]
                        for (x, y), (a, b) in zip(regular, alternate):
                            self.assertAlmostEqual(a - x, shift, delta=.001, msg=name)
                            self.assertAlmostEqual(b, y, delta=.001, msg=name)


if __name__ == "__main__":
    unittest.main()
