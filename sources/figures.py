"""Opt-in stable advances and a slashed zero for all three figure styles."""

from copy import copy, deepcopy
from itertools import product

from fontTools.misc.bezierTools import splitQuadraticAtT
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildPairPosGlyphsSubtable
from fontTools.pens.basePen import decomposeQuadraticSegment
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData
from fontTools.varLib.models import VariationModel

if __package__:
    from .characters import add_feature
    from .spacing import bounds, position_subtables
else:
    from characters import add_feature
    from spacing import bounds, position_subtables


# Shared cells in a 1000-unit em, sized against both Ultra cuts. Keep the
# separators compact. The two-letter rupee sign needs a wider cell.
CELLS = (
    ("0123456789\u2007", 700), (".,:\u2008", 270), (" \u00A0", 250),
    ("€$£¥¢¤₹₺₽", 820), ("₨", 1160),
    ("+-−=×÷±<>≠≤≥≈", 600), ("/", 464), ("()", 480),
    ("%", 1000), ("‰", 1400), ("°", 360), ("–", 660), ("—", 900),
    ("′", 300), ("″", 520),
)


def _grid(font):
    # Rebasing opsz leaves an intermediate region boundary between the two
    # display peaks. Sample that boundary and the italic 1/7 extrema too.
    knots = {"opsz": {0}, "wght": {0, font.normalizeLocation({"wght": 600})["wght"]}}
    for region in font["HVAR"].table.VarStore.VarRegionList.Region:
        for axis, support in region.get_support(font["fvar"].axes).items():
            knots[axis].update(support)
    locations = [{}] + [dict(opsz=o, wght=w) for o, w in product(
        sorted(knots["opsz"]), sorted(knots["wght"])) if o or w]
    model = VariationModel(locations)
    return model, [font.getGlyphSet(location=loc, normalized=True) for loc in locations]


def _number_spaces(font, fixed):
    """Track tabular figures and full stops even without a feature enabled."""
    hvar = font["HVAR"].table.AdvWidthMap.mapping
    gvar = font["gvar"].variations
    glyf = font["glyf"]
    names = {}
    for cp, ref in ((0x2007, "zero.tnum"), (0x2008, "period"),
                    (0x2009, None), (0x202F, None)):
        name = names[cp] = f"uni{cp:04X}"
        glyf.glyphs[name] = TTGlyphPen(glyf).glyph()
        # Thin space and narrow no-break space share a fixed sixth of an em.
        width = font["hmtx"][ref][0] if ref else otRound(font["head"].unitsPerEm / 6)
        font["hmtx"][name] = (width, 0)
        hvar[name] = hvar[ref] if ref else fixed
        # Empty glyphs have just the four phantom points. Static instancing
        # reads their advances from gvar instead of HVAR.
        gvar[name] = [
            TupleVariation(tv.axes, [d or (0, 0) for d in tv.coordinates[-4:]])
            for tv in gvar.get(ref, ()) if any(d and d != (0, 0) for d in tv.coordinates[-4:])
        ]
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(names)
    return list(names.values())


def _stable_cells(font, model, grid, fixed):
    glyf = font["glyf"]
    hvar = font["HVAR"].table
    mapping = {}
    cmap = font.getBestCmap()
    for chars, width in CELLS:
        for c in chars:
            base = cmap[ord(c)]
            twin = mapping[base] = base + ".ss02"
            if c.isdigit():
                mapping[base + ".tnum"] = twin
            pen = TTGlyphPen(glyf)
            variations = []
            if not c.isspace():
                offsets = []
                for gs in grid:
                    left, _, right, _ = bounds(gs, base)
                    offsets.append(otRound((width - left - right) / 2))
                initial, *deltas = model.getDeltas(offsets, round=otRound)
                pen.addComponent(base, (1, 0, 0, 1, initial, 0))
                variations = [
                    TupleVariation(axes, [(dx, 0)] + [(0, 0)] * 4)
                    for axes, dx in zip(model.supports[1:], deltas) if dx
                ]
            glyph = glyf.glyphs[twin] = pen.glyph()
            glyph.recalcBounds(glyf)
            font["hmtx"][twin] = (width, glyph.xMin)
            hvar.AdvWidthMap.mapping[twin] = fixed
            font["gvar"].variations[twin] = variations
    return mapping


