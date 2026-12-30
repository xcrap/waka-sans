"""Verify the downloadable and npm webfont pairs, including shaping after decompression."""

import json
import tarfile
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from fontTools.ttLib import TTFont

if __package__:
    from . import build, distribution
else:
    import build
    import distribution


class DistributionTest(unittest.TestCase):
    def test_webfonts_in_release_archives(self):
        for name in (build.PACKAGE, build.PACKAGE + "-Web"):
            with ZipFile(build.ROOT / f"{name}.zip") as archive:
                for ttf, woff in zip(build.FONTS["Variable"], build.FONTS["Web"]):
                    with self.subTest(kit=name, font=woff):
                        distribution.check_webfont(build.ROOT / ttf, archive.read(f"{name}/{woff}"))

    def test_missing_stylistic_set(self):
        data = BytesIO()
        with TTFont(build.ROOT / build.FONTS["Web"][0]) as font:
            for record in font["GSUB"].table.FeatureList.FeatureRecord:
                if record.FeatureTag == "ss02":
                    record.FeatureTag = "ss03"
            font.save(data)
        with self.assertRaisesRegex(ValueError, "Missing GSUB features.*ss02"):
            distribution.check_webfont(build.ROOT / build.FONTS["Variable"][0], data.getvalue())

    def test_npm_tarball(self):
        paths = (*build.FONTS["Web"], *build.DOCS, build.CSS, "README.md", "package.json")
        files = {path: (build.ROOT / path).read_bytes() for path in paths}

        def verify(contents):
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "waka-sans.tgz"
                with tarfile.open(path, "w:gz") as archive:
                    for name, data in contents.items():
                        member = tarfile.TarInfo(f"package/{name}")
                        member.size = len(data)
                        archive.addfile(member, BytesIO(data))
                distribution.check_npm(path)

        verify(files)
        for name, data, error in (
            ("package.json", b'{"version":"0.0.0"}', "Expected npm version"),
            ("package.json", json.dumps({"version": build.RELEASE}).encode(), "Stale package.json"),
            ("README.md", b"# Old release", "Stale README.md"),
            (build.CSS, b"", "Stale WakaSans.css"),
            ("OFL.txt", b"", "Stale OFL.txt"),
            (build.FONTS["Web"][1], files[build.FONTS["Web"][0]], "Stale .*Italic"),
            ("latin-ext.woff2", b"", "Unexpected or missing npm files"),
        ):
            with self.subTest(member=name), self.assertRaisesRegex(ValueError, error):
                verify({**files, name: data})
