"""Release safety and compatibility checks for the packaged Waka Sans family."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote
from zipfile import ZipFile

from fontTools.misc.timeTools import timestampSinceEpoch
from fontTools.ttLib import TTFont

if __package__:
    from . import build
else:
    import build


ROOT = Path(__file__).resolve().parents[1]


class ReleaseTest(unittest.TestCase):
    def test_font_release_metadata(self):
        modified = timestampSinceEpoch(build.RELEASE_DATE.timestamp())
        for path in build.FAMILY_FILES:
            with self.subTest(font=path), TTFont(ROOT / path) as font:
                self.assertEqual(font["head"].modified, modified)
                self.assertAlmostEqual(font["head"].fontRevision, float(build.VERSION), places=4)
                self.assertEqual(font["name"].getDebugName(5), "Version " + build.VERSION)
                self.assertEqual(font["name"].getDebugName(16), build.FAMILY)

    def test_release_manifest_and_hashes(self):
        build.check_release(ROOT)
        counts = {"": 48, "-Variable": 5, "-TTF": 23, "-OTF": 23, "-Web": 6}
        for suffix, count in counts.items():
            name = build.PACKAGE + suffix
            with self.subTest(kit=name), ZipFile(ROOT / f"{name}.zip") as package:
                files = package.namelist()
                self.assertEqual(len(files), count)
                self.assertEqual(len(set(files)), count)
                for doc in ("INSTALL.md", "FONTLOG.txt", "OFL.txt"):
                    self.assertIn(f"{name}/{doc}", files)
                for info in package.infolist():
                    self.assertEqual(info.date_time, build.RELEASE_DATE.timetuple()[:6])
                if suffix in ("", "-Web"):
                    css = package.read(f"{name}/WakaSans.css").decode()
                    urls = re.findall(r'url\("([^"]+)"\)', css)
                    self.assertEqual(len(urls), 2)
                    for url in urls:
                        self.assertIn(f"{name}/{unquote(url)}", files)

    def test_desktop_metadata(self):
        for path in (ROOT / "fonts/otf").glob("*.otf"):
            ttf = ROOT / "fonts/ttf" / (path.stem + ".ttf")
            with self.subTest(style=path.stem), TTFont(ttf) as src, TTFont(path) as otf:
                angle = src["post"].italicAngle
                self.assertEqual(angle < 0, "Italic" in path.stem)
                self.assertEqual(otf["post"].italicAngle, angle)
                self.assertEqual(otf["CFF "].cff.topDictIndex[0].ItalicAngle, angle)
                for field in ("caretSlopeRise", "caretSlopeRun", "caretOffset"):
                    self.assertEqual(getattr(otf["hhea"], field), getattr(src["hhea"], field))
                self.assertEqual(otf["name"].getDebugName(6), src["name"].getDebugName(6))
                self.assertEqual(otf["head"].modified, src["head"].modified)

    def test_webfonts(self):
        pairs = zip(build.FONTS["Variable"] + build.SOURCES,
                    build.FONTS["Web"] + build.REFERENCES)
        for ttf, webfont in pairs:
            with self.subTest(path=webfont), TTFont(ROOT / ttf) as src, TTFont(ROOT / webfont) as web:
                self.assertEqual(web.flavor, "woff2")
                self.assertEqual(src.getBestCmap(), web.getBestCmap())
                self.assertEqual(src["hmtx"].metrics, web["hmtx"].metrics)
                for tag in ("GSUB", "GPOS", "fvar", "HVAR"):
                    self.assertEqual(src.reader[tag], web.reader[tag], tag)

    def test_missing_input_preserves_previous_release(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for path in build.OUTPUTS:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(b"old")
            with self.assertRaises(FileNotFoundError):
                build.build(root)
            for path in build.OUTPUTS:
                self.assertEqual((root / path).read_bytes(), b"old")

    def test_interrupted_publication_restores_previous_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root / "stage"
            first, second = build.OUTPUTS[:2]
            for directory in (root, stage):
                (directory / first).parent.mkdir(parents=True, exist_ok=True)
            (root / first).write_bytes(b"old")
            (stage / first).write_bytes(b"new")
            (stage / second).write_bytes(b"added")
            # The next output is absent, simulating a failed move mid-publication.
            with self.assertRaises(FileNotFoundError):
                build.publish(stage, root)
            self.assertEqual((root / first).read_bytes(), b"old")
            self.assertFalse((root / second).exists())


if __name__ == "__main__":
    unittest.main()
