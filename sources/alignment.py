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
    """Apply one single-positioning lookup to the marked glyph only."""
    chain = ot.ChainContextPos()
    chain.Format = 3
    chain.BacktrackCoverage = before  # Nearest glyph first.
    chain.BacktrackGlyphCount = len(before)
    chain.InputCoverage = [mark]
    chain.InputGlyphCount = 1
    chain.LookAheadCoverage = after
    chain.LookAheadGlyphCount = len(after)
    record = ot.PosLookupRecord()
    record.SequenceIndex = 0
    record.LookupListIndex = lookup_index
    chain.PosLookupRecord = [record]
    chain.PosCount = 1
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

    operators = "+−×÷=≠±<>≤≥"
    lookups = font["GPOS"].table.LookupList
    index = len(lookups.Lookup)
    lookups.Lookup.append(position(":" + operators, "zero"))
    digits = coverage("0123456789")
    space = coverage(" \u00a0")
    signs = coverage(operators)
    # A clock or ratio requires adjacent digits. A binary expression can
    # have a space on either or both sides of the operator.
    rules = [_context(index, [digits], coverage(":"), [digits])]
    for left in ([digits], [space, digits]):
        for right in ([digits], [space, digits]):
            rules.append(_context(index, left, signs, right))
    register_feature(font, "GPOS", "calt", buildLookup(rules))
    register_feature(font, "GPOS", "case", position("«»‹›–—-", "H"))
    changes.finish()
    font["OS/2"].usMaxContext = maxCtxFont(font)
