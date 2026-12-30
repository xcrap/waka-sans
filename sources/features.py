"""Complete the superscripts and keep symbol shortcuts opt-in."""

from unicodedata import category

from fontTools import subset
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import ChainContextSubstBuilder, ChainContextualRule, LigatureSubstBuilder
from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.pens.ttGlyphPen import TTGlyphPointPen
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

if __package__:
    from .spacing import bounds, design_space
else:
    from spacing import bounds, design_space


def _retire_alternates(font):
    # The source uses contextual ligatures for entire words like arrow_down.
    # Retain this vocabulary under discretionary ligatures only. Reorder the
    # feature list and remap every language system referencing it.
    gsub = font["GSUB"].table
    records = gsub.FeatureList.FeatureRecord
    for record in records:
        if record.FeatureTag == "calt":
            record.FeatureTag = "dlig"
        if record.FeatureTag == "aalt":
            for index in record.Feature.LookupListIndex:
                lookup = gsub.LookupList.Lookup[index]
                for sub in lookup.SubTable:
                    if lookup.LookupType == 1:
                        sub.mapping = {k: v for k, v in sub.mapping.items() if ".ss" not in v}
                    elif lookup.LookupType == 3:
                        sub.alternates = {
                            k: kept for k, values in sub.alternates.items()
                            if (kept := [v for v in values if ".ss" not in v])
                        }
    order = sorted(range(len(records)), key=lambda i: records[i].FeatureTag)
    gsub.FeatureList.subset_features(order)
    gsub.ScriptList.subset_features(order, font["GSUB"].retain_empty_scripts())
    if getattr(gsub, "FeatureVariations", None):
        gsub.FeatureVariations.subset_features(order)

    # Follow layout references as well as Unicode. This retains accents, true
    # ligatures, localized forms and the optional roundel icons.
    options = subset.Options()
    options.name_IDs = options.name_languages = ["*"]
    options.name_legacy = options.notdef_outline = options.glyph_names = True
    options.layout_features = [r.FeatureTag for r in records if r.Feature.LookupCount]
    options.layout_features.extend(r.FeatureTag for r in font["GPOS"].table.FeatureList.FeatureRecord)
    sub = subset.Subsetter(options)
    sub.populate(unicodes=font.getBestCmap())
    sub.subset(font)


def _complete_superscripts(font):
    # Keep the original drawn 1, 2, 3 and 4. For the other six digits use
    # Waka's default outlines at a compensating weight for each master.
    # The four normalized weight masters correspond to Thin, Light, Regular
    # and Ultra. The small figures need more stem weight at the light end.
    weights = {-1.0: -0.78, -0.21875: 0.18, 0.0: 0.45, 1.0: 1.0}
    model = design_space(font)
    table = font["GSUB"].table
    feature = next(r.Feature for r in table.FeatureList.FeatureRecord if r.FeatureTag == "sups")
    sups = table.LookupList.Lookup[feature.LookupListIndex[0]].SubTable[0].mapping
    ref = sups["two"]
    masters = []
    for loc in model.origLocations:
        actual = font.getGlyphSet(location=loc, normalized=True)
        heavier = dict(loc, wght=weights[loc.get("wght", 0)])
        outlines = font.getGlyphSet(location=heavier, normalized=True)
        # Match the width and italic offset of the existing raised two.
        left, baseline, right, _ = bounds(actual, ref)
        masters.append((outlines, otRound(actual[ref].width), (left + right) / 2,
                        right - left, baseline))

    order = list(font.getGlyphOrder())
    hvar = font["HVAR"].table.AdvWidthMap.mapping
    cmap = font.getBestCmap()
    for digit in "056789":
        src = cmap[ord(digit)]
        cp = 0x2070 + int(digit)
        name = f"uni{cp:04X}"
        coords = []
        for glyphs, advance, center, width, baseline in masters:
            pen = TTGlyphPointPen(glyphs)
            glyphs[src].drawPoints(pen)
            glyph = pen.glyph()
            left, _, right, _ = bounds(glyphs, src)
            scale = width / (right - left)
            # Round digits sit slightly outside the flat baseline and cap.
            points = GlyphCoordinates([
                (otRound(center + (x - (left + right) / 2) * scale),
                 otRound(baseline + y * (700 - baseline) / 700))
                for x, y in glyph.coordinates
            ])
            points.extend([(0, 0), (advance, 0), (0, 0), (0, 0)])
            coords.append(points)

        deltas = model.getDeltas(coords)
        glyph.coordinates = GlyphCoordinates(deltas[0][:-4])
        glyph.recalcBounds(font["glyf"])
        font["glyf"].glyphs[name] = glyph
        font["hmtx"][name] = (masters[0][1], glyph.xMin)
        font["gvar"].variations[name] = [
            TupleVariation(axes, list(delta))
            for axes, delta in zip(model.supports[1:], deltas[1:])
            if any(x or y for x, y in delta)
        ]
        hvar[name] = hvar[ref]
        sups[src] = name
        order.append(name)
        for sub in font["cmap"].tables:
            if sub.isUnicode():
                sub.cmap[cp] = name
    font.setGlyphOrder(order)
    font["glyf"].glyphOrder = order


