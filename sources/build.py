#!/usr/bin/env python3
"""
Waka Sans font family — build pipeline.

Waka Sans is a renamed derivative of DM Sans (Copyright 2014 The DM Sans Project
Authors, https://github.com/googlefonts/dm-fonts), used under the SIL Open
Font License 1.1. The OFL permits renamed derivatives; the license and
copyright notices are preserved in every generated font.

Inputs   : sources/original/DMSans[opsz,wght].ttf, DMSans-Italic[opsz,wght].ttf
Outputs  : fonts/variable/  WakaSans[opsz,wght].ttf, WakaSans-Italic[opsz,wght].ttf
           fonts/ttf/       20 static TTFs (Thin..Ultra, roman + italic)
           fonts/otf/       20 static OTFs (CFF outlines, for desktop use)
           fonts/webfonts/  variable WOFF2s (roman + italic)

Usage    : ../.venv/bin/python build.py   (from sources/), or any python
           with fonttools[woff] + brotli installed.
"""

import copy
import math
import os
import sys
import zipfile

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.qu2cuPen import Qu2CuPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._f_v_a_r import NamedInstance
from fontTools.varLib import instancer

if __package__:
    from .spacing import finish_positioning, tabular_deltas
else:
    from spacing import finish_positioning, tabular_deltas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "sources", "original")
VAR_DIR = os.path.join(ROOT, "fonts", "variable")
TTF_DIR = os.path.join(ROOT, "fonts", "ttf")
OTF_DIR = os.path.join(ROOT, "fonts", "otf")
WEB_DIR = os.path.join(ROOT, "fonts", "webfonts")

FAMILY = "Waka Sans"
FILE_PREFIX = "WakaSans"
PS_PREFIX = "WakaSans"
VERSION = "1.002"
RELEASE = "1.0.2"
COPYRIGHT = (
    "Copyright 2014 The DM Sans Project Authors "
    "(https://github.com/googlefonts/dm-fonts). "
    "Waka Sans modifications copyright 2026 The Waka Sans Project Authors."
)

# Units (per 1000 upm) shaved off every non-zero advance width: bakes a
# compact, logo-like default set (~letter-spacing: -0.012em) into the fonts.
TIGHTEN = 12

# Per-glyph horizontal scale factors. The named glyph is squeezed on its x
# axis (outline, metrics and variation deltas alike); composites that use it
# (accented forms) get their advance and component offsets scaled so marks
# stay centred. Accent outlines themselves are never distorted.
NARROW = {}

# The W/w keep their original diagonal construction but are condensed 20%
# at the skeleton level: stroke centrelines move together while each
# stroke keeps its drawn thickness, so the letter gets narrower without
# getting lighter. Rebuilt per weight/optical master so it holds from
# Thin to Ultra.
W_CONDENSE = 0.80

# Stylistic sets promoted to the default glyphs. The displaced forms are
# retired along with the feature itself, so only the new defaults remain.
PROMOTE_FEATURES = ["ss03", "ss07"]  # alt g, alt numbers

# Features removed outright (lookups detached; glyphs become unreachable).
# After this no stylistic sets are left in the fonts. The classic
# double-storey a stays the default; its alternative is retired.
REMOVE_FEATURES = ["ss01", "ss02", "ss04", "ss05", "ss06", "ss08"]

DESCRIPTION = (
    "Waka Sans is a compact, low-contrast geometric sans serif with tightened "
    "default spacing, a variable weight axis from Thin (100) to Ultra (1000) "
    "and an optical size axis (9-40). Waka Sans is a modified derivative of DM "
    "Sans, Copyright 2014 The DM Sans Project Authors "
    "(https://github.com/googlefonts/dm-fonts), used and redistributed under "
    "the SIL Open Font License, Version 1.1. Waka Sans is not affiliated with or "
    "endorsed by the original authors."
)

WEIGHTS = {
    100: "Thin",
    200: "ExtraLight",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "SemiBold",
    700: "Bold",
    800: "ExtraBold",
    900: "Black",
    1000: "Ultra",
}

STATIC_OPSZ = 14  # text-optimized master, matches the named instances


def clean_outputs():
    """Remove generated font files so a family rename cannot leave stale assets."""
    for directory in (VAR_DIR, TTF_DIR, OTF_DIR, WEB_DIR):
        os.makedirs(directory, exist_ok=True)
        for filename in os.listdir(directory):
            path = os.path.join(directory, filename)
            if os.path.isfile(path) and filename.lower().endswith(
                    (".ttf", ".otf", ".woff", ".woff2")):
                os.remove(path)
    for filename in os.listdir(ROOT):
        if filename.startswith(f"{FILE_PREFIX}-") and filename.endswith(".zip"):
            os.remove(os.path.join(ROOT, filename))


