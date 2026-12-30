"""Offline preflight for Waka Sans's proposed Fontsource GitHub release recipe."""

import re
import stat
from fnmatch import fnmatchcase
from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

ASSET = "WakaSans-*[0-9].zip"
# Keep this independent of build.FONTS so renames cannot change both sides.
# fontsource/font-files, sources/waka-sans/metadata.json (196f02ba).
STYLES = ("Thin", "ExtraLight", "Light", "Regular", "Medium",
          "SemiBold", "Bold", "ExtraBold", "Black", "Ultra")
ORIGINALS = {
    f"WakaSans-{name}.ttf"
    for style in STYLES
    for name in (style, "Italic" if style == "Regular" else style + "Italic")
} | {"WakaSans[GRAD,opsz,wght].ttf", "WakaSans-Italic[GRAD,opsz,wght].ttf"}

# Normalized standalone v1.0.8 OFL.txt, including both copyright notices.
# An intentional license change requires manual review before updating this.
OFL_SHA256 = "058dd9f78f3b30d6c9b0a00f09f4fe587d01574c4ba0dc02446e25f9a181cb41"
NOTICE = re.compile(r"^(ofl|licen[cs]e|copyright|notice)([._ -]|$)", re.IGNORECASE)
MIB = 1024 * 1024


def _normalized_notice(data):
    # Match packages/recipes/src/archive.ts in fontsource/fontsource (6ed76df0).
    lines = data.replace(b"\r\n", b"\n").split(b"\n")
    return b"\n".join(line.rstrip(b" \t") for line in lines).rstrip(b"\n")


def _check_contents(archive, wrapper, release):
    entries = archive.infolist()
    if len(entries) > 10_000:
        raise ValueError("Too many Fontsource ZIP entries")
    seen, fonts = set(), set()
    size = 0
    ofl, log = f"{wrapper}/OFL.txt", f"{wrapper}/FONTLOG.txt"
    for info in entries:
        path = info.orig_filename
        parts = path.split("/")
        if (path in seen or parts[0] != wrapper or len(parts) < 2
                or any(part in {"", ".", ".."} for part in parts)
                or re.search(r"[\\:\x00-\x1f\x7f-\x9f]", path)
                or stat.S_ISLNK(info.external_attr >> 16)):
            raise ValueError(f"Unsafe or duplicate Fontsource ZIP entry: {path!r}")
        seen.add(path)
        name = parts[-1]
        if path not in (ofl, log) and (NOTICE.match(name) or name.lower() == "fontlog.txt"):
            raise ValueError(f"Unexpected license notice or FONTLOG: {path}")
        if name.lower().endswith(".ttf"):
            if name in fonts:
                raise ValueError(f"Ambiguous Fontsource basename: {name}")
            fonts.add(name)
        if name in ORIGINALS or path in (ofl, log):
            if not info.file_size or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                raise ValueError(f"Empty or unsupported Fontsource ZIP entry: {path}")
            if path in (ofl, log) and info.file_size > MIB:
                raise ValueError(f"Fontsource notice exceeds 1 MiB: {path}")
            if path != log:
                size += max(info.compress_size, info.file_size)

    if size > 256 * MIB:
        raise ValueError("Unpacked Fontsource originals exceed 256 MiB")
    if fonts != ORIGINALS:
        raise ValueError(f"Unexpected Fontsource TTF set: missing {sorted(ORIGINALS - fonts)}, "
                         f"extra {sorted(fonts - ORIGINALS)}")
    if not {ofl, log} <= seen:
        raise ValueError("Waka Sans must ship a standalone OFL.txt and a separate FONTLOG.txt")
    if sha256(_normalized_notice(archive.read(ofl))).hexdigest() != OFL_SHA256:
        raise ValueError("OFL.txt or copyright credits changed. Review before updating Fontsource.")
    history = archive.read(log)
    if (f"Waka Sans {release} (".encode() not in history
            or b"Copyright 2014 The DM Sans Project Authors" not in history):
        raise ValueError("FONTLOG.txt lacks the current release or upstream credit")


def check_fontsource_archive(root, release):
    """Validate the current release only. build.check_release checks all file bytes."""
    wrapper = f"WakaSans-{release}"
    complete = root / f"{wrapper}.zip"
    # The repository also keeps historical ZIPs, unlike a single GitHub release.
    matches = [p for p in root.iterdir() if fnmatchcase(p.name, ASSET)
               and (p.stem == wrapper or p.stem.startswith(wrapper + "-"))]
    if matches != [complete] or not complete.is_file():
        raise ValueError(f"Expected only {complete.name} to match {ASSET}, got "
                         f"{sorted(p.name for p in matches)}")
    if not 0 < complete.stat().st_size <= 128 * MIB:
        raise ValueError("Fontsource ZIP must be nonempty and at most 128 MiB")
    try:
        with ZipFile(complete) as archive:
            _check_contents(archive, wrapper, release)
    except BadZipFile as error:
        raise ValueError(f"Invalid Fontsource ZIP: {error}") from error
