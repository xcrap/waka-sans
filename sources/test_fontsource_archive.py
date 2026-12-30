"""Compatibility and failure cases for the Fontsource release ZIP."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

if __package__:
    from .fontsource_archive import check_fontsource_archive
else:
    from fontsource_archive import check_fontsource_archive


ROOT = Path(__file__).resolve().parents[1]
RELEASE = "2.3.10"
BUNDLE = f"WakaSans-{RELEASE}"


class FontsourceArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.zip = self.root / f"{BUNDLE}.zip"
        # Exercise the actual names from the build without recompressing the family.
        self.files = {p.relative_to(ROOT).as_posix(): b"font"
                      for kit in ("ttf", "variable")
                      for p in (ROOT / "fonts" / kit).glob("*.ttf")}
        self.files["OFL.txt"] = (ROOT / "OFL.txt").read_bytes()
        self.files["FONTLOG.txt"] = (f"Waka Sans {RELEASE} (test)\n"
                                     "Copyright 2014 The DM Sans Project Authors").encode()

    def check(self, extra=None):
        with ZipFile(self.zip, "w") as archive:
            for path, data in self.files.items():
                archive.writestr(f"{BUNDLE}/{path}", data)
            if extra:
                archive.writestr(extra, b"extra")
        check_fontsource_archive(self.root, RELEASE)

    def test_selects_only_complete_current_release(self):
        for stem in ("WakaSans-2.3.1", BUNDLE + "-TTF", BUNDLE + "-Variable"):
            (self.root / f"{stem}.zip").touch()
        with self.assertRaisesRegex(ValueError, "Expected only"):
            check_fontsource_archive(self.root, RELEASE)
        self.check()
        (self.root / f"{BUNDLE}-Web2.zip").touch()
        with self.assertRaisesRegex(ValueError, "Expected only"):
            self.check()

    def test_exact_originals(self):
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.check(f"{BUNDLE}/backup/WakaSans-Italic.ttf")
        with self.assertRaisesRegex(ValueError, "extra"):
            self.check(f"{BUNDLE}/fonts/ttf/Extra.ttf")
        self.files["fonts/ttf/Renamed.ttf"] = self.files.pop("fonts/ttf/WakaSans-Ultra.ttf")
        with self.assertRaisesRegex(ValueError, "missing.*WakaSans-Ultra"):
            self.check()

    def test_normalization_preserves_credits_and_license(self):
        ofl = self.files["OFL.txt"].replace(b"\r\n", b"\n")
        self.files["OFL.txt"] = ofl.replace(b"\n", b" \t\r\n") + b"\n\t "
        self.check()
        for change in (ofl.replace(b"DM Sans", b"DM"), ofl.replace(b"Waka Sans", b"Waka"),
                       ofl.replace(b"1.1", b"1.0"), ofl + self.files["FONTLOG.txt"]):
            self.files["OFL.txt"] = change
            with self.assertRaisesRegex(ValueError, "OFL.txt or copyright"):
                self.check()

    def test_separate_notices_and_history(self):
        for path in ("LICENSE.md", "fonts/NOTICE", "fonts/ttf/ofl.txt", "backup/FONTLOG.txt"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unexpected license"):
                self.check(f"{BUNDLE}/{path}")
        for name in ("OFL.txt", "FONTLOG.txt"):
            data = self.files.pop(name)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "standalone"):
                self.check()
            self.files[name] = data
        self.files["FONTLOG.txt"] = b"stale"
        with self.assertRaisesRegex(ValueError, "upstream credit"):
            self.check()

    def test_unsafe_members(self):
        link = ZipInfo(f"{BUNDLE}/link")
        link.external_attr = 0o120777 << 16
        for path in (link, "/other", "other/file", f"{BUNDLE}/../file",
                     f"{BUNDLE}/foo\\file", f"{BUNDLE}/a//b", f"{BUNDLE}/a\tb"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unsafe"):
                self.check(path)