def create_release_archive():
    """Bundle installable fonts and required licensing files for site downloads."""
    archive_name = f"{FILE_PREFIX}-{RELEASE}.zip"
    archive_path = os.path.join(ROOT, archive_name)
    package_root = f"{FILE_PREFIX}-{RELEASE}"
    with zipfile.ZipFile(
            archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for filename in ("README.md", "OFL.txt", "FONTLOG.txt"):
            archive.write(
                os.path.join(ROOT, filename),
                os.path.join(package_root, filename),
            )
        for directory in (VAR_DIR, TTF_DIR, OTF_DIR, WEB_DIR):
            for filename in sorted(os.listdir(directory)):
                path = os.path.join(directory, filename)
                if os.path.isfile(path):
                    archive.write(
                        path,
                        os.path.join(package_root, os.path.relpath(path, ROOT)),
                    )
    print("ZIP ", os.path.relpath(archive_path, ROOT))


def set_name(name_table, string, name_id):
    name_table.setName(string, name_id, 3, 1, 0x409)  # Windows
    name_table.setName(string, name_id, 1, 0, 0)      # Macintosh


def rename_variable(font, italic):
    """Rebrand a DM Sans VF as Waka Sans and add the Ultra (1000) instance."""
    name = font["name"]

    # Blind rebrand of every record (covers IDs 3, 25, STAT names, etc.),
    # then targeted rewrites of the identity records. The copyright (0) and
    # license (13, 14) records must keep the original notice per the OFL.
    for rec in name.names:
        if rec.nameID in (0, 13, 14):
            continue
        s = rec.toUnicode()
        s = s.replace("DM Sans", FAMILY).replace("DMSans", PS_PREFIX)
        s = s.replace("ExtraBlack", "Ultra")
        rec.string = s

    sub = "Italic" if italic else "Regular"
    ps_suffix = "Italic" if italic else "Regular"
    set_name(name, COPYRIGHT, 0)
    set_name(name, FAMILY, 1)
    set_name(name, sub, 2)
    set_name(name, f"{VERSION};WAKASANS;{PS_PREFIX}-{ps_suffix}", 3)
    set_name(name, f"{FAMILY} {sub}".strip(), 4)
    set_name(name, f"Version {VERSION}", 5)
    set_name(name, f"{PS_PREFIX}-{ps_suffix}", 6)
    set_name(name, DESCRIPTION, 10)
    set_name(name, FAMILY, 16)
    set_name(name, sub, 17)
    set_name(name, PS_PREFIX, 25)  # variations PostScript name prefix

    # Named instance for wght=1000 ("Ultra"), matching the existing pattern
    # of pinning opsz at 14 for named instances.
    target = "Ultra Italic" if italic else "Ultra"
    ultra_id = None
    for rec in name.names:
        if rec.platformID == 3 and rec.toUnicode() == target:
            ultra_id = rec.nameID
            break
    if ultra_id is None:
        ultra_id = name.addName(target)
    fvar = font["fvar"]
    if not any(i.coordinates.get("wght") == 1000 for i in fvar.instances):
        inst = NamedInstance()
        inst.subfamilyNameID = ultra_id
        inst.coordinates = {"opsz": float(STATIC_OPSZ), "wght": 1000.0}
        fvar.instances.append(inst)

    font["head"].fontRevision = float(VERSION)
    return font


def tighten_spacing(font, amount=TIGHTEN):
    """Shave `amount` units off every non-zero advance width.

    Reducing each advance by a constant tightens every inter-glyph gap
    uniformly, exactly like negative tracking. Zero-width glyphs (combining
    marks) are left alone. HVAR/gvar deltas are relative, so the variable
    space stays consistent and instanced statics inherit the change.
    """
    hmtx = font["hmtx"]
    for gname in font.getGlyphOrder():
        adv, lsb = hmtx[gname]
        if adv > 0:
            hmtx[gname] = (max(1, adv - amount), lsb)
    if "OS/2" in font:
        font["OS/2"].recalcAvgCharWidth(font)


def _feature_mappings(gsub, tag):
    """Collect {default: alternate} from every single-substitution lookup of
    the GSUB feature `tag`."""
    lookups = gsub.LookupList.Lookup
    mapping = {}
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag != tag:
            continue
        for li in fr.Feature.LookupListIndex:
            lk = lookups[li]
            for st in lk.SubTable:
                if lk.LookupType == 7:
                    st = st.ExtSubTable
                if hasattr(st, "mapping"):
                    mapping.update(st.mapping)
    return mapping


def promote_and_strip_features(font):
    """Swap PROMOTE_FEATURES alternates into the default slots, then detach
    both those and REMOVE_FEATURES so the retired forms stay unreachable.

    Every pair from the feature is swapped in full (outline, metrics,
    variations). Swapped composites then get their component references
    routed through the swap map so each side keeps its own tuned base,
    accent offsets and advance widths.
    """
    gsub = font["GSUB"].table
    glyf = font["glyf"]
    hmtx = font["hmtx"].metrics
    gvar = font["gvar"].variations if "gvar" in font else None
    awm = getattr(font["HVAR"].table, "AdvWidthMap", None) if "HVAR" in font else None

    for tag in PROMOTE_FEATURES:
        mapping = _feature_mappings(gsub, tag)
        bidir = {**mapping, **{v: k for k, v in mapping.items()}}

        # Force-decompile gvar deltas BEFORE touching glyf: the lazy store
        # parses them against the glyph's current point count.
        saved_gvar = {}
        if gvar is not None:
            for name in bidir:
                saved_gvar[name] = gvar[name] if name in gvar else []

        for src, dst in mapping.items():
            glyf.glyphs[src], glyf.glyphs[dst] = glyf.glyphs[dst], glyf.glyphs[src]
            hmtx[src], hmtx[dst] = hmtx[dst], hmtx[src]
            if gvar is not None:
                gvar[src], gvar[dst] = saved_gvar[dst], saved_gvar[src]
            if awm and src in awm.mapping and dst in awm.mapping:
                awm.mapping[src], awm.mapping[dst] = (
                    awm.mapping[dst], awm.mapping[src])

        for name in bidir:
            g = glyf[name]
            if g.isComposite():
                for comp in g.components:
                    if comp.glyphName in bidir:
                        comp.glyphName = bidir[comp.glyphName]

    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag in PROMOTE_FEATURES + REMOVE_FEATURES:
            fr.Feature.LookupListIndex = []
            fr.Feature.LookupCount = 0


def condense_w(font, src_path):
    """Condense W/w 20% without losing stroke weight.

    The original diagonal construction is kept, but rebuilt per design
    master: stroke centrelines move together by W_CONDENSE while each
    stroke is re-inflated to match the diagonals of V/v. Crotch vertices
    are recomputed as the intersection of the adjusted edges. Thin at
    maximum optical size needs its own master to keep the joins intact.
    """
    from fontTools.ttLib.tables.TupleVariation import TupleVariation

    glyf = font["glyf"]
    hm = font["hmtx"].metrics
    gvar = font["gvar"].variations
    F = W_CONDENSE
    PAIRS = [(1, 2), (9, 10), (0, 15), (11, 12), (5, 6)]
    # each glyph's strokes are matched to its natural sibling's strokes
    SIBLING = {"W": "V", "w": "v"}

    snaps = {}
    for key, loc in (("base", {"wght": 400, "opsz": 9}),
                     ("wmin", {"wght": 100, "opsz": 9}),
                     ("wmax", {"wght": 1000, "opsz": 9}),
                     ("omax", {"wght": 400, "opsz": 40}),
                     ("thin_display", {"wght": 100, "opsz": 40})):
        snaps[key] = instancer.instantiateVariableFont(TTFont(src_path), loc)

    def intersect(p1, p2, p3, p4):
        (x1, y1), (x2, y2), (x3, y3), (x4, y4) = p1, p2, p3, p4
        d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / d
        py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / d
        return px, py

    def stroke_width(inst, gname):
        """Horizontal width of the glyph's top-left stroke."""
        pts = list(inst["glyf"][gname].coordinates)
        top = max(y for _, y in pts)
        tops = sorted(x for x, y in pts if y >= top - 10)
        return tops[1] - tops[0]

    def transform(inst, gname):
        pts = list(inst["glyf"][gname].coordinates)
        # strokes anchored to the sibling V/v, with a small optical trim:
        # the condensed, steeper diagonals read slightly heavier at equal
        # width, so they sit a touch under the measured value
        boost = 0.93 * stroke_width(inst, SIBLING[gname]) / stroke_width(inst, gname)
        top = max(y for _, y in pts)
        out = [None] * 16
        corr = {}
        for a, b in PAIRS:
            (xa, ya), (xb, yb) = pts[a], pts[b]
            mid = (xa + xb) / 2
            nm = mid * F
            out[a] = (nm + (xa - mid) * boost, ya)
            out[b] = (nm + (xb - mid) * boost, yb)
            corr[a] = out[a][0] - xa * F
            corr[b] = out[b][0] - xb * F
        # Thin display italic W has point 15 one unit below its baseline.
        out[15] = (out[15][0], out[0][1])
        for i in (13, 14):
            x, y = pts[i]
            out[i] = (x * F, y)
        for vpts, (ti, ai) in (((3, 4), (2, 5)), ((7, 8), (9, 6))):
            vx, vy = pts[vpts[0]]
            v = intersect(out[ti], (vx * F + corr[ti], vy),
                          out[ai], (vx * F + corr[ai], vy))
            v = (v[0], min(v[1], 0.72 * top))  # keep the crotch sane
            for i in vpts:
                out[i] = v
        adv = inst["hmtx"][gname][0]
        return out, adv * F

    changed = {}
    original_widths = {}
    for gname in ("W", "w"):
        results = {k: transform(s, gname) for k, s in snaps.items()}
        base_pts, base_adv = results["base"]
        # Keep the default clearance between repeated letters. Center the
        # two tips like V/v, including the offset of the italic, so the
        # clearance is shared between incoming and outgoing pairs.
        gap = round(base_adv) - TIGHTEN - (round(base_pts[10][0]) - round(base_pts[1][0]))
        for key, (points, _) in results.items():
            sibling = SIBLING[gname]
            ref = snaps[key]
            xs = [x for x, _ in ref["glyf"][sibling].coordinates]
            lean = (min(xs) + max(xs) - ref["hmtx"][sibling][0]) / 2
            shift = round(lean + (gap + TIGHTEN) / 2) - round(points[1][0])
            points[:] = [(x + shift, y) for x, y in points]

        old = glyf[gname]
        original_widths[gname] = {
            frozenset(v.axes.items()): (v.coordinates[-3] or (0, 0))[0]
            for v in gvar[gname]
        }
        old_xs = [x for x, _ in old.coordinates]
        old_center = (min(old_xs) + max(old_xs)) / 2
        old_adv = hm[gname][0]

        new = copy.deepcopy(old)
        for i, (x, y) in enumerate(base_pts):
            new.coordinates[i] = (round(x), round(y))
        new.program = ttProgram.Program()
        new.program.fromBytecode(b"")
        glyf.glyphs[gname] = new
        hm[gname] = (round(base_adv), round(min(x for x, _ in base_pts)))

        tuples = {}
        for key, axes in (("wmin", {"wght": (-1.0, -1.0, 0.0)}),
                          ("wmax", {"wght": (0.0, 1.0, 1.0)}),
                          ("omax", {"opsz": (0.0, 1.0, 1.0)})):
            pts_k, _ = results[key]
            deltas = [(round(px - bx), round(py - by))
                      for (px, py), (bx, by) in zip(pts_k, base_pts)]
            deltas += [(0, 0)] * 4
            tuples[key] = TupleVariation(axes, deltas)

        # The Regular optical adjustment alone flattens Thin's feet and
        # pushes the italic joins below the baseline. Add only the difference
        # from the two already rounded deltas.
        thin, optical = tuples["wmin"], tuples["omax"]
        display_pts, _ = results["thin_display"]
        correction = [
            (round(x) - bx - wx - ox, round(y) - by - wy - oy)
            for (x, y), (bx, by), (wx, wy), (ox, oy) in zip(
                display_pts, new.coordinates, thin.coordinates, optical.coordinates)
        ]
        correction += [(0, 0)] * 4  # phantom points
        tuples["thin_display"] = TupleVariation({**thin.axes, **optical.axes}, correction)
        # Points 1 and 10 are the two outer tips. Preserve the default
        # clearance between consecutive letters as the tips move. Using
        # the source font's advances here lets the right tip run into h.
        for variation in tuples.values():
            deltas = variation.coordinates
            deltas[-3] = (deltas[10][0] - deltas[1][0], 0)
        gvar[gname] = list(tuples.values())

        new_xs = [x for x, _ in base_pts]
        changed[gname] = (old_adv, round(base_adv),
                          (min(new_xs) + max(new_xs)) / 2 - old_center)

    # Browsers can take advance widths from HVAR instead of the gvar
    # phantom points. Both need the same deltas for our rebuilt outlines.
    from fontTools.varLib.builder import buildVarData, buildVarRegion

    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList
    tags = [axis.axisTag for axis in font["fvar"].axes]
    indices = []
    for variation in gvar["W"]:
        region = buildVarRegion(variation.axes, tags)
        if region not in regions.Region:
            regions.Region.append(region)
        indices.append(regions.Region.index(region))
    regions.RegionCount = len(regions.Region)
    rows = []
    for base in changed:
        hvar.AdvWidthMap.mapping[base] = (len(store.VarData) << 16) | len(rows)
        rows.append([v.coordinates[-3][0] for v in gvar[base]])
    store.VarData.append(buildVarData(indices, rows))
    store.VarDataCount = len(store.VarData)

    families = {n: n for n in changed}
    for gname in font.getGlyphOrder():
        g = glyf[gname]
        if g.isComposite():
            base = next((c.glyphName for c in g.components
                         if c.glyphName in changed), None)
            if base:
                old_adv, new_adv, center_shift = changed[base]
                a, _ = hm[gname]
                if a == old_adv:
                    families[gname] = base
                    hm[gname] = (new_adv, hm[base][1])
                    hvar.AdvWidthMap.mapping[gname] = hvar.AdvWidthMap.mapping[base]
                    # Preserve each accent's own optical adjustments while
                    # replacing the part that followed the old width.
                    marks = [i for i, c in enumerate(g.components) if c.glyphName != base]
                    for v in gvar[gname]:
                        dx = (v.coordinates[-3] or (0, 0))[0]
                        for i in marks:
                            x, y = v.coordinates[i] or (0, 0)
                            v.coordinates[i] = (x - round(dx / 2), y)
                        v.coordinates[-3] = (0, 0)
                    for v in gvar[base]:
                        coords = [(0, 0)] * (len(g.components) + 4)
                        coords[-3] = v.coordinates[-3]
                        for i in marks:
                            coords[i] = (round(coords[-3][0] / 2), 0)
                        gvar[gname].append(TupleVariation(v.axes, coords))
                for comp in g.components:
                    if comp.glyphName != base:
                        comp.x = round(comp.x + center_shift)

    # Combining marks use GPOS instead of the precomposed glyphs above.
    # Keep the original variable anchor offsets, adding half the change
    # in advance. Use new rows so other letters keep their own anchors.
    from fontTools.varLib.builder import buildVarDevTable

    mark_store = font["GDEF"].table.VarStore
    mark_regions = mark_store.VarRegionList
    for idx in indices:
        region = regions.Region[idx]
        if region not in mark_regions.Region:
            mark_regions.Region.append(copy.deepcopy(region))
    mark_regions.RegionCount = len(mark_regions.Region)
    mark_rows = []
    for lookup in font["GPOS"].table.LookupList.Lookup:
        if lookup.LookupType != 4:
            continue
        for sub in lookup.SubTable:
            for name, record in zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord):
                if name not in families:
                    continue
                base = families[name]
                for i, anchor in enumerate(record.BaseAnchor):
                    if anchor is None:
                        continue
                    anchor = record.BaseAnchor[i] = copy.deepcopy(anchor)
                    anchor.XCoordinate += round(changed[base][2])
                    device = getattr(anchor, "XDeviceTable", None)
                    if not device or device.DeltaFormat != 0x8000:
                        continue
                    source = mark_store.VarData[device.StartSize]
                    row = [0] * mark_regions.RegionCount
                    for j, dx in zip(source.VarRegionIndex, source.Item[device.EndSize]):
                        row[j] = dx
                    for j, region in enumerate(mark_regions.Region):
                        support = region.get_support(font["fvar"].axes)
                        row[j] -= round(original_widths[base].get(frozenset(support.items()), 0) / 2)
                    for j, v in zip(indices, gvar[base]):
                        row[mark_regions.Region.index(regions.Region[j])] += round(v.coordinates[-3][0] / 2)
                    anchor.XDeviceTable = buildVarDevTable((len(mark_store.VarData) << 16) | len(mark_rows))
                    mark_rows.append(row)
    if mark_rows:
        mark_store.VarData.append(buildVarData(range(mark_regions.RegionCount), mark_rows))
        mark_store.VarDataCount = len(mark_store.VarData)


