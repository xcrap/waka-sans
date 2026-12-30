"""Build the small figures, fractions and ordinal rules in both variable fonts."""

from math import radians, tan
from unicodedata import category

from fontTools import subset  # Register GSUB lookup and feature remapping methods.
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildPairPosGlyphsSubtable, buildValue
from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.pens.ttGlyphPen import TTGlyphPen, TTGlyphPointPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation

if __package__:
    from .characters import _add_drawings
    from .spacing import Adjustments, InkProfile, bounds, design_space, masters, pair_adjustments
else:
    from characters import _add_drawings
    from spacing import Adjustments, InkProfile, bounds, design_space, masters, pair_adjustments


SUPERIOR_LETTERS = "stndrh"


def _superior_letters(font):
    """Draw six unencoded letters aligned with the existing superior figures."""
    model = design_space(font)
    slope = tan(radians(-font["post"].italicAngle))
    # Compensate for small strokes as in the raised figures. Widen slightly
    # relative to the vertical scale to keep the counters and joins open.
    weights = {-1.0: -.78, -.21875: .18, 0.0: .45, 1.0: 1.0}
    drawings = []
    for loc in model.origLocations:
        actual = font.getGlyphSet(location=loc, normalized=True)
        heavier = dict(loc, wght=weights[loc.get("wght", 0)])
        gs = font.getGlyphSet(location=heavier, normalized=True)
        baseline = bounds(actual, "uni00B2")[1]
        top = bounds(actual, "H")[3]
        sx, sy = .56, (top - baseline) / bounds(gs, "h")[3]
        # Scale perpendicular to the italic stem, retaining the original
        # slope and its 45-unit baseline overhang in the slanted source.
        dx = 10 + slope * baseline - (45 * (1 - sx) if slope else 0)
        master = {}
        for letter in SUPERIOR_LETTERS:
            pen = TTGlyphPointPen(gs)
            gs[letter].drawPoints(pen)
            glyph = pen.glyph()
            for i, (x, y) in enumerate(glyph.coordinates):
                glyph.coordinates[i] = (otRound(dx + x * sx + slope * y * (sy - sx)),
                                        otRound(baseline + y * sy))
            advance = otRound(gs[letter].width * sx) + 20
            master[letter + ".ordn"] = (glyph, advance, 0)
        drawings.append(master)
    _add_drawings(font, model, drawings)


def _small_digits(font):
    """Keep 1–4 intact. Reuse the complete superscript outlines and advances."""
    gsub = font["GSUB"].table
    records = {r.FeatureTag: r.Feature for r in gsub.FeatureList.FeatureRecord}

    def mapping(tag):
        index, = records[tag].LookupListIndex
        return gsub.LookupList.Lookup[index].SubTable[0].mapping

    glyf = font["glyf"]
    hvar = font["HVAR"].table.AdvWidthMap.mapping
    gvar = font["gvar"].variations
    order = list(font.getGlyphOrder())
    sups, numr, dnom = (mapping(tag) for tag in ("sups", "numr", "dnom"))
    # Follow the drawn denominator's baseline and the italic's slanted axis.
    base = glyf[dnom["two"]].components[0]
    os2 = font["OS/2"]

    def component(name, source, dx, dy):
        pen = TTGlyphPen(glyf)
        pen.addComponent(source, (1, 0, 0, 1, dx, dy))
        glyph = pen.glyph()
        glyph.recalcBounds(glyf)
        glyf.glyphs[name] = glyph
        order.append(name)
        font["hmtx"][name] = (font["hmtx"][source][0], glyph.xMin)
        hvar[name] = hvar[source]
        # A composite has one delta per component plus the four phantom
        # points. Static instancing needs the latter even when HVAR exists.
        gvar[name] = [
            TupleVariation(tv.axes, [(0, 0)] + [d or (0, 0) for d in tv.coordinates[-4:]])
            for tv in gvar[source] if any(d and d != (0, 0) for d in tv.coordinates[-4:])
        ]
        return name

    digits = [font.getBestCmap()[ord(c)] for c in "0123456789"]
    for i, digit in enumerate(digits):
        # Temporary identities for decimal and clock digits during frac.
        # Reuse the original glyphs so this adds no new character drawings.
        component(digit + ".guard", digit, 0, 0)
        raised = sups[digit]
        if digit not in numr:
            numr[digit] = component(digit + ".numr", raised, 0, 0)
            dnom[digit] = component(digit + ".dnom", raised, base.x, base.y)
        cp = 0x2080 + i
        name = component(f"uni{cp:04X}", raised, base.x + os2.ySubscriptXOffset,
                         base.y - os2.ySubscriptYOffset)
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[cp] = name
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    return digits


