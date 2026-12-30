"""Center punctuation on lining figures and optionally on capital letters."""

from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildCoverage, buildLookup, buildSinglePos, buildValue
from fontTools.otlLib.maxContextCalc import maxCtxFont
from fontTools.ttLib.tables import otTables as ot

if __package__:
    from .characters import register_feature
    from .spacing import Adjustments, bounds, masters
else:
    from characters import register_feature
    from spacing import Adjustments, bounds, masters


def _context(lookup_index, before, mark, after):
    """Apply one positioning lookup, or stop on an excluded context."""
    chain = ot.ChainContextPos()
    chain.Format = 3
    chain.BacktrackCoverage = before  # Nearest glyph first.
    chain.BacktrackGlyphCount = len(before)
    chain.InputCoverage = [mark]
    chain.InputGlyphCount = 1
    chain.LookAheadCoverage = after
    chain.LookAheadGlyphCount = len(after)
    chain.PosLookupRecord = []
    if lookup_index is not None:
        record = ot.PosLookupRecord()
        record.SequenceIndex = 0
        record.LookupListIndex = lookup_index
        chain.PosLookupRecord.append(record)
    chain.PosCount = len(chain.PosLookupRecord)
    return chain


def align_punctuation(font):
    # GPOS preserves each glyph's original kerning, widths and Unicode mapping.
    # Measure after rebasing opsz. The source dashes and math signs vary with
    # size, weight and slope, so a single fixed vertical offset will not do.
    changes = Adjustments(font)
    sets = [gs for gs, _ in masters(font, changes)]
    ids = font.getReverseGlyphMap()
    cmap = font.getBestCmap()

    def variants(chars):
        for ch in chars:
            base = cmap[ord(ch)]
            for suffix in ("", ".tnum", ".ss02", ".zero", ".tnum.zero", ".ss02.zero"):
                if base + suffix in ids:
                    yield base + suffix

    def coverage(chars):
        return buildCoverage(list(variants(chars)), ids)

    def center(name, gs):
        _, bottom, _, top = bounds(gs, name)
        return (bottom + top) / 2

    def position(chars, reference):
        rules = {}
        for name in variants(chars):
            offsets = [otRound(center(reference, gs) - center(name, gs)) for gs in sets]
            offset, device = changes.encode(offsets)
            rule = {"YPlacement": offset}
            if device is not None:
                rule["YPlaDevice"] = device
            rules[name] = buildValue(rule)
        return buildLookup(buildSinglePos(rules, ids))

    unary, thresholds = "+−±", "<>≤≥≈"
    operators = unary + thresholds + "×÷=≠"
    lookups = font["GPOS"].table.LookupList
    index = len(lookups.Lookup)
    lookups.Lookup.append(position(":" + operators, "zero"))
    digits = coverage("0123456789")
    space = coverage(" \u00a0\u2007\u2008\u2009\u202f")
    signs = coverage(operators)
    # A clock or ratio requires adjacent digits. A binary expression can
    # have a space on either or both sides of the operator.
    rules = [_context(index, [digits], coverage(":"), [digits])]
    for left in ([digits], [space, digits]):
        for right in ([digits], [space, digits]):
            rules.append(_context(index, left, signs, right))

    # Match binary expressions first so a sign is never raised twice.
    # Keep identifiers and language names such as A+1 and C++17 intact.
    prefix = coverage(unary + thresholds)
    blocked = {name for code, name in cmap.items() if chr(code).isalpha()}
    # Modifier apostrophes share glyphs with quotes around prices.
    blocked.difference_update(("quoteleft", "quoteright"))
    blocked.update(name for name in ids if name.endswith((".ss01", ".loclTRK")))
    blocked.update(variants(unary + "_"))
    rules.append(_context(None, [buildCoverage(blocked, ids)], prefix, []))

    # An amount can have spaces around its currency symbol, including
    # non-breaking spaces. Only comparisons accept a spaced bare number
    # or a signed threshold, keeping a standalone "+ 1" unchanged.
    currency = coverage("€$£¥¢¤₹₺₽₨")
    rules.append(_context(index, [], prefix, [digits]))
    for gap in ([], [space]):
        for amount in ([currency, digits], [currency, space, digits]):
            rules.append(_context(index, [], prefix, gap + amount))
        rules.append(_context(index, [], coverage(thresholds), gap + [coverage(unary), digits]))
    rules.append(_context(index, [], coverage(thresholds), [space, digits]))

    if font["post"].italicAngle:
        # Centering the italic zero in its tabular cell brings its left
        # edge into the preceding dash at display sizes. Borrow space from
        # the dash's left bearing without changing either advance. The
        # wider stable cells have their own spacing and need no correction.
        shift, device = changes.encode([-30 if loc.get("opsz") == 1 else 0
                                        for loc in changes.model.origLocations])
        value = buildValue({"XPlacement": shift, "XPlaDevice": device})
        dashes = [cmap[ord(ch)] for ch in "-–—"]
        zeros = buildCoverage(["zero.tnum", "zero.tnum.zero"], ids)
        rules.append(_context(len(lookups.Lookup), [], buildCoverage(dashes, ids), [zeros]))
        lookups.Lookup.append(buildLookup(buildSinglePos(dict.fromkeys(dashes, value), ids)))

    register_feature(font, "GPOS", "calt", buildLookup(rules))
    register_feature(font, "GPOS", "case", position("«»‹›–—-()[]{}", "H"))
    changes.finish()
    font["OS/2"].usMaxContext = maxCtxFont(font)