def add_tabular_figures(font):
    """Author a real `tnum` feature.

    Each default figure gets a composite twin centred inside a common
    advance (the widest digit's), so columns of numbers align. The twins
    borrow the widest digit's HVAR entry, so the tabular width tracks the
    weight axis like every other advance. A single-substitution lookup is
    appended and a `tnum` FeatureRecord inserted tag-sorted, with every
    LangSys/FeatureVariations index remapped.
    """
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
    from fontTools.ttLib.tables import otTables as ot

    glyf = font["glyf"]
    hmtx = font["hmtx"]
    cmap = font.getBestCmap()
    digits = [cmap[ord(c)] for c in "0123456789"]
    tw = max(hmtx[g][0] for g in digits)
    anchor = max(digits, key=lambda g: hmtx[g][0])
    awm = None
    if "HVAR" in font and getattr(font["HVAR"].table, "AdvWidthMap", None):
        awm = font["HVAR"].table.AdvWidthMap.mapping

    order = list(font.getGlyphOrder())
    mapping = {}
    for g in digits:
        new_name = g + ".tnum"
        src_glyph = glyf[g]
        src_glyph.recalcBounds(glyf)
        comp = GlyphComponent()
        comp.glyphName = g
        # centre by ink bounds, not advance — side bearings are asymmetric
        comp.x = round(tw / 2 - (src_glyph.xMin + src_glyph.xMax) / 2)
        comp.y = 0
        comp.flags = 0x0004 | 0x0002  # round to grid, args are xy
        twin = Glyph()
        twin.numberOfContours = -1
        twin.components = [comp]
        glyf.glyphs[new_name] = twin
        order.append(new_name)
        hmtx.metrics[new_name] = (tw, hmtx[g][1] + comp.x)
        if awm is not None and anchor in awm:
            awm[new_name] = awm[anchor]
        mapping[g] = new_name
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    tabular_deltas(font, mapping, anchor)

    gsub = font["GSUB"].table
    st = ot.SingleSubst()
    st.mapping = mapping
    lookup = ot.Lookup()
    lookup.LookupType = 1
    lookup.LookupFlag = 0
    lookup.SubTable = [st]
    lookup.SubTableCount = 1
    gsub.LookupList.Lookup.append(lookup)
    gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)

    feat = ot.Feature()
    feat.FeatureParams = None
    feat.LookupListIndex = [gsub.LookupList.LookupCount - 1]
    feat.LookupCount = 1
    fr = ot.FeatureRecord()
    fr.FeatureTag = "tnum"
    fr.Feature = feat

    recs = gsub.FeatureList.FeatureRecord
    idx = next((i for i, r in enumerate(recs) if r.FeatureTag > "tnum"), len(recs))
    recs.insert(idx, fr)
    gsub.FeatureList.FeatureCount = len(recs)

    def bump(indices):
        return [i + 1 if i >= idx else i for i in indices]

    for sr in gsub.ScriptList.ScriptRecord:
        langsys = [lsr.LangSys for lsr in sr.Script.LangSysRecord]
        if sr.Script.DefaultLangSys:
            langsys.append(sr.Script.DefaultLangSys)
        for ls in langsys:
            ls.FeatureIndex = bump(ls.FeatureIndex)
            ls.FeatureIndex.append(idx)
            ls.FeatureCount = len(ls.FeatureIndex)
            if ls.ReqFeatureIndex != 0xFFFF and ls.ReqFeatureIndex >= idx:
                ls.ReqFeatureIndex += 1
    if getattr(gsub, "FeatureVariations", None):
        for fvr in gsub.FeatureVariations.FeatureVariationRecord:
            for sub in fvr.FeatureTableSubstitution.SubstitutionRecord:
                if sub.FeatureIndex >= idx:
                    sub.FeatureIndex += 1


