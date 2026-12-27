"""Protect the character inventory and OpenType choices in every format."""

from pathlib import Path
import tempfile
import unittest

from fontTools.ttLib import TTFont

if __package__:
    from .build import FAMILY_FILES
    from .inventory import inventory, write_inventory
else:
    from build import FAMILY_FILES
    from inventory import inventory, write_inventory


ROOT = Path(__file__).resolve().parents[1]


class FeatureTest(unittest.TestCase):
    def test_inventory(self):
        path = ROOT / "fonts/variable/WakaSans[opsz,wght].ttf"
        with TTFont(path) as font:
            groups, _ = inventory(font)
            chars = "".join(chars for _, chars in groups)
            self.assertCountEqual(map(ord, chars), font.getBestCmap().keys())
            self.assertIn("Ω", chars)
            self.assertNotIn("Ω", chars)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "glyph-data.js"
            write_inventory(path, output)
            self.assertEqual(output.read_bytes(), (ROOT / output.name).read_bytes())

    def test_features(self):
        with TTFont(ROOT / "fonts/variable/WakaSans[opsz,wght].ttf") as regular:
            expected = regular.getBestCmap()
        for filename in FAMILY_FILES:
            with self.subTest(path=filename), TTFont(ROOT / filename) as font:
                cmap = font.getBestCmap()
                self.assertEqual(cmap, expected)
                gsub = font["GSUB"].table
                features = {r.FeatureTag: r.Feature for r in gsub.FeatureList.FeatureRecord}
                self.assertEqual({tag for tag in features if tag.startswith("ss")}, {"ss01"})
                self.assertNotIn("calt", features)
                for tag in ("dlig", "sups", "subs", "sinf", "ss01", "frac", "ordn", "tnum", "liga", "locl"):
                    self.assertTrue(features[tag].LookupCount, tag)
                self.assertFalse(any(".ss0" in n and not n.endswith((".ss08", ".ss01")) for n in font.getGlyphOrder()))
                lookups = gsub.LookupList.Lookup
                sups = lookups[features["sups"].LookupListIndex[0]].SubTable[0].mapping
                for digit, raised in zip("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"):
                    self.assertEqual(sups[cmap[ord(digit)]], cmap[ord(raised)])
                icons = lookups[features["dlig"].LookupListIndex[0]].SubTable[0].ligatures
                self.assertTrue(any(l.LigGlyph == "arrowdown" for l in icons["a"]))