def prepare_features(font):
    _retire_alternates(font)
    _complete_superscripts(font)


def _guard_shortcuts(font, feature):
    """Keep the original dlig vocabulary and order, but require complete tokens."""
    table = font["GSUB"].table.LookupList
    word = {name for cp, name in font.getBestCmap().items() if category(chr(cp))[0] in "LMN"}
    # Modifier letters also share the typographic quote glyphs. Quotes
    # around a shortcut should behave like parentheses around it.
    word.difference_update(("quoteleft", "quoteright"))
    word.update(("underscore", "i.loclTRK"))
    for index in feature.LookupListIndex:
        original = table.Lookup[index]
        # Leave the top-level lookup in place ahead of stylistic sets.
        # Delegate to its original ligatures only after checking both edges.
        nested = LigatureSubstBuilder(font, None)
        nested.lookup_index = len(table.Lookup)
        table.Lookup.append(original)
        guard = ChainContextSubstBuilder(font, None)
        for sub in original.SubTable:
            for first, choices in sub.ligatures.items():
                guard.rules.append(ChainContextualRule([word], [[first]], [], []))
                # Longer forms like arrow_left_right_roundel must win
                # before the trailing-word guard for arrow_left.
                for lig in sorted(choices, key=lambda x: -len(x.Component)):
                    glyphs = [[name] for name in (first, *lig.Component)]
                    guard.rules.append(ChainContextualRule([], glyphs, [word], []))
                    guard.rules.append(ChainContextualRule([], glyphs, [], [nested]))
        table.Lookup[index] = guard.build()
    table.LookupCount = len(table.Lookup)
    font["OS/2"].usMaxContext = maxCtxFont(font)


def refresh_alternates(font):
    """Expose the completed figure sets and stylistic forms in alternate pickers."""
    from fontTools.otlLib.builder import buildAlternateSubstSubtable, buildSingleSubstSubtable

    table = font["GSUB"].table
    features = {r.FeatureTag: r.Feature for r in table.FeatureList.FeatureRecord}
    _guard_shortcuts(font, features["dlig"])
    lookups = table.LookupList.Lookup
    choices = {}

    def add(source, alternate):
        options = choices.setdefault(source, [])
        if alternate not in options:
            options.append(alternate)

    # Keep the original localized, ordinal and case choices and their order.
    # Include only explicit single substitutions, never entire word shortcuts.
    for tag in ("aalt", "dnom", "numr", "sups", "subs", "ss01", "tnum", "ss02", "zero"):
        for i in features[tag].LookupListIndex:
            for sub in lookups[i].SubTable:
                for source, target in getattr(sub, "mapping", {}).items():
                    add(source, target)
                for source, targets in getattr(sub, "alternates", {}).items():
                    for target in targets:
                        add(source, target)

    # The source dedicates the first two lookups to aalt. Keep them disjoint
    # so choosing an alternate cannot trigger a second substitution.
    single, multiple = features["aalt"].LookupListIndex
    lookups[single].SubTable = [buildSingleSubstSubtable(
        {g: options[0] for g, options in choices.items() if len(options) == 1}
    )]
    lookups[multiple].SubTable = [buildAlternateSubstSubtable(
        {g: options for g, options in choices.items() if len(options) > 1}
    )]
