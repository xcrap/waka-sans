"""Default a, k, t, y and R in the finished Waka Sans design space."""

from array import array
from copy import copy
from itertools import pairwise, product
from math import hypot, radians, tan

from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphsSubtable, buildValue
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates, flagOverlapSimple
from fontTools.ttLib.tables.ttProgram import Program
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegion
from fontTools.varLib.models import VariationModel

if __package__:
    from .characters import _points
    from .spacing import Adjustments, position_subtables, variable_anchor
else:
    from characters import _points
    from spacing import Adjustments, position_subtables, variable_anchor

# Include the two intermediate drawing weights as well as all named instances.
WEIGHTS = (100, 200, 300, 400, 500, 560, 600, 700, 780, 800, 900, 1000)
DRAWINGS = (100, 400, 560, 780, 1000)
# Normalized optical knots after rebasing opsz to 14. Include the end of
# the intermediate support as well as its peak so interpolation stays local.
OPTICAL = (-1, 0, 3278 / 16384, 6556 / 16384, 1)


def _blend(weight, values):
    for i, (start, end) in enumerate(pairwise(DRAWINGS)):
        if weight <= end:
            t = (weight - start) / (end - start)
            return values[i] * (1 - t) + values[i + 1] * t
    return values[-1]


def _advance(name, weight):
    # Independent of grade so text layout stays fixed when changing GRAD.
    values = {"y": (-36, -35, -33, -29, -24), "R": (7, 4, 3, 2, 1)}
    return round(_blend(weight, values[name]))


def _rising_bowl(points, blend):
    # Raise both sides of the lower bowl together. Retain the upper terminal
    # and end the stem vertically instead of flaring at the baseline.
    c = list(points)
    rise = blend(41, 49, 44, 37, 29)
    portions = {
        5: -.08, 6: -.05, 7: -.035, 8: .26, 9: 1, 10: .52, 11: .17,
        37: .2, 38: .6, 39: 1, 40: 1, 41: .28, 42: .07, 43: -.02,
    }
    for i, amount in portions.items():
        x, y = points[i]
        c[i] = x, y + amount * rise
    stem = c[9][0]
    c[27] = stem, 0
    c[28] = stem, c[28][1]
    c[29] = stem - 2, c[29][1]
    c[30] = c[30][0] - blend(1, 6, 6, 6, 6), c[30][1] - 1
    return c


def _low_join(c, blend):
    # Continue the rising arm down to the stem. Intersect the two diagonals
    # using widths normal to the strokes, rather than horizontal distances.
    stem = c[10][0]
    stroke = stem - c[7][0]
    height = c[2][1]
    low = blend(116, 96, 82, 69, 60)
    slope = (c[3][0] - stem) / (height - low)
    thickness = blend(.96, .946, .926, .91, .9) * stroke * hypot(1, slope)
    start = low + thickness / slope
    knee_y = height * .595
    knee_x = stem + slope * (knee_y - low)
    leg_slope = (c[6][0] - knee_x) / knee_y
    foot = c[6][0] - stroke * .987 * hypot(1, leg_slope)
    join = (foot - stem + slope * low) / (slope + leg_slope)
    if not (low < join < knee_y < height and start < height):
        raise ValueError("Invalid diagonal intersection in k")
    return [
        c[7], c[8], c[9], (stem, start), (c[3][0] - thickness, height), c[3],
        (knee_x, knee_y), c[6], (foot, 0), (foot - leg_slope * join, join),
        (stem, low), c[10],
    ]


def _straight_stem(points, blend):
    c = list(points)
    extra = blend(40, 46, 45, 43, 35)
    c[9] = c[8][0], c[9][1] + extra
    c[10] = c[11][0], c[10][1] + extra
    for i in (6, 7):
        c[i] = c[i][0] + blend(29, 30, 33, 31, 26), c[i][1]
    for i in (19, 20):
        c[i] = c[i][0] + blend(-16, -16, -17, -14, -13), c[i][1]
    return c


