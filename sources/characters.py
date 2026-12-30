"""Measurement signs and the optional, more distinct forms of I and l."""

from copy import deepcopy
from math import radians, tan

from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildLookup, buildSingleSubstSubtable
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen, TTGlyphPointPen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarRegion

if __package__:
    from .spacing import Adjustments, design_space, masters, variable_anchor, varied
else:
    from spacing import Adjustments, design_space, masters, variable_anchor, varied


def add_feature(font, tag, mapping, label=None):
    """Expose a single substitution in every language, retaining feature indices."""
    lookup = buildLookup([buildSingleSubstSubtable(mapping)])
    register_feature(font, "GSUB", tag, lookup, label)


def register_feature(font, table, tag, lookup, label=None):
    """Add a top-level GSUB or GPOS lookup for every supported language."""
    layout = font[table].table
    feature = ot.Feature()
    feature.FeatureParams = None
    if label:
        params = feature.FeatureParams = ot.FeatureParamsStylisticSet()
        params.Version = 0
        params.UINameID = font["name"].addName(label)
    feature.LookupListIndex = [len(layout.LookupList.Lookup)]
    feature.LookupCount = 1
    layout.LookupList.Lookup.append(lookup)
    layout.LookupList.LookupCount = len(layout.LookupList.Lookup)
    record = ot.FeatureRecord()
    record.FeatureTag, record.Feature = tag, feature
    records = layout.FeatureList.FeatureRecord
    index = next((i for i, r in enumerate(records) if r.FeatureTag > tag), len(records))
    records.insert(index, record)
    layout.FeatureList.FeatureCount = len(records)
    for sr in layout.ScriptList.ScriptRecord:
        for ls in [sr.Script.DefaultLangSys] + [r.LangSys for r in sr.Script.LangSysRecord]:
            if ls is None:
                continue
            ls.FeatureIndex = sorted([i + (i >= index) for i in ls.FeatureIndex] + [index])
            ls.FeatureCount = len(ls.FeatureIndex)
            if index <= ls.ReqFeatureIndex < 0xFFFF:
                ls.ReqFeatureIndex += 1
    if getattr(layout, "FeatureVariations", None):
        for rec in layout.FeatureVariations.FeatureVariationRecord:
            for sub in rec.FeatureTableSubstitution.SubstitutionRecord:
                if sub.FeatureIndex >= index:
                    sub.FeatureIndex += 1


def _points(gs, name):
    pen = TTGlyphPointPen(gs)
    gs[name].drawPoints(pen)
    return pen.glyph().coordinates


def _polygon(pen, points):
    pen.moveTo(points[0])
    for point in points[1:]:
        pen.lineTo(point)
    pen.closePath()