def _slashed(gs):
    """Split the two opposite corner curves of zero's counter.

    The straight closing edges make the slash. Following each master's
    existing curves keeps the italic angle and avoids overlapping contours.
    """
    rec = RecordingPen()
    gs["zero"].draw(rec)
    pen = TTGlyphPen(gs)
    for op, args in rec.value[:6]:
        getattr(pen, op)(*args)
    # Measure the bottom stroke and reserve a larger fraction of the
    # corner for the diagonal as the stroke grows and the counter shrinks.
    stroke = rec.value[6][1][0][1] - rec.value[0][1][0][1]
    trim = max(.045, .49 - .0032 * stroke)
    lower, upper_right, upper, lower_left = [pts for _, pts in rec.value[7:11]]

    def cut(quarter):
        first, middle, last = decomposeQuadraticSegment(quarter)
        head, _, tail = splitQuadraticAtT(first[1], *middle, trim, 1 - trim)
        return (first, head[1:]), (tail, last)

    right, top = cut(upper_right)
    left, bottom = cut(lower_left)
    for (tail, last), arc, (first, head) in ((top, upper, left), (bottom, lower, right)):
        pen.moveTo(tail[0])
        for points in (tail[1:], last, arc, first, head):
            pen.qCurveTo(*points)
        pen.closePath()
    return pen.glyph()


def _slashed_zeros(font, model, grid):
    glyf = font["glyf"]
    gvar = font["gvar"].variations
    hvar = font["HVAR"].table.AdvWidthMap.mapping
    drawings = [_slashed(gs) for gs in grid]
    glyph = glyf.glyphs["zero.zero"] = drawings[0]
    glyph.recalcBounds(glyf)
    # Reuse the exact outer contour and phantom-point variation. Only the
    # two new counters need their own interpolation.
    start = glyph.endPtsOfContours[0] + 1
    counters = [GlyphCoordinates(g.coordinates[start:]) for g in drawings]
    variations = gvar["zero.zero"] = [
        TupleVariation(tv.axes, tv.coordinates[:start] + [None] * len(counters[0])
                       + tv.coordinates[-4:])
        for tv in gvar["zero"]
    ]
    for support, delta in zip(model.supports[1:], model.getDeltas(counters, round=round)[1:]):
        if any(x or y for x, y in delta):
            variations.append(TupleVariation(support, [None] * start + list(delta) + [None] * 4))

    mapping = {g: g + ".zero" for g in ("zero", "zero.tnum", "zero.ss02")}
    for source, target in mapping.items():
        if source != "zero":
            twin = glyf.glyphs[target] = deepcopy(glyf[source])
            twin.components[0].glyphName = "zero.zero"
            gvar[target] = deepcopy(gvar[source])
        font["hmtx"][target] = font["hmtx"][source]
        hvar[target] = hvar[source]
    return mapping


def _zero_kerning(font):
    # Match the proportional zero's explicit pairs, including the second
    # pass for tight accents. Tabular and stable figures stay unkerned.
    gpos = font["GPOS"].table
    kern = next(f.Feature for f in gpos.FeatureList.FeatureRecord if f.FeatureTag == "kern")
    for index in kern.LookupListIndex:
        lookup = gpos.LookupList.Lookup[index]
        copies = {}
        for sub in position_subtables(lookup):
            if sub.Format != 1:
                continue
            for left, group in zip(sub.Coverage.glyphs, sub.PairSet):
                for pair in group.PairValueRecord:
                    keys = (left, pair.SecondGlyph)
                    if "zero" in keys:
                        names = tuple("zero.zero" if g == "zero" else g for g in keys)
                        copies[names] = (pair.Value1, pair.Value2)
        if copies:
            table = buildPairPosGlyphsSubtable(copies, font.getReverseGlyphMap())
            if lookup.LookupType == 9:
                wrapped = copy(lookup.SubTable[0])
                wrapped.ExtSubTable = table
                table = wrapped
            lookup.SubTable.insert(0, table)
            lookup.SubTableCount = len(lookup.SubTable)


def prepare_figures(font):
    """Install after tnum so ss02 can take precedence and zero can style either."""
    model, grid = _grid(font)
    # One zero HVAR delta serves all constant advances, including thin spaces.
    store = font["HVAR"].table.VarStore
    fixed = len(store.VarData) << 16
    store.VarData.append(buildVarData([0], [[0]]))
    store.VarDataCount = len(store.VarData)
    spaces = _number_spaces(font, fixed)
    stable = _stable_cells(font, model, grid, fixed)
    slashed = _slashed_zeros(font, model, grid)
    new = list(dict.fromkeys([*spaces, *stable.values(), *slashed.values()]))
    order = font.getGlyphOrder() + new
    font.setGlyphOrder(order)
    font["glyf"].glyphOrder = order
    font["GDEF"].table.GlyphClassDef.classDefs.update(dict.fromkeys(new, 1))
    add_feature(font, "ss02", stable, "Stable numbers")
    add_feature(font, "zero", slashed)
    _zero_kerning(font)