def _rules(font, digits):
    # Guard the separator, then propagate outwards from it. This avoids
    # enumerating operand lengths, and precomposed halves and quarters only
    # replace the entire fraction. U+2044 unambiguously requests a fraction.
    cmap = font.getBestCmap()
    letters = sorted({name for cp, name in cmap.items() if category(chr(cp))[0] in "LM"})
    other_numbers = sorted({name for cp, name in cmap.items()
                            if category(chr(cp))[0] == "N" and name not in digits})
    guards = []
    # Check nearby identifier and date boundaries.
    for n in range(1, 11):
        run = " ".join(["@digit"] * n)
        guards.append(f"ignore sub @edge {run} slash', slash' {run} @edge;")
    # Restrict ordinal substitutions to whole tokens. For runs beyond the
    # lookbehind limit, leave the suffix alone even in long identifiers.
    ordinals = []
    for n in range(1, 18):
        run = " ".join(["@digit"] * n)
        prefix = "@ordEdge " if n <= 16 else ""
        ordinals.append(f"ignore sub {prefix}{run} @initial', {prefix}{run} period @suffix';")
    return f"""
        @digit = [{' '.join(digits)}];
        @num = [{' '.join(d + '.numr' for d in digits)}];
        @den = [{' '.join(d + '.dnom' for d in digits)}];
        @letters = [{' '.join(letters)}];
        @edge = [@letters underscore slash fraction];
        @separator = [comma period colon];
        @guard = [{' '.join(d + '.guard' for d in digits)}];

        feature frac {{
            # Walk out from separators flanked by digits, in both directions.
            # This protects arbitrary precision without limiting the length
            # of real fractions or consuming punctuation in "(1/2), 3/4."
            lookup ProtectRight {{
                sub [@digit @guard] @separator @digit' by @guard;
                sub @guard @digit' by @guard;
            }} ProtectRight;
            lookup ProtectLeft {{
                rsub @digit' @separator @guard by @guard;
                rsub @digit' @guard by @guard;
            }} ProtectLeft;
            lookup Separator {{
                {' '.join(guards)}
                # Five or more digits cannot be a month/year or year/month.
                sub @digit slash' @digit @digit @digit @digit @digit by fraction;
                sub @digit @digit @digit @digit @digit slash' @digit by fraction;
                # Protect month/year and year/month in addition to slash chains.
                ignore sub slash' one nine @digit @digit, slash' two zero @digit @digit;
                ignore sub one nine @digit @digit slash', two zero @digit @digit slash';
                sub @digit slash' @digit by fraction;
            }} Separator;
            # Restore before processing explicit U+2044 and other features.
            lookup RestoreDigits {{ sub @guard by @digit; }} RestoreDigits;
            lookup ShortFraction {{
                ignore sub @digit @digit' fraction' @digit', @digit' fraction' @digit' @digit;
                sub one' fraction' two' by onehalf;
                sub one' fraction' four' by onequarter;
                sub three' fraction' four' by threequarters;
            }} ShortFraction;
            lookup Numerators {{
                rsub @digit' [fraction @num] by @num;
            }} Numerators;
            lookup Denominators {{
                sub [fraction @den] @digit' by @den;
            }} Denominators;
        }} frac;

        @suffix = [A a O o];
        @ordinal = [ordfeminine ordfeminine ordmasculine ordmasculine];
        @ordEdge = [@edge @num @den i.loclTRK {' '.join(other_numbers)}];
        @initial = [@suffix s n r t];
        lookup Superior {{
            sub [{' '.join(SUPERIOR_LETTERS)}] by [{' '.join(c + '.ordn' for c in SUPERIOR_LETTERS)}];
        }} Superior;
        feature ordn {{
            ignore sub @suffix' [@ordEdge @digit];
            ignore sub [s n r t]' [t d h] [@ordEdge @digit];
            {' '.join(ordinals)}
            # Bare uppercase suffixes are common in seats and product codes.
            sub @digit [a o]' by [ordfeminine ordmasculine];
            sub @digit period @suffix' by @ordinal;
            # The final two digits determine the English suffix. Do not
            # silently turn an incorrect ending (11st, 21th) into an ordinal.
            ignore sub one [one two three] [s n r]';
            sub one [one two three] t' lookup Superior h' lookup Superior;
            sub one s' lookup Superior t' lookup Superior;
            sub two n' lookup Superior d' lookup Superior;
            sub three r' lookup Superior d' lookup Superior;
            sub [zero four five six seven eight nine] t' lookup Superior h' lookup Superior;
        }} ordn;

        lookup Lowered {{ sub @digit by [{' '.join(f'uni208{i}' for i in range(10))}]; }} Lowered;
        feature subs {{ lookup Lowered; }} subs;
        feature sinf {{ lookup Lowered; }} sinf;
    """


