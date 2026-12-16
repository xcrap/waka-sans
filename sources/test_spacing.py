"""Check the positioning and metrics in the compiled Waka Sans files."""

from pathlib import Path
import unittest

from fontTools.misc.roundTools import otRound
from fontTools.ttLib import TTFont
from fontTools.varLib.varStore import VarStoreInstancer

if __package__:
    from .spacing import InkProfile, bounds, pair_adjustments, varied
else:
    from spacing import InkProfile, bounds, pair_adjustments, varied


FONTS = Path(__file__).resolve().parents[1] / "fonts"


class SpacingTest(unittest.TestCase):
    def test_pairs(self):
        cases = {
            (100, 40): "Pí íl Ní Cí lí og bg pg 3X īī",
            (325, 39.5): "Æī Ǽī",
            (400, 40): "tt TT rt qj",
            (500, 40): "fí Fí Tí",
            (1000, 40): "Tã A1 L1 Qj",
        }
        for path in (FONTS / "variable").glob("*.ttf"):
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                gpos = font["GPOS"].table
                kern = next(f.Feature for f in gpos.FeatureList.FeatureRecord
                            if f.FeatureTag == "kern")
                self.assertEqual(len(kern.LookupListIndex), 2)
                lookup = gpos.LookupList.Lookup[kern.LookupListIndex[1]]
                additions = {(left, p.SecondGlyph): p.Value1
                             for sub in lookup.SubTable
                             for left, group in zip(sub.Coverage.glyphs, sub.PairSet)
                             for p in group.PairValueRecord}
                for (weight, size), pairs in cases.items():
                    loc = font.normalizeLocation({"wght": weight, "opsz": size})
                    glyphs = font.getGlyphSet(location=loc, normalized=True)
                    delta = VarStoreInstancer(font["GDEF"].table.VarStore, font["fvar"].axes, loc)
                    original = pair_adjustments(font, delta)
                    for pair in pairs.split():
                        with self.subTest(font=path.name, pair=pair, weight=weight, size=size):
                            a, b = [cmap[ord(c)] for c in pair]
                            advance = glyphs[a].width + original(a, b)
                            value = additions.get((a, b))
                            if value:
                                advance += varied(value.XAdvance, getattr(value, "XAdvDevice", None), delta)
                            end = InkProfile(glyphs, a).right
                            start = InkProfile(glyphs, b).left
                            for row in end.keys() & start.keys():
                                self.assertGreater(advance + start[row] - end[row], 0)

    def test_marks(self):
        for path in (FONTS / "variable").glob("*.ttf"):
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                table = next(l.SubTable[0] for l in font["GPOS"].table.LookupList.Lookup
                             if l.LookupType == 4)
                bases = dict(zip(table.BaseCoverage.glyphs, table.BaseArray.BaseRecord))
                marks = dict(zip(table.MarkCoverage.glyphs, table.MarkArray.MarkRecord))
                for weight, size in ((100, 40), (400, 9), (400, 24), (1000, 40)):
                    loc = font.normalizeLocation({"wght": weight, "opsz": size})
                    glyphs = font.getGlyphSet(location=loc, normalized=True)
                    delta = VarStoreInstancer(font["GDEF"].table.VarStore, font["fvar"].axes, loc)

                    def coord(anchor, axis):
                        return varied(getattr(anchor, axis + "Coordinate"),
                                      getattr(anchor, axis + "DeviceTable", None), delta)

                    for base, mark in ("M\u0307", "V\u0307", "Ô\u0301", "Â\u0301",
                                       "Ê\u0301", "Ê\u0303", "Ü\u0301"):
                        with self.subTest(font=path.name, base=base, mark=mark, weight=weight, size=size):
                            a, b = cmap[ord(base)], cmap[ord(mark)]
                            rec = marks[b]
                            anchor = bases[a].BaseAnchor[rec.Class]
                            self.assertIsNotNone(anchor)
                            y = coord(anchor, "Y") - coord(rec.MarkAnchor, "Y")
                            left, _, right, top = bounds(glyphs, a)
                            x0, bottom, x1, _ = bounds(glyphs, b)
                            self.assertGreater(y + bottom, top)
                            if base in "MV" and not font["post"].italicAngle:
                                x = coord(anchor, "X") - coord(rec.MarkAnchor, "X")
                                self.assertAlmostEqual(x + (x0 + x1) / 2, (left + right) / 2, delta=3)

    def test_tabular_widths(self):
        for extension in ("ttf", "otf"):
            paths = sorted((FONTS / extension).glob("*." + extension))
            self.assertEqual(len(paths), 20)
            for path in paths:
                suffix = "-Italic" if "Italic" in path.name else ""
                variable = FONTS / "variable" / f"WakaSans{suffix}[opsz,wght].ttf"
                with self.subTest(font=path.name), TTFont(path) as static, TTFont(variable) as vf:
                    loc = {"wght": static["OS/2"].usWeightClass, "opsz": 14}
                    glyphs = vf.getGlyphSet(location=loc)
                    names = [name for name in static.getGlyphOrder() if name.endswith(".tnum")]
                    self.assertEqual(len(names), 10)
                    expected = otRound(glyphs["zero"].width)
                    for name in names:
                        self.assertEqual(static["hmtx"][name][0], expected)
                        self.assertEqual(otRound(glyphs[name].width), expected)


if __name__ == "__main__":
    unittest.main()
