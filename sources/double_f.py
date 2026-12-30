"""A short first f for ff, ffi and ffl, including the optional curved l."""

from copy import deepcopy

from fontTools.otlLib.builder import buildCoverage, buildLookup
from fontTools.ttLib.tables import otTables as ot

if __package__:
    from .optical import _adjust
    from .spacing import position_subtables
else:
    from optical import _adjust
    from spacing import position_subtables


def prepare_double_f(font):
    """Copy the graded f so the two stems move identically at every grade."""
    name = "f.short"
    glyf = font["glyf"]
    glyf.glyphs[name] = deepcopy(glyf["f"])
    font["hmtx"][name] = font["hmtx"]["f"]
    hvar = font["HVAR"].table.AdvWidthMap.mapping
    hvar[name] = hvar["f"]
    variations = font["gvar"].variations
    variations[name] = deepcopy(variations["f"])
    font["GDEF"].table.GlyphClassDef.classDefs[name] = 1
    order = font.getGlyphOrder() + [name]
    font.setGlyphOrder(order)
    glyf.glyphOrder = order

    # Keep the stem and left edge fixed. Trim the shoulder less than the
    # crossbar so the two hooks keep their rhythm. At text sizes the wider
    # sidebearings already provide most of the clearance.
    _adjust(font, (name,), {
        4: (-3, 0), 5: (-6, 0), 6: (-14, 0), 7: (-14, 0), 8: (-5, 0),
        9: (-2, 0), 15: (-36, 0), 16: (-36, 0),
    }, {(400, 9): .14, (400, 14): .17, (400, 24): .20, (400, 40): 1})

    # Expanding sparse variations on the rebased grid can produce
    # fractional interpolated coordinates. TrueType deltas are integral.
    for variation in variations[name]:
        variation.roundDeltas()

    # Keep incoming pairs such as Af. The new glyph ID is last, so new
    # PairValueRecords remain sorted. Outgoing ff spacing is drawn in.
    table = font["GPOS"].table
    kern = next(r.Feature for r in table.FeatureList.FeatureRecord if r.FeatureTag == "kern")
    for idx in kern.LookupListIndex:
        for sub in position_subtables(table.LookupList.Lookup[idx]):
            if sub.Format == 2:
                classes = sub.ClassDef2.classDefs
                if "f" in classes:
                    classes[name] = classes["f"]
                continue
            for group in sub.PairSet:
                pair = next((p for p in group.PairValueRecord if p.SecondGlyph == "f"), None)
                if pair:
                    twin = deepcopy(pair)
                    twin.SecondGlyph = name
                    group.PairValueRecord.append(twin)
                    group.PairValueCount += 1

    # Run after fi/fl and ss01. Keeping the first f separate preserves
    # the existing i dot, l alternate and tracking between the two stems.
    ids = font.getReverseGlyphMap()
    sub = ot.ReverseChainSingleSubst()
    sub.Format = 1
    sub.Coverage = buildCoverage(["f"], ids)
    sub.BacktrackCoverage = []
    sub.BacktrackGlyphCount = 0
    sub.LookAheadCoverage = [buildCoverage(["f", name, "fi", "fl", "fl.ss01"], ids)]
    sub.LookAheadGlyphCount = 1
    sub.Substitute = [name]
    sub.GlyphCount = 1
    table = font["GSUB"].table
    liga = next(r.Feature for r in table.FeatureList.FeatureRecord if r.FeatureTag == "liga")
    liga.LookupListIndex.append(len(table.LookupList.Lookup))
    liga.LookupCount = len(liga.LookupListIndex)
    table.LookupList.Lookup.append(buildLookup([sub]))
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