def strip_kerning(font, targets):
    """Remove every GPOS pair-positioning rule that involves `targets`.

    Their kerning was drawn for the original splayed W/w; with the rebuilt
    letterforms those negative kerns cause collisions.
    """
    if "GPOS" not in font:
        return
    for lu in font["GPOS"].table.LookupList.Lookup:
        for st in lu.SubTable:
            if hasattr(st, "ExtSubTable"):
                st = st.ExtSubTable
            if getattr(st, "Format", 0) == 1 and hasattr(st, "PairSet"):
                glyphs = st.Coverage.glyphs
                keep = [i for i, gl in enumerate(glyphs) if gl not in targets]
                st.PairSet = [st.PairSet[i] for i in keep]
                st.PairSetCount = len(st.PairSet)
                st.Coverage.glyphs = [glyphs[i] for i in keep]
                for ps in st.PairSet:
                    ps.PairValueRecord = [
                        r for r in ps.PairValueRecord
                        if r.SecondGlyph not in targets
                    ]
                    ps.PairValueCount = len(ps.PairValueRecord)
            elif hasattr(st, "ClassDef1"):
                for cd in (st.ClassDef1, st.ClassDef2):
                    for gl in list(cd.classDefs):
                        if gl in targets:
                            del cd.classDefs[gl]
                if hasattr(st, "Coverage") and st.Coverage is not None:
                    st.Coverage.glyphs = [
                        gl for gl in st.Coverage.glyphs if gl not in targets
                    ]