def _short_hook(c, j, blend, shift):
    # Turn the right diagonal onto the horizontal terminal of j. Keep both
    # curves tangent to the diagonal and use the original descender depth.
    top, bottom = c[3][1], c[0][1]
    flat = j[1][1]
    tip = c[3][0] + blend(55, 42, 45, 46, 55)
    anchor = tip + blend(75, 70, 80, 74, 68)
    right = (c[7][0] + shift - anchor) / (top - flat)
    left = (c[2][0] - c[3][0]) / (top - c[2][1])
    join = (c[3][0] + left * top - anchor + right * flat) / (right + left)
    inner = c[5][1] + blend(0, 14, 14, 10, 7)
    centre = anchor + right * (inner - flat)
    start = tip + blend(40, 32, 34, 32, 29)
    bend = flat + blend(88, 65, 61, 55, 42)
    outer = right * blend(1, .979, .979, .979, .985)
    end_y = bottom + blend(117, 140, 162, 183, 196)
    end_x = c[8][0] + shift - outer * (top - end_y)
    control = end_x - outer * (end_y - bottom)
    return [
        (tip, bottom), (tip, flat), (start, flat), (anchor, flat),
        (anchor + right * (bend - flat), bend), (anchor + right * (join - flat), join),
        c[3], c[4], (centre - 2, inner), (centre, inner),
        (c[7][0] + shift, top), (c[8][0] + shift, top),
        (end_x, end_y), (control, bottom), (tip + blend(45, 48, 53, 54, 58), bottom),
    ]


def _p_bowl(p, r, blend):
    # Keep both contours of P. Taper the top of the leg inside the bowl
    # without crossing into its counter, including at the thinnest weights.
    join = p[10][1] + min((p[13][1] - p[10][1]) * .81, blend(13, 43, 58, 68, 85))
    end = p[6][0] + blend(3, 4, 5, 6, 7)
    leg = r[16][0] - r[13][0]
    centre = p[11][0] + blend(.506, .565, .565, .565, .56) * (p[6][0] - p[11][0])
    half = .87 * leg * .5
    return [*p, (end - leg, 0), (centre - half, join), (centre + half, join), (end, 0)]


def _master(gs, weight, slant):
    # Preserve the italic's own outlines. Remove only the slope while
    # calculating joins and restore it at each point's new height.
    def blend(*values):
        return _blend(weight, values)

    c = {name: [(x - y * slant, y) for x, y in _points(gs, name)] for name in "aktyRPj"}
    shapes = {
        "a": _rising_bowl(c["a"], blend),
        "k": _low_join(c["k"], blend),
        "t": _straight_stem(c["t"], blend),
        "y": _short_hook(c["y"], c["j"], blend, _advance("y", weight)),
        "R": _p_bowl(c["P"], c["R"], blend),
    }
    result = {
        name: GlyphCoordinates([(round(x + y * slant), round(y)) for x, y in points])
        for name, points in shapes.items()
    }
    if slant:
        # Italic Ř has a standalone outline with a six-point caron.
        result["Rcaron"] = GlyphCoordinates([*result["R"], *_points(gs, "Rcaron")[-6:]])
    return result


def _contours(name, glyf):
    if name == "k":
        return [11], [1] * 12
    if name == "y":
        return [14], [int(i not in (3, 13)) for i in range(15)]
    if name in ("R", "Rcaron"):
        flags = list(glyf["P"].flags) + [1] * 4
        # The leg overlaps the bowl. Signal this to TrueType rasterizers.
        flags[0] |= flagOverlapSimple
        if name == "Rcaron":
            return [12, 21, 25, 31], flags + list(glyf[name].flags[-6:])
        return [12, 21, 25], flags
    return glyf[name].endPtsOfContours, glyf[name].flags


