"""TrueType contour, component and alignment cleanup for the Waka Sans VFs."""

from array import array
from copy import copy
from functools import cache
from itertools import product

import pathops
from fontTools.ttLib.tables._g_l_y_f import (
    OVERLAP_COMPOUND,
    GlyphCoordinates,
    flagOverlapSimple,
)
from fontTools.ttLib.tables.TupleVariation import TupleVariation


def _reverse_contours(glyph, variations):
    """Keep the start of each contour, including the two quote counters."""
    order = []
    start = 0
    for end in glyph.endPtsOfContours:
        order.append(start)
        order.extend(range(end, start, -1))
        start = end + 1
    glyph.coordinates = GlyphCoordinates([glyph.coordinates[i] for i in order])
    glyph.flags = array("B", (glyph.flags[i] for i in order))
    for var in variations:
        var.coordinates = [var.coordinates[i] for i in order] + var.coordinates[-4:]


def _flatten(glyf, variations, name):
    """Expand Waka's translated components and retain each variation support."""
    glyph = glyf[name]
    parts, indices, nested = [], [], []
    for i, parent in enumerate(glyph.components):
        child = glyf[parent.glyphName]
        if not child.isComposite():
            parts.append(parent)
            indices.append(i)
            continue
        nested.append((len(parts), parent.glyphName))
        for component in child.components:
            if (glyf[component.glyphName].isComposite()
                    or any(hasattr(c, "transform") or not hasattr(c, "x")
                           for c in (parent, component))):
                raise ValueError(f"{name} requires more than one level of translation")
            # Keep the outer flags. Some numerators use the superior's metrics,
            # which must never become the advance of the whole fraction.
            leaf = copy(parent)
            leaf.glyphName = component.glyphName
            leaf.x += component.x
            leaf.y += component.y
            parts.append(leaf)
            indices.append(i)
    if not nested:
        return
    # A parent translation moves all of its children. Each child also has
    # its own motion, but only the parent's four phantom points apply. Load
    # gvar before changing the component count used during lazy decoding.
    for var in variations[name]:
        var.coordinates = [var.coordinates[i] for i in indices] + var.coordinates[-4:]
    glyph.components = parts
    for start, child_name in nested:
        for var in variations[child_name]:
            offsets = var.coordinates[:-4]
            if any(d and d != (0, 0) for d in offsets):
                points = [(0, 0)] * (len(parts) + 4)
                points[start:start + len(offsets)] = offsets
                variations[name].append(TupleVariation(var.axes, points))


def _align_terminals(font):
    glyf = font["glyf"]
    variations = font["gvar"].variations
    italic = bool(font["post"].italicAngle)
    # Only actual terminals and extrema in the default drawing. Points near
    # the baseline inside curves (e.g. the bowl of d) are not alignments.
    apex = 9 if italic else 8
    fixes = {
        "questiondown": ((15, 16), -1, 0),
        "uni21E7": ((0, 9), -1, 0),
        "estimated": ((apex - 1, apex, apex + 1), 699, 700),
    }
    if italic:
        fixes.update({
            "quoteright": ((0, 3), 699, 700),
            "quotedblright": ((0, 3, 4, 7), 699, 700),
            "uni20BA": ((4, 5), 702, 700),
            "uni2076": ((10, 11), 702, 700),
        })
    else:
        fixes.update({
            "uni030B": ((1, 2, 5, 6), 698, 700),
            "hungarumlaut": ((1, 2, 5, 6), 698, 700),
            "circumflex": ((2,), 698, 700),
        })
        for name in ("Iogonek", "Iogonek.ss01"):
            # The ogonek's attachment is on the baseline at every weight.
            glyf[name].components[1].y = 0
            for var in variations[name]:
                if var.coordinates[1] is not None:
                    var.coordinates[1] = (var.coordinates[1][0], 0)

    for name, (indices, before, after) in fixes.items():
        coords = glyf[name].coordinates
        for i in indices:
            x, y = coords[i]
            if y != before:
                raise ValueError(f"Unexpected {name} drawing at point {i}: y={y}")
            coords[i] = x, after
        # Fade the small correction to zero at both weight and size extremes.
        # The cross terms avoid applying it twice at the corners. Keep GRAD
        # independent, and leave the original sparse variation data intact.
        for weight, size in product((-1, 0, 1), repeat=2):
            support = {tag: (min(v, 0), v, max(v, 0))
                       for tag, v in (("wght", weight), ("opsz", size)) if v}
            if not support:
                continue
            delta = after - before if weight and size else before - after
            points = [(0, 0)] * (len(coords) + 4)
            for i in indices:
                points[i] = (0, delta)
            variations[name].append(TupleVariation(support, points))


def _set_overlap_flags(font):
    """Check each glyph's masters and the full weight/size/grade corner grid."""
    glyf = font["glyf"]
    variations = font["gvar"].variations
    axes = [a.axisTag for a in font["fvar"].axes]
    grid = list(product((0, -1, 1), repeat=len(axes)))

    @cache
    def glyph_set(location):
        return font.getGlyphSet(location=dict(zip(axes, location)), normalized=True)

    def overlaps(name, location):
        glyphs = glyph_set(location)
        path = pathops.Path()
        glyphs[name].draw(path.getPen(glyphs))
        # A counter is empty under both fill rules. Double-covered ink
        # disappears under even-odd fill and needs the TrueType overlap bit.
        ink = pathops.simplify(path).area
        path.fillType = pathops.FillType.EVEN_ODD
        return pathops.simplify(path).area != ink

    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if not glyph.numberOfContours:
            continue
        locations = dict.fromkeys(grid)
        sources = [name]
        if glyph.isComposite():
            sources.extend(c.glyphName for c in glyph.components)
        for source in sources:
            for var in variations[source]:
                peak = tuple(var.axes[tag][1] if tag in var.axes else 0 for tag in axes)
                locations[peak] = None
        has_overlap = any(overlaps(name, loc) for loc in locations)
        if glyph.isComposite():
            component = glyph.components[0]
            component.flags &= ~OVERLAP_COMPOUND
            if has_overlap:
                component.flags |= OVERLAP_COMPOUND
        else:
            glyph.flags[0] &= ~flagOverlapSimple
            if has_overlap:
                glyph.flags[0] |= flagOverlapSimple


def prepare_outlines(font):
    """Run once after the default letterforms and grade axis are in place."""
    glyf = font["glyf"]
    variations = font["gvar"].variations
    for name in ("quotedblleft.ss08", "quotedblright.ss08"):
        _reverse_contours(glyf[name], variations[name])
    _align_terminals(font)
    for name in font.getGlyphOrder():
        if glyf[name].isComposite():
            _flatten(glyf, variations, name)
    _set_overlap_flags(font)