def space_w_overhangs(font):
    """Keep tall accents clear of W without loosening ordinary pairs."""
    from fontTools.otlLib.builder import buildPairPosGlyphsSubtable, buildValue

    # Measured maximum overhang across both styles and axes, rounded up
    # with a small gap. The sides of the acute and grave differ.
    padding = {
        "Wí": 18, "íW": 46, "Wì": 46, "ìW": 18,
        "Wï": 48, "ïW": 44, "Wî": 54, "îW": 48,
        "Wĩ": 60, "ĩW": 80, "Wī": 92, "īW": 88,
        "Wĭ": 66, "ĭW": 66, "ťW": 70, "ďW": 38,
        "ƒW": 12, "ŀw": 16,
    }
    cmap = font.getBestCmap()
    pairs = {}
    for pair, amount in padding.items():
        for accent in ("", "grave", "acute", "dieresis", "circumflex"):
            names = tuple(cmap[ord(c)] + (accent if c in "Ww" else "") for c in pair)
            pairs[names] = (buildValue({"XAdvance": amount}), None)
    gpos = font["GPOS"].table
    kern = next(f.Feature for f in gpos.FeatureList.FeatureRecord if f.FeatureTag == "kern")
    lookup = gpos.LookupList.Lookup[kern.LookupListIndex[0]]
    if lookup.LookupType != 2:
        raise ValueError("Expected a pair positioning lookup for kern")
    lookup.SubTable.insert(0, buildPairPosGlyphsSubtable(pairs, font.getReverseGlyphMap()))
    lookup.SubTableCount = len(lookup.SubTable)


