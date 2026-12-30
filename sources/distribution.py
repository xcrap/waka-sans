"""Check the Waka Sans webfonts delivered to users. Pass an npm .tgz to the CLI."""

import argparse
import json
import tarfile
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

if __package__:
    from . import build
else:
    import build


REQUIRED_FEATURES = {
    "GSUB": {"aalt", "case", "ccmp", "dlig", "dnom", "frac", "liga", "locl", "numr",
             "ordn", "sinf", "ss01", "ss02", "subs", "sups", "tnum", "zero"},
    "GPOS": {"calt", "case", "kern", "mark", "mkmk"},
}

# Include both halves of case (mark substitution and punctuation positioning)
# and kerning pairs that cross the boundary between Latin and Latin Extended.
PROBES = (
    ("aalt", "1"), ("case", "Q\u0308"), ("case", "ABC-DEF"),
    ("dlig", "arrow_down"), ("ordn", "1st"), ("sinf", "2"),
    ("ss01", "Il"), ("ss02", "12:34:56"), ("subs", "2"), ("sups", "2"),
    ("zero", "0"), ("tnum", "0123456789"), ("frac", "1/20"),
    ("kern", "Wī"), ("kern", "Tě"), ("liga", "ff"), ("calt", "+€12,50"),
    ("sups", "−"), ("subs", "+"), ("ss02", "≈"),
)


def layout(font, text, **features):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    return [(g.codepoint, g.cluster, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for g, p in zip(buf.glyph_infos, buf.glyph_positions)]


def check_shaping(desktop, web):
    for weight, size, grade in ((400, 14, 0), (100, 9, -100), (700, 14, 0),
                                (560, 37, 45), (1000, 40, 100)):
        loc = {"wght": weight, "opsz": size, "GRAD": grade}
        desktop.set_variations(loc)
        web.set_variations(loc)
        for tag, text in PROBES:
            normal = layout(web, text)
            toggle = {tag: tag not in {"kern", "liga", "calt"}}
            changed = layout(web, text, **toggle)
            if normal == changed:
                raise ValueError(f"{tag} has no effect on {text!r} at {loc}")
            if normal != layout(desktop, text) or changed != layout(desktop, text, **toggle):
                raise ValueError(f"{tag} differs from desktop for {text!r} at {loc}")
        for timer in ("00:00:00", "12:34:56", "11:11:11"):
            advances = [item[2] for item in layout(web, timer, ss02=True)]
            if advances != [700, 700, 270, 700, 700, 270, 700, 700]:
                raise ValueError(f"Unstable ss02 timer {timer!r} at {loc}: {advances}")
        desktop.set_variations(dict(loc, GRAD=0))
        sample = "Waka Sans · Açores · Wī Tě · 12:34:56"
        if layout(web, sample) != layout(desktop, sample):
            raise ValueError(f"Grade changed text layout at {loc}")


def check_webfont(ttf_path, data):
    """Compare a WOFF2 archive member with its variable desktop counterpart."""
    with TTFont(ttf_path) as desktop, TTFont(BytesIO(data)) as web:
        if web.flavor != "woff2":
            raise ValueError("Expected a WOFF2 font")
        if web["name"].getDebugName(5) != "Version " + build.VERSION:
            raise ValueError("Incorrect webfont version")
        if web.getBestCmap() != desktop.getBestCmap():
            raise ValueError("Webfont character coverage differs from desktop")
        if web.reader["fvar"] != desktop.reader["fvar"]:
            raise ValueError("Webfont axes or named instances differ from desktop")
        for table, required in REQUIRED_FEATURES.items():
            tags = {r.FeatureTag for r in web[table].table.FeatureList.FeatureRecord}
            if required - tags:
                raise ValueError(f"Missing {table} features: {sorted(required - tags)}")
            if web.reader[table] != desktop.reader[table]:
                raise ValueError(f"Webfont {table} table differs from desktop")

        # HarfBuzz takes sfnt bytes. Decompress the packaged font in memory.
        sfnt = BytesIO()
        web.flavor = None
        web.save(sfnt)
    check_shaping(hb.Font(hb.Face(ttf_path.read_bytes())), hb.Font(hb.Face(sfnt.getvalue())))


def check_npm(path):
    """Read npm pack output without unpacking it into the source tree."""
    docs = (*build.DOCS, build.CSS, "README.md")
    required = {f"package/{name}" for name in (*docs, *build.FONTS["Web"], "package.json")}
    with tarfile.open(path, "r:gz") as archive:
        names = archive.getnames()
        if len(set(names)) != len(names):
            raise ValueError("Duplicate npm archive member")
        if set(names) != required:
            raise ValueError(f"Unexpected or missing npm files: {sorted(required ^ set(names))}")

        def read(name):
            member = archive.getmember(f"package/{name}")
            if not member.isfile():
                raise ValueError(f"Expected a regular file: {name}")
            with archive.extractfile(member) as stream:
                return stream.read()

        manifest = json.loads(read("package.json"))
        if manifest.get("version") != build.RELEASE:
            raise ValueError(f"Expected npm version {build.RELEASE}")
        if manifest != json.loads((build.ROOT / "package.json").read_bytes()):
            raise ValueError("Stale package.json")
        for doc in docs:
            if read(doc) != (build.ROOT / doc).read_bytes():
                raise ValueError(f"Stale {doc}")
        for ttf, woff in zip(build.FONTS["Variable"], build.FONTS["Web"]):
            data = read(woff)
            if data != (build.ROOT / woff).read_bytes():
                raise ValueError(f"Stale {woff}")
            check_webfont(build.ROOT / ttf, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tarball", type=Path)
    args = parser.parse_args()
    check_npm(args.tarball)
    print(f"{args.tarball}: Waka Sans {build.RELEASE} upright and italic webfonts verified")
