"""Verify the public family and style metadata of desktop and browser files."""

import unittest
from pathlib import Path

from fontTools.ttLib import TTFont

if __package__:
    from . import build
else:
    import build


ROOT = Path(__file__).resolve().parents[1]


class NamingTest(unittest.TestCase):
    def test_family_names(self):
        for path in build.FAMILY_FILES:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                names = font["name"]
                self.assertTrue(font["OS/2"].fsSelection & (1 << 8))
                for tag in ("dlng", "slng"):
                    self.assertEqual(font["meta"].data[tag], "Latn")
                self.assertIn("DM Sans Project Authors", names.getDebugName(0))
                self.assertIn("DM Sans", names.getDebugName(10))
                self.assertNotIn("copyright", names.getDebugName(10).lower())
                self.assertLessEqual(len(names.getDebugName(10)), 200)
                if names.getDebugName(1) == build.FAMILY:
                    self.assertIsNone(names.getDebugName(16))
                    self.assertIsNone(names.getDebugName(17))
                else:
                    self.assertEqual(names.getDebugName(16), build.FAMILY)
                    self.assertEqual(names.getDebugName(4), build.FAMILY + " " + names.getDebugName(17))
                if "fvar" in font:
                    suffix = "Italic" if font["post"].italicAngle else ""
                    self.assertEqual(names.getDebugName(25), build.PS_PREFIX + suffix)
                else:
                    self.assertIsNone(names.getDebugName(25))
                    if font["OS/2"].usWeightClass == 1000:
                        self.assertIn("Ultra", names.getDebugName(4))

    def test_axis_names_and_ranges(self):
        for path in build.FONTS["Variable"] + build.FONTS["Web"]:
            with self.subTest(path=path), TTFont(ROOT / path) as font:
                names = font["name"]
                ranges = {
                    a.axisTag: (a.minValue, a.defaultValue, a.maxValue, names.getDebugName(a.axisNameID))
                    for a in font["fvar"].axes
                }
                self.assertEqual(ranges, {
                    "opsz": (9, 14, 40, "Optical Size"),
                    "wght": (100, 400, 1000, "Weight"),
                    "GRAD": (-100, 0, 100, "Grade"),
                })
                stat = font["STAT"].table
                axes = stat.DesignAxisRecord.Axis
                self.assertEqual([axis.AxisTag for axis in axes], ["opsz", "wght", "GRAD", "ital"])
                self.assertEqual([axis.AxisOrdering for axis in axes], list(range(len(axes))))
                values = {a.AxisTag: {} for a in axes}
                for value in stat.AxisValueArray.AxisValue:
                    tag = axes[value.AxisIndex].AxisTag
                    values[tag][value.Value] = names.getDebugName(value.ValueNameID)
                    if tag == "opsz":
                        self.assertFalse(value.Flags & 2)
                self.assertEqual(values["opsz"], {pt: f"{pt}pt" for pt in (9, 14, 18, 24, 36)})
                self.assertEqual(values["wght"], {w: build.WEIGHTS[w] for w in range(100, 901, 100)})
                self.assertEqual(values["GRAD"], {0: "Normal"})
                self.assertEqual(values["ital"], {1: "Italic"} if font["post"].italicAngle else {0: "Roman"})