def narrow_glyphs(font, factors=None):
    """Scale glyphs horizontally by the factors in NARROW.

    Simple glyphs get their outline x-coordinates scaled; composites that
    reference a narrowed glyph get their component x-offsets scaled instead,
    so accents follow the narrowed base without being distorted themselves.
    Advance/lsb and every gvar delta (including phantom points) scale along.
    Glyph-level TT instructions are dropped for touched glyphs — hints tuned
    to the original outline would fight the new coordinates.
    """
    factors = NARROW if factors is None else factors
    if not factors:
        return
    glyf = font["glyf"]
    hmtx = font["hmtx"]
    gvar = font["gvar"].variations if "gvar" in font else {}

    # composites inherit the factor of the narrowed glyph they reference
    targets = dict(factors)
    for gname in font.getGlyphOrder():
        g = glyf[gname]
        if g.isComposite() and gname not in targets:
            for comp in g.components:
                if comp.glyphName in factors:
                    targets[gname] = factors[comp.glyphName]
                    break

    for gname, f in targets.items():
        g = glyf[gname]
        if g.isComposite():
            for comp in g.components:
                comp.x = round(comp.x * f)
        elif g.numberOfContours > 0:
            coords = g.coordinates
            for i, (x, y) in enumerate(coords):
                coords[i] = (round(x * f), y)
            g.program = ttProgram.Program()  # drop outline-specific hints
            g.program.fromBytecode(b"")
        adv, lsb = hmtx[gname]
        hmtx[gname] = (round(adv * f), round(lsb * f))
        for tv in gvar.get(gname, []):
            tv.coordinates = [
                None if c is None else (round(c[0] * f), c[1])
                for c in tv.coordinates
            ]


