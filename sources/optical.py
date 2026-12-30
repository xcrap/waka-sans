"""Small-size strokes and display details on Waka Sans's original master grid."""

from math import radians, tan

from fontTools.misc.roundTools import otRound
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.models import VariationModel


def _adjust(font, names, edits, strengths, *, upright=False):
    """Add local point movements without rebuilding the source or its metrics."""
    model = VariationModel([font.normalizeLocation({"wght": w, "opsz": s})
                            for w, s in strengths])
    slope = 0 if upright else tan(radians(-font["post"].italicAngle))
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
    def text(regular, bold=1):
        return {(w, s): amount if s <= 14 else 0
                for w, amount in ((100, 0), (400, regular), (700, bold), (1000, 1))
                for s in (9, 14, 24, 40)}

    # Move the underside of the bar up slightly.
    # Trim the lower terminal and ease the curves on either side of it.
    bar, tip = (16, 35) if italic else (15, 33)
    _adjust(font, ("e", "ecaron"), {
        bar - 1: (0, 1), bar: (0, 3), bar + 1: (0, 3),
        tip - 1: (-7, -8), tip: (-10, -15), tip + 1: (-5, -15), tip + 2: (-5, -6),
    }, text(0))

    # Leave Regular alone and keep opening these forms as their strokes
    # thicken past Bold. The accents inherit the base except for italic š.
    heavy = text(0, .75)

    # Share the extra white in the e between the bar and the inside arch.
    # Keep the aperture below the bar, the outer curve and the advance fixed.
    eye = text(0, .45)
    arch = [(0, -7), (4, -7), (3, 3)]
    if italic:
        arch.append((2, 9))
    arch.extend([(0, 13), (0, 13), (0, 13), (0, 9), (0, 3)])
    _adjust(font, ("e", "ecaron"), dict(enumerate(arch, bar + 2)), eye)

    # The degree circle stays round in both slopes. Expand just its inner
    # contour, including the horizontal and vertical tangent handles.
    circle = [(0, -13), (5, -13), (14, -6), (14, 0), (14, 6), (5, 13)]
    circle += [(-x, -y) for x, y in circle]
    _adjust(font, ("degree",), dict(enumerate(circle, 16)), heavy, upright=True)

    # Both percent counters are copies, with a different point order in
    # the italic. Open them mostly across the narrow horizontal dimension.
    half = ([(0, -6), (4, -6), (9, -4), (11, 0), (11, 1), (11, 4), (5, 6)]
            if italic else [(0, -6), (4, -6), (9, -4), (11, -2), (11, 0),
                            (11, 2), (9, 4), (4, 6)])
    ring = half + [(-x, -y) for x, y in half]
    counters = (36, 50) if italic else (20, 52)
    _adjust(font, ("percent",), {start + i: shift for start in counters
                                  for i, shift in enumerate(ring)}, eye)

    # Share the extra space between the terminal and the top of the bowl.
    # Deepen the enclosed counter too, preserving its upper right join.
    _adjust(font, ("a",), {
        6: (0, -4), 7: (0, -8), 8: (0, -8), 9: (0, -8),
        10: (0, -3), 11: (0, 5), 12: (0, 8), 13: (0, 8), 14: (0, 8),
        15: (-3, 12), 16: (-5, 17), 17: (2, 17), 18: (2, 9), 19: (0, 3),
        34: (0, -8), 35: (0, -8), 36: (0, -6), 37: (0, -3),
        43: (-3, 0), 44: (-4, -1), 45: (-4, -3), 46: (-4, -6),
        47: (-2, -8), **({} if italic else {48: (0, -8)}),
    }, heavy)

    # Ease the spine back slightly and shorten both terminals. Retain the
    # bowl extrema and horizontal tangents on the inside of each curve.
    _adjust(font, ("s", "scaron"), {
        2: (0, -4), 3: (1, -9), 4: (1, -16), 5: (-5, -16),
        6: (-4, -12), 7: (-2, -8), 8: (0, -6), 9: (0, -6), 10: (0, -6),
        11: (0, -4), 15: (0, 2), 16: (0, 4), 17: (0, 4),
        18: (0, 4), 19: (0, 3), 20: (0, 1),
        28: (-1, 8), 29: (-2, 16), 30: (5, 16), 31: (4, 12),
        32: (0, 7), 33: (0, 7), 34: (0, 7), 35: (0, 4),
        38: (0, -2), 39: (0, -4), 40: (0, -4), 41: (0, -4), 42: (0, -2),
    }, heavy)

    # Separate the euro bars without crowding the outer curves.
    _adjust(font, ("Euro",), {
        0: (0, -4), 1: (0, -13), 2: (0, -13), 3: (0, -4),
        4: (0, 13), 5: (0, 4), 6: (0, 4), 7: (0, 13),
    }, heavy)

    # Open the notch under the flag of 5 and the mouth of its lower bowl.
    # Tabular and stable forms use the same outline via components.
    _adjust(font, ("five",), {
        3: (0, -5), 4: (0, -11), 5: (-3, -11), 6: (-2, -6),
        18: (0, 2), 19: (-2, 5), 20: (1, 5),
        23: (0, 14), 24: (2, 14), 25: (0, -7), 26: (0, -8),
        27: (0, -9), 28: (0, -9), 29: (0, -9), 30: (0, -6), 31: (0, -2),
    }, heavy)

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