def _install(font, name, model, masters):
    glyf = font["glyf"]
    gvar = font["gvar"].variations
    ends, flags = _contours(name, glyf)
    default, *deltas = model.getDeltas([s[name] for s in masters])
    glyph = Glyph()
    glyph.numberOfContours = len(ends)
    glyph.endPtsOfContours = ends
    glyph.flags = array("B", flags)
    glyph.coordinates = default
    glyph.program = Program()
    glyph.program.fromBytecode([])
    glyph.recalcBounds(glyf)

    variations = []
    for support, delta in zip(model.supports[1:], deltas):
        points = [(round(x), round(y)) for x, y in delta]
        if any(x or y for x, y in points):
            variations.append(TupleVariation(support, points + [(0, 0)] * 4))
    # Retain exact original phantom deltas rather than resampling the metrics.
    for original in gvar[name]:
        phantom = [pt or (0, 0) for pt in original.coordinates[-4:]]
        if any(x or y for x, y in phantom):
            variations.append(TupleVariation(original.axes, [(0, 0)] * len(default) + phantom))
    glyf[name] = glyph
    gvar[name] = variations
    font["hmtx"][name] = font["hmtx"][name][0], glyph.xMin


def _widths(font, model, updated):
    """Apply the same weight correction to HVAR and the right phantom point."""
    glyf = font["glyf"]
    store = font["HVAR"].table.VarStore
    regions = store.VarRegionList.Region
    axes = [a.axisTag for a in font["fvar"].axes]
    mapping = font["HVAR"].table.AdvWidthMap.mapping
    index = {}
    for name, base in updated.items():
        default, *deltas = model.getDeltas([_advance(base, w) for w in WEIGHTS], round=round)
        advance, lsb = font["hmtx"][name]
        font["hmtx"][name] = advance + default, lsb
        glyph = glyf[name]
        count = len(glyph.components) if glyph.isComposite() else len(glyph.coordinates)
        for support, dx in zip(model.supports[1:], deltas):
            if dx:
                points = [(0, 0)] * (count + 1) + [(dx, 0), (0, 0), (0, 0)]
                font["gvar"].variations[name].append(TupleVariation(support, points))

        old = mapping[name]
        if (old, base) not in index:
            data = store.VarData[old >> 16]
            values = dict(zip(data.VarRegionIndex, data.Item[old & 65535]))
            for support, dx in zip(model.supports[1:], deltas):
                if not dx:
                    continue
                region = buildVarRegion(support, axes)
                if region not in regions:
                    regions.append(region)
                i = regions.index(region)
                values[i] = values.get(i, 0) + dx
            index[old, base] = len(store.VarData) << 16
            store.VarData.append(buildVarData(list(values), [list(values.values())]))
        mapping[name] = index[old, base]
    store.VarDataCount = len(store.VarData)
    store.VarRegionList.RegionCount = len(regions)


def _top_marks(font, model, tips, updated):
    """Keep combining accents clear of the taller t and aligned with y and R."""
    lookups = font["GPOS"].table.LookupList.Lookup
    sub = next(s for lookup in lookups for s in position_subtables(lookup)
               if hasattr(s, "BaseArray") and "t" in s.BaseCoverage.glyphs)
    above = sub.MarkArray.MarkRecord[sub.MarkCoverage.glyphs.index("acutecomb")].Class
    bases = dict(zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord))
    changes = Adjustments(font, model)
    top = variable_anchor(changes, tips)
    changes.finish()
    # The caron in ť extends above the stem and retains its own top anchor.
    for name in ("t", "uni0163", "uni021B"):
        bases[name].BaseAnchor[above] = top
    for name, base in updated.items():
        if name == "Rcaron" and not font["glyf"][name].isComposite():
            continue
        anchor = copy(bases[name].BaseAnchor[above])
        anchor.XCoordinate += round(_advance(base, 400) / 2)
        bases[name].BaseAnchor[above] = anchor