def name_static(font, weight, style_name, italic):
    """Apply RIBBI-aware naming and style bits to an instanced static."""
    name = font["name"]
    is_ribbi = style_name in ("Regular", "Bold")

    if italic:
        subfamily17 = "Italic" if style_name == "Regular" else f"{style_name} Italic"
    else:
        subfamily17 = style_name

    if is_ribbi:
        family1 = FAMILY
        subfamily2 = f"{style_name} Italic".replace("Regular Italic", "Italic") if italic else style_name
    else:
        family1 = f"{FAMILY} {style_name}"
        subfamily2 = "Italic" if italic else "Regular"

    full = f"{FAMILY} {subfamily17}".replace(" Regular", "") or FAMILY
    if full == FAMILY:
        full = f"{FAMILY} Regular"
    ps = f"{PS_PREFIX}-{subfamily17.replace(' ', '')}"

    set_name(name, COPYRIGHT, 0)
    set_name(name, family1, 1)
    set_name(name, subfamily2, 2)
    set_name(name, f"{VERSION};WAKASANS;{ps}", 3)
    set_name(name, full, 4)
    set_name(name, f"Version {VERSION}", 5)
    set_name(name, ps, 6)
    set_name(name, DESCRIPTION, 10)
    set_name(name, FAMILY, 16)
    set_name(name, subfamily17, 17)
    name.removeNames(nameID=25)

    os2 = font["OS/2"]
    os2.usWeightClass = weight
    bold = style_name == "Bold"
    fs = os2.fsSelection & ~0b1100001  # clear ITALIC(0), BOLD(5), REGULAR(6)
    if italic:
        fs |= 0b0000001
    if bold:
        fs |= 0b0100000
    if not italic and not bold:
        fs |= 0b1000000
    os2.fsSelection = fs
    font["head"].macStyle = (0b01 if bold else 0) | (0b10 if italic else 0)
    font["head"].fontRevision = float(VERSION)


