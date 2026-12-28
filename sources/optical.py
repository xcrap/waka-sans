"""Small-size strokes and display details on Waka Sans's original master grid."""

from math import radians, tan

from fontTools.misc.roundTools import otRound
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.models import VariationModel


def _adjust(font, names, edits, strengths):
    """Add local point movements without rebuilding the source or its metrics."""
    model = VariationModel([font.normalizeLocation({"wght": w, "opsz": s})
                            for w, s in strengths])
    slope = tan(radians(-font["post"].italicAngle))
    glyf = font["glyf"]
    for name in names:
        glyph = glyf[name]
        # Most accented forms inherit their base automatically. Italic ě and
        # ģ have their own outlines, while its capital tilde is a composite.
        if glyph.isComposite():
            continue
        coords = glyph.coordinates
        draws = []
        for amount in strengths.values():
            shifts = GlyphCoordinates.zeros(len(coords) + 4)
            for i, (dx, dy) in edits.items():
                shifts[i] = otRound((dx + slope * dy) * amount), otRound(dy * amount)
            draws.append(shifts)
        default, *deltas = model.getDeltas(draws)
        variations = font["gvar"].variations[name]
        if any(x or y for x, y in default):
            # Sparse source tuples infer their missing deltas from the original
            # coordinates. Expand those before moving any default points.
            original, controls = glyf._getCoordinatesAndControls(name, font["hmtx"].metrics)
            for variation in variations:
                variation.calcInferredDeltas(original, controls.endPts)
            coords += GlyphCoordinates(default[:-4])
            glyph.recalcBounds(glyf)
        variations.extend(TupleVariation(region, list(delta))
                          for region, delta in zip(model.supports[1:], deltas)
                          if any(x or y for x, y in delta))


def prepare_optical(font):
    """Run after promoting single-storey g and before rebasing the optical origin."""
    italic = bool(font["post"].italicAngle)

    # Reach full strength at Bold, then keep the opening through Ultra. Fade
    # these text details from 14 to 24, leaving the display master intact.
    def text(regular):
        return {(w, s): amount if s <= 14 else 0
                for w, amount in ((100, 0), (400, regular), (700, 1), (1000, 1))
                for s in (9, 14, 24, 40)}

    # Move the underside of the bar up slightly, leaving the eye intact.
    # Trim the lower terminal and ease the curves on either side of it.
    bar, tip = (16, 35) if italic else (15, 33)
    _adjust(font, ("e", "ecaron"), {
        bar - 1: (0, 1), bar: (0, 3), bar + 1: (0, 3),
        tip - 1: (-7, -8), tip: (-10, -15), tip + 1: (-5, -15), tip + 2: (-5, -6),
    }, text(0))

    # Deepen the wave without thinning it. The italic starts its contour
    # eight points later, at the left extremity of the stroke.
    wave = (-4, -4, 7, 18, 18, 18, 7, -4, -4, 7, 18,
            18, 18, 7, -4, -4, -4, 7, 18, 18, 7, -4)
    if italic:
        wave = wave[8:] + wave[:8]
    _adjust(font, ("tildecomb", "tildecomb.case", "tilde"),
            {i: (0, dy) for i, dy in enumerate(wave)}, text(.5))

    # Lower the terminal and soften the inside return on heavy display g.
    # Keep the bottom of the descender and the bowl in place.
    _adjust(font, ("g", "uni0123"), {
        4: (1, -6), 5: (3, -14), 6: (-4, -14), 7: (-2, -12),
        8: (0, -6), 9: (0, -6), 10: (0, -6), 11: (0, -6), 12: (0, -2),
    }, {(w, s): int(w == 1000 and s == 40)
        for w in (400, 1000) for s in (9, 24, 40)})