def prepare_numbers(font):
    """Compile the new rules separately to preserve unrelated layout tables."""
    # NFC converts the ohm sign to capital omega.
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[0x03A9] = table.cmap[0x2126]
    digits = _small_digits(font)
    _superior_letters(font)
    extra = TTFont()
    extra.setGlyphOrder(font.getGlyphOrder())
    addOpenTypeFeaturesFromString(extra, _rules(font, digits), tables=["GSUB"])
    src, dst = extra["GSUB"].table, font["GSUB"].table
    # Remap both the contextual references and their top-level feature lists.
    indices = [None] * dst.LookupList.LookupCount + list(range(src.LookupList.LookupCount))
    for lookup in src.LookupList.Lookup:
        lookup.subset_lookups(indices)
        dst.LookupList.Lookup.append(lookup)
    dst.LookupList.LookupCount = len(dst.LookupList.Lookup)
    records = dst.FeatureList.FeatureRecord
    existing = {r.FeatureTag: r for r in records}
    for record in src.FeatureList.FeatureRecord:
        record.Feature.subset_lookups(indices)
        if record.FeatureTag in existing:
            existing[record.FeatureTag].Feature = record.Feature
            continue
        # Make both new features available wherever the superscripts are.
        superscript = records.index(existing["sups"])
        for script in dst.ScriptList.ScriptRecord:
            languages = [r.LangSys for r in script.Script.LangSysRecord]
            for lang in [script.Script.DefaultLangSys, *languages]:
                if lang and superscript in lang.FeatureIndex:
                    lang.FeatureIndex.append(len(records))
                    lang.FeatureCount = len(lang.FeatureIndex)
        records.append(record)
    order = sorted(range(len(records)), key=lambda i: records[i].FeatureTag)
    dst.FeatureList.subset_features(order)
    dst.ScriptList.subset_features(order, font["GSUB"].retain_empty_scripts())
    if getattr(dst, "FeatureVariations", None):
        dst.FeatureVariations.subset_features(order)
    font["GSUB"].prune_lookups()
    font["OS/2"].usMaxContext = maxCtxFont(font)


def _add_fractions(font, digits, model, pairs):
    """Reuse the shaped fraction's components and pair spacing at each master."""
    fractions = {"⅓": (1, 3), "⅔": (2, 3), "⅛": (1, 8),
                 "⅜": (3, 8), "⅝": (5, 8), "⅞": (7, 8)}
    cmap = {ord(ch): f"uni{ord(ch):04X}" for ch in fractions}
    drawings = []
    for i, loc in enumerate(model.origLocations):
        gs = font.getGlyphSet(location=loc, normalized=True)
        master = {}
        for ch, (numerator, denominator) in fractions.items():
            left = digits[numerator] + ".numr"
            right = digits[denominator] + ".dnom"
            slash_x = otRound(gs[left].width) + pairs[left, "fraction"][i]
            right_x = slash_x + otRound(gs["fraction"].width) + pairs["fraction", right][i]
            pen = TTGlyphPen(gs)
            for name, x in ((left, 0), ("fraction", slash_x), (right, right_x)):
                pen.addComponent(name, (1, 0, 0, 1, x, 0))
            master[cmap[ord(ch)]] = (pen.glyph(), right_x + otRound(gs[right].width), 0)
        drawings.append(master)
    _add_drawings(font, model, drawings)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(cmap)


def space_fractions(font):
    """Match the actual slash clearance of 1⁄2 across weights and optical sizes."""
    changes = Adjustments(font)
    digits = [font.getBestCmap()[ord(c)] for c in "0123456789"]
    pairs = {(d + ".numr", "fraction"): [] for d in digits}
    pairs.update({("fraction", d + ".dnom"): [] for d in digits})
    for gs, instance in masters(font, changes):
        kern = pair_adjustments(font, instance)
        ink = {g: InkProfile(gs, g) for g in {name for pair in pairs for name in pair}}

        def clearance(left, right):
            end, start = ink[left].right, ink[right].left
            return gs[left].width - max(end[y] - start[y] for y in end.keys() & start.keys())

        before = clearance("one.numr", "fraction") + kern("one.numr", "fraction")
        after = clearance("fraction", "two.dnom") + kern("fraction", "two.dnom")
        for (left, right), values in pairs.items():
            target = after if left == "fraction" else before
            values.append(otRound(target - clearance(left, right)))

    rules = {}
    for pair, values in pairs.items():
        advance, device = changes.encode(values)
        rule = {"XAdvance": advance}
        if device is not None:
            rule["XAdvDevice"] = device
        rules[pair] = (buildValue(rule), None)
    changes.finish()
    # First match wins. Override the few existing pairs in the same lookup
    # so their original offsets cannot be added twice.
    gpos = font["GPOS"].table
    kern = next(r.Feature for r in gpos.FeatureList.FeatureRecord if r.FeatureTag == "kern")
    lookup = gpos.LookupList.Lookup[kern.LookupListIndex[0]]
    lookup.SubTable.insert(0, buildPairPosGlyphsSubtable(rules, font.getReverseGlyphMap()))
    lookup.SubTableCount = len(lookup.SubTable)
    _add_fractions(font, digits, changes.model, pairs)