def ttf_to_otf(ttf, max_err=1.0):
    """Convert a static TTF to CFF-flavoured OTF (components flattened)."""
    glyph_order = ttf.getGlyphOrder()
    glyph_set = ttf.getGlyphSet()
    hmtx = ttf["hmtx"]

    charstrings = {}
    for gname in glyph_order:
        width = hmtx[gname][0]
        t2pen = T2CharStringPen(width, glyph_set)
        pen = Qu2CuPen(t2pen, max_err=max_err, all_cubic=True, reverse_direction=True)
        glyph_set[gname].draw(pen)
        charstrings[gname] = t2pen.getCharString()

    name = ttf["name"]
    ps_name = name.getDebugName(6)
    fb = FontBuilder(ttf["head"].unitsPerEm, isTTF=False)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(ttf.getBestCmap())
    fb.setupCFF(
        ps_name,
        {
            "FullName": name.getDebugName(4),
            "FamilyName": name.getDebugName(16) or name.getDebugName(1),
            "Weight": name.getDebugName(17) or name.getDebugName(2),
            "version": VERSION,
            "Notice": name.getDebugName(0) or "",
        },
        charstrings,
        {},
    )
    fb.setupHorizontalMetrics({g: hmtx[g] for g in glyph_order})

    src_hhea = ttf["hhea"]
    fb.setupHorizontalHeader(
        ascent=src_hhea.ascent, descent=src_hhea.descent, lineGap=src_hhea.lineGap
    )
    src_post = ttf["post"]
    fb.setupPost(
        formatType=3.0,
        italicAngle=src_post.italicAngle,
        underlinePosition=src_post.underlinePosition,
        underlineThickness=src_post.underlineThickness,
        isFixedPitch=src_post.isFixedPitch,
    )
    fb.setupHead(
        fontRevision=ttf["head"].fontRevision,
        created=ttf["head"].created,
        modified=ttf["head"].modified,
        macStyle=ttf["head"].macStyle,
        lowestRecPPEM=ttf["head"].lowestRecPPEM,
    )
    fb.font["name"] = copy.deepcopy(ttf["name"])
    fb.font["OS/2"] = copy.deepcopy(ttf["OS/2"])
    for tag in ("GSUB", "GPOS", "GDEF"):
        if tag in ttf:
            fb.font[tag] = copy.deepcopy(ttf[tag])
    return fb.font


def build():
    clean_outputs()

    for italic in (False, True):
        suffix = "-Italic" if italic else ""
        src = os.path.join(SRC, f"DMSans{suffix}[opsz,wght].ttf")
        if not os.path.exists(src):
            sys.exit(f"missing source font: {src}")

        # 1. Variable fonts -------------------------------------------------
        vf = rename_variable(TTFont(src), italic)
        promote_and_strip_features(vf)
        add_tabular_figures(vf)
        condense_w(vf, src)
        narrow_glyphs(vf)
        kern_targets = {"W", "w"}
        for gname in vf.getGlyphOrder():
            g = vf["glyf"][gname]
            if g.isComposite() and any(c.glyphName in ("W", "w")
                                       for c in g.components):
                kern_targets.add(gname)
        strip_kerning(vf, kern_targets)
        space_w_overhangs(vf)
        tighten_spacing(vf)
        finish_positioning(vf)
        vf_path = os.path.join(VAR_DIR, f"{FILE_PREFIX}{suffix}[opsz,wght].ttf")
        vf.save(vf_path)
        print("VF  ", os.path.relpath(vf_path, ROOT))

        # 2. Variable webfonts ----------------------------------------------
        wf = TTFont(vf_path)
        wf.flavor = "woff2"
        woff2_path = os.path.join(WEB_DIR, f"{FILE_PREFIX}{suffix}[opsz,wght].woff2")
        wf.save(woff2_path)
        print("WEB ", os.path.relpath(woff2_path, ROOT))

        # 3. Static instances: TTF then OTF ---------------------------------
        for weight, style in WEIGHTS.items():
            static = instancer.instantiateVariableFont(
                TTFont(vf_path),
                {"wght": weight, "opsz": STATIC_OPSZ},
                updateFontNames=False,
            )
            name_static(static, weight, style, italic)

            style_file = f"{style}Italic".replace("RegularItalic", "Italic") if italic else style
            ttf_path = os.path.join(TTF_DIR, f"{FILE_PREFIX}-{style_file}.ttf")
            static.save(ttf_path)

            otf = ttf_to_otf(static)
            otf_path = os.path.join(OTF_DIR, f"{FILE_PREFIX}-{style_file}.otf")
            otf.save(otf_path)
            print(f"STAT {os.path.relpath(ttf_path, ROOT)}  +  .otf")

    create_release_archive()
    print("\nDone.")


if __name__ == "__main__":
    build()