def _draw_master(gs, loc, slope):
    # Derive the bar weight, stem and italic offsets from this specific cut.
    i, small, e, t = [_points(gs, n) for n in ("I", "l", "E", "t")]
    cap = i[1][1]
    stem, bar = i[3][0] - i[0][0], e[1][1] - e[3][1]
    display = loc.get("opsz", 0)
    margin = otRound(45 - 18 * display)
    arm = otRound(132 - stem * .24 - 11 * display)
    width = 2 * arm + stem
    pen = TTGlyphPen(gs)
    # The origin follows the original italic baseline rather than centering
    # the sloping bounding box, which would move the foot too far to the left.
    x0 = margin - (45 if slope else 0)
    def point(x, y):
        return x0 + x + slope * y, y
    _polygon(pen, [point(x, y) for x, y in (
        (0, 0), (0, bar), (arm, bar), (arm, cap-bar), (0, cap-bar), (0, cap),
        (width, cap), (width, cap-bar), (width-arm, cap-bar),
        (width-arm, bar), (width, bar), (width, 0),
    )])
    result = {"I.ss01": (pen.glyph(), width + 2 * margin, x0 + arm - i[0][0])}

    # Keep both the inner and outer quadratics of t, replacing the crossbar
    # with a straight ascender. No transformed or overlapping outlines.
    dx = small[0][0] - otRound(t[4][0] - slope * t[4][1])
    foot = [(x + dx, y) for x, y in t]
    slash = _points(gs, "lslash")
    for name in ("l", "lslash"):
        pen = TTGlyphPen(gs)
        if name == "lslash":
            _polygon(pen, slash[:4])
        inset = slash[4][0] - small[0][0] if name == "lslash" else 0
        arc = [(x + inset, y) for x, y in foot]
        pen.moveTo(arc[0])
        pen.qCurveTo(*arc[1:5])
        pen.lineTo((small[1][0] + inset, small[1][1]))
        pen.lineTo((small[2][0] + inset, small[2][1]))
        pen.lineTo(arc[15])
        pen.qCurveTo(*arc[16:19])
        pen.lineTo(arc[19])
        pen.lineTo(arc[20])
        pen.closePath()
        advance = arc[20][0] + margin + (45 if slope else 0)
        result[name + ".ss01"] = (pen.glyph(), advance, 0)

    # Prime marks taper and lean farther than the italic. The extra slant is
    # independent of weight, and the gap grows along with the heavier marks.
    top = _points(gs, "degree")[8][1]
    bottom = 422 + 18 * display
    broad = otRound(24 + stem * .64)
    tip = otRound(broad * .48)
    gap = max(55, otRound(.63 * broad))
    for count, name in enumerate(("prime", "doubleprime"), 1):
        pen = TTGlyphPen(gs)
        for k in range(count):
            x = margin - (45 if slope else 0) + k * (broad + gap)
            a = x + slope * bottom
            b = x + 61 + slope * top
            _polygon(pen, [(a, bottom), (b, top), (b + broad, top), (a + tip, bottom)])
        advance = 2 * margin + (broad + gap) * count - gap + 77
        result[name] = (pen.glyph(), advance, 0)
    return result


def _compounds(font, gs, draws):
    """Carry the stylistic set through composed accents, Dutch IJ and fl."""
    for name in font.getGlyphOrder():
        source = font["glyf"][name]
        if not source.isComposite():
            continue
        base = next((c.glyphName for c in source.components if c.glyphName in ("I", "l")), None)
        if not base:
            continue
        twin = deepcopy(source)
        pen = RecordingPen()
        gs[name].draw(pen)
        _, advance, shift = draws[base + ".ss01"]
        growth = advance - otRound(gs[base].width)
        for part, (_, (_, matrix)) in zip(twin.components, pen.value):
            x, y = matrix[4:]
            if part.glyphName == base:
                part.glyphName += ".ss01"
            elif name == "IJ":
                x += growth
            elif name == "Iogonek":
                # Follow the right side of the new lower arm.
                x += shift + otRound(.78 * (draws["I.ss01"][0].coordinates[2][0]
                                            - draws["I.ss01"][0].coordinates[1][0]))
            elif name == "uni013C":
                x += otRound(.19 * growth)
            elif name != "fl":
                x += shift
            part.x, part.y = otRound(x), otRound(y)
            part.flags &= ~0x200  # Explicit phantom points control the advance.
        # Caron and middle dot already reserve room to the right of l.
        width = otRound(gs[name].width)
        advance = max(advance, width + 20) if name in ("lcaron", "ldot") else width + growth
        if name == "ldot" and font["post"].italicAngle:
            # Keep the dot between both stems as the foot of l.ss01 grows.
            twin.components[1].x += otRound((advance - width) / 2)
        draws[name + ".ss01"] = (twin, advance, shift)


def _add_drawings(font, model, drawings):
    """Build matching outline and advance variation from a single master grid."""
    glyf = font["glyf"]
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList.Region
    axes = [a.axisTag for a in font["fvar"].axes]
    indices = [regions.index(buildVarRegion(s, axes)) for s in model.supports[1:]]
    widths = []
    order = list(font.getGlyphOrder())
    for name in drawings[0]:
        points = []
        for master in drawings:
            glyph, advance, _ = master[name]
            xy = ([(c.x, c.y) for c in glyph.components] if glyph.isComposite()
                  else list(glyph.coordinates))
            points.append(GlyphCoordinates(xy + [(0, 0), (advance, 0), (0, 0), (0, 0)]))
        default, *deltas = model.getDeltas(points)
        glyph = drawings[0][name][0]
        glyph.recalcBounds(glyf)
        glyf.glyphs[name] = glyph
        order.append(name)
        font["hmtx"][name] = (default[-3][0], glyph.xMin)
        font["gvar"].variations[name] = [
            TupleVariation(axes, list(delta))
            for axes, delta in zip(model.supports[1:], deltas)
            if any(x or y for x, y in delta)
        ]
        hvar.AdvWidthMap.mapping[name] = (len(store.VarData) << 16) | len(widths)
        widths.append([d[-3][0] for d in deltas])
        font["GDEF"].table.GlyphClassDef.classDefs[name] = 1
    store.VarData.append(buildVarData(indices, widths))
    store.VarDataCount = len(store.VarData)
    font.setGlyphOrder(order)
    glyf.glyphOrder = order


