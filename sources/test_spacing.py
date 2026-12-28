"""Check the positioning and metrics in the compiled Waka Sans files."""

from pathlib import Path
import unittest

from fontTools.misc.roundTools import otRound
from fontTools.ttLib import TTFont
from fontTools.varLib.varStore import VarStoreInstancer

if __package__:
    from .spacing import InkProfile, bounds, pair_adjustments, position_subtables, varied
else:
    from spacing import InkProfile, bounds, pair_adjustments, position_subtables, varied


FONTS = Path(__file__).resolve().parents[1] / "fonts"


class SpacingTest(unittest.TestCase):
    def test_band_filter_preserves_close_rows(self):
        # Try an origin just inside the required clearance for each pair.
        # This includes accents above the capitals and negative rows below j.
        for path in (FONTS / "variable").glob("*.ttf"):
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                gs = font.getGlyphSet(location={"wght": 560, "opsz": 37})
                profiles = [InkProfile(gs, cmap[ord(c)]) for c in "(jÍ&A-fTãog"]
                for a in profiles:
                    for b in profiles:
                        rows = a.right.keys() & b.left.keys()
                        if rows:
                            contact = max(a.right[r] - b.left[r] for r in rows)
                            self.assertTrue(a.may_touch(b, contact + 17.9, 18))
                        self.assertFalse(a.may_touch(b, a.xmax - b.xmin + 19, 18))

    def test_pairs(self):
        cases = {
            (100, 40): "Pí íl Ní Cí lí og bg pg 3X īī",
            (325, 39.5): "Æī Ǽī",
            (400, 40): "tt TT rt qj (Í &A",
            (500, 40): "fí Fí Tí",
            (560, 37): "(j (Í &A",
            (1000, 40): "Tã A1 L1 Qj -f -t",
        }
        for weight in range(100, 1001, 100):
            for size in (9, 14, 24, 32, 40):
                cases[weight, size] = cases.get((weight, size), "") + " (j"
        for path in (FONTS / "variable").glob("*.ttf"):
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                gpos = font["GPOS"].table
                kern = next(f.Feature for f in gpos.FeatureList.FeatureRecord
                            if f.FeatureTag == "kern")
                # The inherited kerning is followed by local corrections and
                # display-size adjustments. Both can apply to the same pair.
                self.assertEqual(len(kern.LookupListIndex), 3)
                additions = {}
                for index in kern.LookupListIndex[1:]:
                    for sub in position_subtables(gpos.LookupList.Lookup[index]):
                        for left, group in zip(sub.Coverage.glyphs, sub.PairSet):
                            for p in group.PairValueRecord:
                                additions.setdefault((left, p.SecondGlyph), []).append(p.Value1)
                for (weight, size), pairs in cases.items():
                    loc = font.normalizeLocation({"wght": weight, "opsz": size})
                    glyphs = font.getGlyphSet(location=loc, normalized=True)
                    delta = VarStoreInstancer(font["GDEF"].table.VarStore, font["fvar"].axes, loc)
                    original = pair_adjustments(font, delta)
                    for pair in pairs.split():
                        with self.subTest(font=path.name, pair=pair, weight=weight, size=size):
                            a, b = [cmap[ord(c)] for c in pair]
                            advance = glyphs[a].width + original(a, b)
                            for value in additions.get((a, b), ()):
                                advance += varied(value.XAdvance, getattr(value, "XAdvDevice", None), delta)
                            end = InkProfile(glyphs, a).right
                            start = InkProfile(glyphs, b).left
                            for row in end.keys() & start.keys():
                                self.assertGreater(advance + start[row] - end[row], 0)

    def test_marks(self):
        for path in (FONTS / "variable").glob("*.ttf"):
            with TTFont(path) as font:
                cmap = font.getBestCmap()
                table = next(sub for lookup in font["GPOS"].table.LookupList.Lookup
                             for sub in position_subtables(lookup) if hasattr(sub, "BaseArray"))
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

                    for base, mark in ("O\u0328", "o\u0328", "Ō\u0328", "D\u0327", "H\u0327"):
                        with self.subTest(font=path.name, base=base, mark=mark, weight=weight, size=size):
                            a, b = cmap[ord(base)], cmap[ord(mark)]
                            rec = marks[b]
                            anchor = bases[a].BaseAnchor[rec.Class]
                            self.assertIsNotNone(anchor)
                            x, y = coord(anchor, "X"), coord(anchor, "Y")
                            self.assertAlmostEqual(y, 0, delta=5)
                            if mark == "\u0328":
                                self.assertAlmostEqual(x, InkProfile(glyphs, a).right[0], delta=5)
                            else:
                                left, _, right, _ = bounds(glyphs, a)
                                self.assertAlmostEqual(x, (left + right) / 2, delta=(right - left) / 4)

    def test_tabular_widths(self):
        for extension in ("ttf", "otf"):
            paths = sorted((FONTS / extension).glob("*." + extension))
            self.assertEqual(len(paths), 20)
            for path in paths:
                suffix = "-Italic" if "Italic" in path.name else ""
                variable = FONTS / "variable" / f"WakaSans{suffix}[GRAD,opsz,wght].ttf"
                with self.subTest(font=path.name), TTFont(path) as static, TTFont(variable) as vf:
                    loc = {"wght": static["OS/2"].usWeightClass, "opsz": 14}
                    glyphs = vf.getGlyphSet(location=loc)
                    static_glyphs = static.getGlyphSet()
                    names = [name for name in static.getGlyphOrder() if name.endswith(".tnum")]
                    self.assertEqual(len(names), 10)
                    with TTFont(FONTS / "variable" / "WakaSans[GRAD,opsz,wght].ttf") as upright:
                        expected = otRound(upright.getGlyphSet(location=loc)["zero"].width)
                    for name in names:
                        self.assertEqual(static["hmtx"][name][0], expected)
                        self.assertEqual(otRound(glyphs[name].width), expected)
                        # Allow for variation interpolation and CFF rounding.
                        for gs in (static_glyphs, glyphs):
                            left, _, right, _ = bounds(gs, name)
                            self.assertAlmostEqual((left + right) / 2, expected / 2, delta=4)


if __name__ == "__main__":
    unittest.main()
