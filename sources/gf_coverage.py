"""Extend Waka's Latin forms and give isolated combining marks a visible base."""

from math import cos, radians, sin, tan
from unicodedata import normalize

from fontTools.misc.roundTools import otRound
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import otTables as ot

if __package__:
    from .characters import _add_drawings, _points, _polygon
    from .spacing import Adjustments, bounds, masters, variable_anchor, varied
    from .symbols import _quarter
else:
    from characters import _add_drawings, _points, _polygon
    from spacing import Adjustments, bounds, masters, variable_anchor, varied
    from symbols import _quarter


ACCENTED = "ǍǎǓǔǦǧȞȟǨǩǮǯǾǿŜŝ"
CMAP = {ord(c): f"uni{ord(c):04X}" for c in ACCENTED + "ǤǥŦŧƷʒſ◌\u2028\u2029"}
# The Hawaiian ʻokina shares Waka's turned opening quote.
CMAP[0x02BB] = "quoteleft"


def _compound(base, mark, x, y):
    # Both components may belong to the same batch of new drawings.
    pen = TTGlyphPen({base, mark})
    pen.addComponent(base, (1, 0, 0, 1, 0, 0))
    pen.addComponent(mark, (1, 0, 0, 1, x, y))
    return pen.glyph()


def _long_s(gs):
    """Keep the original f head and the left half of its cross stroke."""
    f = _points(gs, "f")
    # Follow the slant of the stem on both sides of the short bar.
    slope = (f[1][0] - f[0][0]) / f[1][1]
    bar = [(f[0][0] + slope * f[i][1], f[i][1]) for i in (13, 14)]
    pen = TTGlyphPen(gs)
    pen.moveTo(f[0])
    for point in [bar[0], f[13], f[14], bar[1], f[1]]:
        pen.lineTo(point)
    pen.qCurveTo(*f[2:6])
    for point in f[6:9]:
        pen.lineTo(point)
    pen.qCurveTo(*f[9:12])
    pen.lineTo(f[12])
    pen.closePath()
    return pen.glyph(), otRound(gs["f"].width), 0


def _ezh(gs, slope, lower):
    """Join a Z shoulder to the lower bowl of the proportional three."""
    three = _points(gs, "three")
    top = _points(gs, "z")[4][1] if lower else 700
    bottom = _points(gs, "g")[0][1] if lower else three[0][1]
    # The italic bowl has two extra control points. Work without the slant
    # while adjusting the proportions, then restore it about the midline.
    extra = 2 if slope else 0
    plain = [(x - slope * y, y) for x, y in three]
    p = plain[extra:]
    stroke = p[25][1] - p[14][1]
    join = bottom + .53 * (top - bottom) + .28 * (stroke - 60)
    tip = p[15][0] - 45
    shoulder = min(p[25][0] - 7, tip + 1.65 * stroke)
    rise = top - (700 - p[22][1]) - join
    inner = top - (700 - p[19][1])
    corner = tip + (p[22][0] - shoulder) * (inner - join) / rise

    def point(x, y):
        return x + slope * (y + .5 * (700 - top)), y

    def bowl(index, inside=False):
        x, y = plain[index]
        # Preserve the stroke at the two horizontal extrema of the bowl.
        start = p[8][1] if inside else three[0][1]
        end = p[14][1] if inside else p[25][1]
        low = bottom + start - three[0][1]
        high = join - stroke if inside else join
        return point(x, low + (y - start) * (high - low) / (end - start))

    pen = TTGlyphPen(gs)
    pen.moveTo(bowl(0))
    first = 5 if slope else 4
    pen.qCurveTo(*(bowl(i) for i in range(1, first + 1)))
    # Keep the open end flat through the weight interpolation.
    pen.lineTo(point(plain[first + 1][0], bowl(first)[1]))
    for a, b in ((first + 2, first + 4), (first + 5, 11 + extra), (12 + extra, 14 + extra)):
        pen.qCurveTo(*(bowl(i, True) for i in range(a, b + 1)))
    for x, y in ((tip, join - stroke), (tip, join), (corner, inner),
                 (p[19][0] - 30, inner), (p[20][0] - 30, top),
                 (p[21][0], top), (p[22][0], join + rise),
                 (shoulder, join), (p[25][0], join)):
        pen.lineTo(point(x, y))
    pen.qCurveTo(*(bowl(i + extra) for i in (26, 27, 28)))
    pen.qCurveTo(*(bowl(i + extra) for i in (29, 30, 31)), bowl(0))
    pen.closePath()
    return pen.glyph(), otRound(gs["three"].width), 0


