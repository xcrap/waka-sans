"""Protect the character inventory and OpenType choices in every format."""

from pathlib import Path
import tempfile
import unittest

from fontTools.ttLib import TTFont

if __package__:
    from .build import FAMILY_FILES
    from .inventory import inventory, write_inventory
    from .test_numbers_ot import load_font
    from .test_shaping import shape
else:
    from build import FAMILY_FILES
    from inventory import inventory, write_inventory
    from test_numbers_ot import load_font
    from test_shaping import shape


ROOT = Path(__file__).resolve().parents[1]


class FeatureTest(unittest.TestCase):
    def test_inventory(self):
        path = ROOT / "fonts/variable/WakaSans[GRAD,opsz,wght].ttf"
        with TTFont(path) as font:
            groups, _ = inventory(font)
            chars = "".join(chars for _, chars in groups)
            self.assertCountEqual(map(ord, chars), font.getBestCmap().keys())
            self.assertIn("Ω", chars)
            self.assertIn("Ω", dict(groups)["Currency & math"])
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "glyph-data.js"
            write_inventory(path, output)
            self.assertEqual(output.read_bytes(), (ROOT / output.name).read_bytes())

    def test_features(self):
        with TTFont(ROOT / "fonts/variable/WakaSans[GRAD,opsz,wght].ttf") as regular:
            expected = regular.getBestCmap()
        for filename in FAMILY_FILES:
            with self.subTest(path=filename), TTFont(ROOT / filename) as font:
                cmap = font.getBestCmap()
                self.assertEqual(cmap, expected)
                gsub = font["GSUB"].table
                features = {r.FeatureTag: r.Feature for r in gsub.FeatureList.FeatureRecord}
                self.assertEqual({tag for tag in features if tag.startswith("ss")}, {"ss01", "ss02"})
                self.assertNotIn("calt", features)
                for tag in ("dlig", "sups", "subs", "sinf", "ss01", "ss02", "zero", "frac", "ordn", "tnum", "liga", "locl"):
                    self.assertTrue(features[tag].LookupCount, tag)
                self.assertFalse(any(".ss0" in n and not n.endswith((".ss08", ".ss01", ".ss02", ".ss02.zero")) for n in font.getGlyphOrder()))
                lookups = gsub.LookupList.Lookup
                sups = lookups[features["sups"].LookupListIndex[0]].SubTable[0].mapping
                for digit, raised in zip("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"):
                    self.assertEqual(sups[cmap[ord(digit)]], cmap[ord(raised)])

    def test_shortcut_boundaries(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as tt:
                font = load_font(ROOT / path)

                def ids(text, **features):
                    return [g.codepoint for g in shape(font, text, ss01=True, **features).glyph_infos]

                for token, name in (("arrow_down", "arrowdown"), ("arrow_up_down", "arrowupdn"),
                                    ("arrow_left_right_roundel", "arrowboth.ss08"),
                                    ("quote_open_roundel", "quotedblleft.ss08")):
                    icon = [tt.getGlyphID(name)]
                    self.assertNotEqual(ids(token), icon)
                    self.assertEqual(ids(token, dlig=True), icon)
                    self.assertEqual(ids(f"({token}),", dlig=True), ids("(") + icon + ids("),"))
                    self.assertEqual(ids(f"‘{token}’", dlig=True), ids("‘") + icon + ids("’"))
                for text in ("narrow_down", "arrow_downstream", "foo_arrow_down_bar",
                             "2arrow_left", "arrow_up3", "arrow_down_roundel_test",
                             "Éarrow_up", "arrow_upǥ", "quote_open_roundelX"):
                    self.assertEqual(ids(text, dlig=True), ids(text), text)

    def test_alternate_picker(self):
        for path in FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                gsub = font["GSUB"].table
                features = {r.FeatureTag: r.Feature for r in gsub.FeatureList.FeatureRecord}

                def options(tag):
                    choices = {}
                    for i in features[tag].LookupListIndex:
                        for sub in gsub.LookupList.Lookup[i].SubTable:
                            for name, alt in getattr(sub, "mapping", {}).items():
                                choices[name] = [alt]
                            for name, alts in getattr(sub, "alternates", {}).items():
                                self.assertNotIn(name, choices)
                                self.assertEqual(len(alts), len(set(alts)))
                                choices[name] = alts
                    return choices

                picker = options("aalt")
                self.assertEqual(picker["one"][:3], ["one.dnom", "one.numr", "uni00B9"])
                for tag in ("numr", "dnom", "sups", "subs", "tnum", "ss01", "ss02", "zero"):
                    for base, alts in options(tag).items():
                        self.assertTrue(set(alts).issubset(picker[base]), (base, tag))
                self.assertFalse(any(".ss08" in g for alts in picker.values() for g in alts))