def _display_spacing(font, italic):
    # Measured maximum extra advances at opsz 40. Fade to zero at text
    # sizes, independently of GRAD. Include precomposed accented forms.
    pairs = {}
    for y in ("y", "yacute", "ycircumflex", "ydieresis", "ygrave", "uni1EF9"):
        pairs["Aogonek", y] = 52 if italic else 38
        pairs["uni0163", y] = 24 if italic else 32
    for y in ("uni1EF9", "ycircumflex"):
        pairs["imacron", y] = 14
    pairs["uni1EF9", "imacron"] = 14
    pairs["ycircumflex", "imacron"] = 18 if italic else 16
    pairs["ydieresis", "imacron"] = 14 if italic else 16
    if italic:
        pairs["imacron", "ydieresis"] = 14
    else:
        for k in ("k", "uni0137"):
            for s in ("s", "sacute", "scaron", "scedilla", "uni0219"):
                pairs[k, s] = 14
            pairs[k, "uni2153"] = pairs[k, "uni215B"] = 16
            pairs[k, "uni215E"] = 20

    store = font["GDEF"].table.VarStore
    regions = store.VarRegionList.Region
    axes = [a.axisTag for a in font["fvar"].axes]
    region = buildVarRegion({"opsz": (0., 1., 1.)}, axes)
    if region not in regions:
        regions.append(region)
    store.VarRegionList.RegionCount = len(regions)
    steps = sorted(set(pairs.values()))
    offset = len(store.VarData) << 16
    store.VarData.append(buildVarData([regions.index(region)], [[v] for v in steps]))
    store.VarDataCount = len(store.VarData)
    values = {
        pair: (buildValue({"XAdvance": 0, "XAdvDevice": buildVarDevTable(offset + steps.index(v))}), None)
        for pair, v in pairs.items()
    }
    gpos = font["GPOS"].table
    sub = buildPairPosGlyphsSubtable(values, font.getReverseGlyphMap())
    kern = next(r.Feature for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == "kern")
    kern.LookupListIndex.append(len(gpos.LookupList.Lookup))
    kern.LookupCount = len(kern.LookupListIndex)
    gpos.LookupList.Lookup.append(buildLookup([sub]))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)


def set_default_letters(font):
    """Install the five outlines after optical rebasing and Grade construction."""
    slant = tan(radians(-font["post"].italicAngle))
    weights = {w: round(font.normalizeLocation({"wght": w})["wght"] * 16384) / 16384 for w in WEIGHTS}
    locations, masters = [], []
    for w, o, grade in product(WEIGHTS, OPTICAL, (-1, 0, 1)):
        loc = {key: v for key, v in (("wght", weights[w]), ("opsz", o), ("GRAD", grade)) if v}
        locations.append(loc)
        masters.append(_master(font.getGlyphSet(location=loc, normalized=True), w, slant))
    model = VariationModel(locations, axisOrder=["opsz", "wght", "GRAD"])
    # Capture the stem centres before getDeltas modifies the coordinates in place.
    tips = [((a[0] + b[0]) / 2, a[1]) for a, b in (m["t"][9:11] for m in masters)]
    for name in masters[0]:
        _install(font, name, model, masters)

    glyf = font["glyf"]
    updated = {n: n[0] for n in masters[0] if n in ("y", "R", "Rcaron")}
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if not glyph.isComposite():
            continue
        base = next((c.glyphName for c in glyph.components if c.glyphName in masters[0]), None)
        if not base:
            continue
        # The rupee sign uses R as one component of Rs, not as its base.
        if base in updated and name != "uni20A8":
            updated[name] = base
            for part in glyph.components:
                if part.glyphName != base:
                    part.x += round(_advance(base, 400) / 2)
        glyph.recalcBounds(glyf)
        font["hmtx"][name] = font["hmtx"][name][0], glyph.xMin

    _widths(font, VariationModel([{"wght": v} if v else {} for v in weights.values()]), updated)
    _top_marks(font, model, tips, updated)
    _display_spacing(font, bool(slant))