def _barred(gs, slope, draws):
    """Use separate strokes so ŧ inherits the final t and its grade."""
    g, G, t, T = [_points(gs, n) for n in "gGtT"]
    stem = T[7][0] - T[0][0]
    weight = T[3][1] - T[2][1]
    G_end = G[32 if slope else 30][0]
    g_end = g[34][0] - slope * g[34][1]
    for char, base, left, right, y, extension, extra in (
        # Clear the spur where G's bowl and vertical meet, even in Thin.
        ("Ǥ", "G", G_end - stem, G_end, 207 - .36 * weight, 94, 90),
        ("ǥ", "g", g_end - stem, g_end, g[23][1], 88, 85),
        ("Ŧ", "T", T[0][0], T[7][0], 350, 130, 0),
        ("ŧ", "t", t[5][0] - slope * t[5][1] + 22, t[14][0] - slope * t[14][1] + 22,
         (t[5][1] + t[18][1]) / 2, 72, 0),
    ):
        height = weight * (.64 if char == "ŧ" else .85)
        width = otRound(right - left + 2 * extension)
        pen = TTGlyphPen(gs)
        _polygon(pen, [(0, 0), (slope * height, height),
                       (width + slope * height, height), (width, 0)])
        name = CMAP[ord(char)]
        bar = name + ".bar"
        draws[bar] = (pen.glyph(), width, 0)
        dy = y - height / 2
        glyph = _compound(base, bar, left - extension + slope * dy, dy)
        draws[name] = (glyph, otRound(gs[base].width) + extra, 0)


def _circle(gs, slope):
    height = _points(gs, "z")[4][1]
    advance = max(otRound(gs["o"].width), height + 66)
    _, bottom, _, top = bounds(gs, "period")
    dot = min(40, 9 + (top - bottom) * .17)
    radius = height / 2 - dot
    pen = TTGlyphPen(gs)
    for angle in range(0, 360, 30):
        dy = radius * sin(radians(angle))
        x = advance / 2 + radius * cos(radians(angle)) + slope * dy
        y = height / 2 + dy
        pen.moveTo((x + dot, y))
        for dx, dy in ((dot, 0), (0, -dot), (-dot, 0), (0, dot)):
            _quarter(pen, x, y, dx, dy)
        pen.closePath()
    return pen.glyph(), advance, 0


def _anchor_coordinates(anchor, instancer):
    return (varied(anchor.XCoordinate, getattr(anchor, "XDeviceTable", None), instancer),
            varied(anchor.YCoordinate, getattr(anchor, "YDeviceTable", None), instancer))


def add_coverage(font):
    """Complete the Latin auxiliary sets and attach marks to the dotted circle."""
    slope = tan(radians(-font["post"].italicAngle))
    changes = Adjustments(font)
    cmap = {**font.getBestCmap(), **CMAP}
    lookups = font["GPOS"].table.LookupList.Lookup
    sub = next(l for l in lookups if l.LookupType == 4).SubTable[0]
    marks = dict(zip(sub.MarkCoverage.glyphs, sub.MarkArray.MarkRecord))
    bases = dict(zip(sub.BaseCoverage.glyphs, sub.BaseArray.BaseRecord))
    drawings, circle = [], []
    for gs, instancer in masters(font, changes):
        draw = {"uni017F": _long_s(gs), "uni01B7": _ezh(gs, slope, False),
                "uni0292": _ezh(gs, slope, True), "uni25CC": _circle(gs, slope)}
        _barred(gs, slope, draw)
        for char in ACCENTED:
            letter, accent = normalize("NFD", char)
            base, mark = cmap[ord(letter)], cmap[ord(accent)]
            if letter.isupper() or letter in "hk":
                mark += ".case"
            attach = marks[mark]
            mx, my = _anchor_coordinates(attach.MarkAnchor, instancer)
            record = bases.get(base)
            anchor = record.BaseAnchor[attach.Class] if record else None
            width = draw[base][1] if base in draw else otRound(gs[base].width)
            if anchor:
                x, y = _anchor_coordinates(anchor, instancer)
            else:
                y = 700 if letter.isupper() else _points(gs, "z")[4][1]
                x = width / 2 + slope * y / 2
            draw[CMAP[ord(char)]] = _compound(base, mark, x - mx, y - my), width, 0
        for name in ("uni2028", "uni2029"):
            draw[name] = TTGlyphPen(gs).glyph(), 0, 0
        drawings.append(draw)
        half = _points(gs, "z")[4][1] / 2
        center = draw["uni25CC"][1] / 2
        circle.append(((otRound(center + slope * half), 2 * half),
                       (otRound(center - slope * half), 0),
                       (otRound(center + (.5 - slope) * half), otRound(.13 * half))))

    _add_drawings(font, changes.model, drawings)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(CMAP)
    record = ot.BaseRecord()
    record.BaseAnchor = [None] * sub.ClassCount
    for mark, points in zip(("uni0307", "uni0327", "uni0328"), zip(*circle)):
        record.BaseAnchor[marks[mark].Class] = variable_anchor(changes, points)
    sub.BaseCoverage.glyphs.append("uni25CC")
    sub.BaseArray.BaseRecord.append(record)
    sub.BaseArray.BaseCount += 1
    changes.finish()