def add_characters(font):
    model = design_space(font)
    drawings = []
    slope = tan(radians(-font["post"].italicAngle))
    for loc in model.origLocations:
        gs = font.getGlyphSet(location=loc, normalized=True)
        draws = _draw_master(gs, loc, slope)
        _compounds(font, gs, draws)
        drawings.append(draws)
    _add_drawings(font, model, drawings)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update({
                0x2010: table.cmap[0x2D], 0x2011: table.cmap[0x2D],
                0x03BC: table.cmap[0xB5], 0x2032: "prime", 0x2033: "doubleprime",
            })
    mapping = {g[:-5]: g for g in drawings[0] if g.endswith(".ss01")}
    add_feature(font, "ss01", mapping, "Distinct I and l")


def _catalan_dot(font, model):
    """Keep the italic l·l dot clear at positive grade, with the same advance."""
    # Size the dot separately inside ŀ. A standalone middle dot (or the
    # one beside capital L) has considerably more room on either side.
    name = "periodcentered.loclCAT"
    drawings = []
    for loc in model.origLocations:
        gs = font.getGlyphSet(location=loc, normalized=True)
        pen = TTGlyphPointPen(gs)
        gs["periodcentered"].drawPoints(pen)
        dot = pen.glyph()
        x0, y0, x1, y1 = dot.coordinates.calcBounds()
        # A fifth smaller, centred four units closer to the first stem.
        dot.coordinates = GlyphCoordinates([
            (otRound(.8 * x + .1 * (x0 + x1)) - 4, otRound(.8 * y + .1 * (y0 + y1)))
            for x, y in dot.coordinates
        ])
        drawings.append({name: (dot, otRound(gs["periodcentered"].width), 0)})
    _add_drawings(font, model, drawings)
    for base in ("ldot", "ldot.ss01"):
        glyph = font["glyf"][base]
        dot = next(c for c in glyph.components if c.glyphName == "periodcentered")
        dot.glyphName = name
        glyph.recalcBounds(font["glyf"])


def extend_marks(font):
    """Finish the middle dot and combining marks after spacing the alternates."""
    changes = Adjustments(font)
    if font["post"].italicAngle:
        _catalan_dot(font, changes.model)
    grid = list(masters(font, changes))
    shifts = []
    for gs, _ in grid:
        original = _points(gs, "I")
        alt = _points(gs, "I.ss01")
        # Left edge of the stem at the same height as the lower bar.
        shifts.append(alt[2][0] - original[0][0] -
                      alt[2][1] * (original[1][0] - original[0][0]) / original[1][1])
    ids = font.getReverseGlyphMap()
    for lookup in font["GPOS"].table.LookupList.Lookup:
        if lookup.LookupType != 4:
            continue
        for sub in lookup.SubTable:
            bases = dict(zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord))
            for name, old in list(bases.items()):
                if name + ".ss01" not in ids:
                    continue
                new = bases[name + ".ss01"] = deepcopy(old)
                if name.startswith("I"):
                    for i, anchor in enumerate(old.BaseAnchor):
                        if anchor:
                            coords = [(otRound(varied(anchor.XCoordinate, getattr(anchor, "XDeviceTable", None), data) + dx),
                                       otRound(varied(anchor.YCoordinate, getattr(anchor, "YDeviceTable", None), data)))
                                      for dx, (_, data) in zip(shifts, grid)]
                            new.BaseAnchor[i] = variable_anchor(changes, coords)
            sub.BaseCoverage.glyphs = sorted(bases, key=ids.get)
            sub.BaseArray.BaseRecord = [bases[g] for g in sub.BaseCoverage.glyphs]
            sub.BaseArray.BaseCount = len(bases)
    changes.finish()
