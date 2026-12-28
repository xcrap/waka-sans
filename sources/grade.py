"""A width-preserving grade derived from the family's own stroke drawings."""

from math import radians, tan

from fontTools.misc.roundTools import otRound
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._f_v_a_r import Axis
from fontTools.ttLib.tables.TupleVariation import TupleVariation

if __package__:
    from .symbols import CMAP as UI_SYMBOLS
else:
    from symbols import CMAP as UI_SYMBOLS


def _axis(font):
    """Expose GRAD to desktop and web engines without duplicating named cuts."""
    axis = Axis()
    axis.axisTag = "GRAD"
    axis.minValue, axis.defaultValue, axis.maxValue = -100, 0, 100
    axis.axisNameID = font["name"].addName("Grade")
    font["fvar"].axes.append(axis)
    for instance in font["fvar"].instances:
        instance.coordinates["GRAD"] = 0
    font["avar"].segments["GRAD"] = {-1.0: -1.0, 0.0: 0.0, 1.0: 1.0}

    stat = font["STAT"].table
    record = ot.AxisRecord()
    record.AxisTag = axis.axisTag
    record.AxisNameID = axis.axisNameID
    record.AxisOrdering = stat.DesignAxisCount
    record.MoreBytes = []
    neutral = ot.AxisValue()
    neutral.AxisIndex = stat.DesignAxisCount
    neutral.Format = 1
    neutral.Flags = 2  # Elide the default from style names.
    neutral.Value = 0
    neutral.ValueNameID = font["name"].addName("Normal")
    stat.DesignAxisRecord.Axis.append(record)
    stat.DesignAxisCount += 1
    stat.AxisValueArray.AxisValue.append(neutral)
    stat.AxisValueCount += 1

    # Older regions describe advances, positioning and line metrics. No
    # variation along the new axis in ANY of those tables, including kerning.
    for tag in ("HVAR", "MVAR", "GDEF"):
        regions = font[tag].table.VarStore.VarRegionList
        regions.RegionAxisCount += 1
        for region in regions.Region:
            neutral = ot.VarRegionAxis()
            neutral.StartCoord = neutral.PeakCoord = neutral.EndCoord = 0.0
            region.VarRegionAxis.append(neutral)


def _stroke_deltas(base, target, slope, amount):
    """Keep weight's stroke changes, compensating for its change in footprint.

    Work perpendicular to the baseline in the upright design space. Constrain
    wide shapes at both edges. A narrow stem like I needs to grow on both
    sides of its center, so gradually release that constraint on narrow ink.
    """
    def span(coords):
        xs = [x - y * slope for x, y in coords]
        return (min(xs) + max(xs)) / 2, max(xs) - min(xs)

    origin, width = span(base)
    center, other = span(target)
    blend = max(0, min(1, (width - 110) / 260))
    scale = 1 + blend * (width / max(1, other) - 1)
    result = []
    for (x, y), (tx, ty) in zip(base, target):
        adjusted = origin + (tx - slope * ty - center) * scale + slope * ty
        result.append((otRound((adjusted - x) * amount), otRound((ty - y) * amount)))
    return result


def add_grade(font):
    """Add outline-only variations after all other axes and layout are final."""
    slope = tan(radians(-font["post"].italicAngle))
    grid = {(o, w): font.getGlyphSet(location={"opsz": o, "wght": w}, normalized=True)
            for o in (0, -1, 1) for w in (0, -1, 1)}
    glyf = font["glyf"]
    upright = set(UI_SYMBOLS.values())
    for name in font.getGlyphOrder():
        # Composites inherit the grade of each component, retaining the
        # original mark origins, tabular offsets and fractional advances.
        if glyf[name].numberOfContours <= 0 or name == ".notdef":
            continue
        coords = {key: gs[name]._getGlyphInstance().coordinates for key, gs in grid.items()}
        for direction, amount in ((-1, .30), (1, .23)):
            # Local weight slopes on each side of Regular. Fade the outward
            # change at Thin and Ultra, keeping hairlines and counters open.
            extreme = (min(0, direction), direction, max(0, direction))
            default = None
            for optical in (0, -1, 1):
                delta = _stroke_deltas(coords[optical, 0], coords[optical, direction],
                                       0 if name in upright else slope, amount)
                if name == "uni20B9" and direction < 0:
                    # In Thin, the rupee stem overlaps the upper bar by
                    # just one unit. Move its tip with the underside of
                    # that bar when lightening, preserving the join.
                    for tip in (10, 11):
                        dx, dy = delta[tip]
                        rise = delta[32][1] - dy
                        delta[tip] = (dx + otRound(slope * rise), dy + rise)
                if optical == 0:
                    default = delta
                axes = {"GRAD": extreme}
                if optical:
                    axes["opsz"] = (min(0, optical), optical, max(0, optical))
                for factor in (1, -.8):
                    points = [(otRound(factor * x), otRound(factor * y)) for x, y in delta]
                    if optical:
                        points = [(x - otRound(factor * u), y - otRound(factor * v))
                                  for (x, y), (u, v) in zip(points, default)]
                    if not any(x or y for x, y in points):
                        continue
                    support = dict(axes, wght=extreme) if factor < 0 else axes
                    # Zero motion for all four phantom points, especially
                    # the two used by static instancers to infer width.
                    var = TupleVariation(support, points + [(0, 0)] * 4)
                    font["gvar"].variations[name].append(var)
    _axis(font)
