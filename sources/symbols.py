"""Keyboard and interface signs, drawn on the Waka Sans arrow grid."""

from math import cos, radians, sin, sqrt

from fontTools.misc.roundTools import otRound
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.roundingPen import RoundingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

if __package__:
    from .characters import _add_drawings, _points, _polygon
    from .spacing import design_space
else:
    from characters import _add_drawings, _points, _polygon
    from spacing import design_space


SYMBOLS = "⌘⌥⇧⌃↵⏎⇥⌫⌦⎋✓✕★☆"
CMAP = {ord(c): f"uni{ord(c):04X}" for c in SYMBOLS}


def _quarter(pen, x, y, dx, dy, clockwise=True):
    """Quarter circle starting at (x + dx, y + dy)."""
    k = sqrt(2) - 1
    u, v = (dy, -dx) if clockwise else (-dy, dx)
    pen.qCurveTo((x + dx + k * u, y + dy + k * v),
                 (x + u + k * dx, y + v + k * dy), (x + u, y + v))


def _command(pen, stroke):
    # The four outer lobes join in one contour. Draw their flat-sided
    # counters separately so there are no crossing strokes to wind or erase.
    radius = 121 + stroke * .23
    centre = 366 - radius
    inner = radius - stroke
    hole = centre - radius
    join = centre - inner
    turns = [(1, 0), (0, -1), (-1, 0), (0, 1)]
    pen.moveTo((hole, join))
    for a, b in turns:
        arm = TransformPen(pen, (a, b, -b, a, 0, 0))
        arm.lineTo((hole, centre))
        for dx, dy in ((-radius, 0), (0, radius), (radius, 0)):
            _quarter(arm, centre, centre, dx, dy)
        arm.lineTo((join, hole))
        arm.lineTo((join, -hole))
    pen.closePath()
    for a, b in turns:
        eye = TransformPen(ReverseContourPen(pen), (a, b, -b, a, 0, 0))
        eye.moveTo((join, join))
        eye.lineTo((join, centre))
        for dx, dy in ((-inner, 0), (0, inner), (inner, 0)):
            _quarter(eye, centre, centre, dx, dy)
        eye.closePath()
    _polygon(pen, [(-hole, hole), (-hole, -hole), (hole, -hole), (hole, hole)])


def _option(pen, stroke):
    top, side = 314, 387
    # The descending stroke is at a slope of two to one.
    corner = (sqrt(5) - 1) * stroke / 2
    _polygon(pen, [(-side, top), (-157 + corner, top),
                   (157 + corner - stroke / 2, stroke - top),
                   (side, stroke - top), (side, -top), (157 - corner, -top),
                   (-157 - corner + stroke / 2, top - stroke), (-side, top - stroke)])
    _polygon(pen, [(62, top), (side, top), (side, top - stroke), (62, top - stroke)])


def _shift(pen, stroke):
    half, top, shoulder, stem = 405, 354, -43, 195
    cut = stroke * .19
    _polygon(pen, [(-stem, -343), (-stem, shoulder), (-half, shoulder),
                   (-half, shoulder + cut), (-cut, top), (cut, top),
                   (half, shoulder + cut), (half, shoulder), (stem, shoulder), (stem, -343)])
    inside = stem - stroke
    y = shoulder + stroke
    apex = top + cut - stroke * sqrt(2)
    reach = apex - y
    _polygon(pen, [(-inside, stroke - 343), (inside, stroke - 343), (inside, y),
                   (reach, y), (0, apex), (-reach, y), (-inside, y)])


def _control(pen, stroke):
    half, top = 336, 339
    cut = .32 * stroke
    side = stroke / sqrt(2)
    y = top + cut - half
    _polygon(pen, [(-half, y), (-cut, top), (cut, top), (half, y),
                   (half - side, y - side), (0, top + cut - 2 * side),
                   (side - half, y - side)])


def _enter(pen, stroke):
    # The down-and-left arrow has a solid head and a square elbow.
    side, y, wing = 368, -69, 216
    back = wing - side
    _polygon(pen, [(-side, y), (back, y + wing), (back, y + stroke / 2),
                   (side - stroke, y + stroke / 2), (side - stroke, 338), (side, 338),
                   (side, y - stroke / 2), (back, y - stroke / 2), (back, y - wing)])


def _return(pen, stroke):
    # A longer, open arrowhead and curved hook distinguish Return from ↵.
    side, y, wing, top = 385, -81, 249, 325
    inner = 77
    outer = inner + stroke
    x = side - outer
    cut = stroke * .32
    bevel = stroke / sqrt(2)
    neck = -side - cut + (sqrt(2) + .5) * stroke
    back = -side + wing
    pen.moveTo((-side, y - cut))
    pen.lineTo((-side, y + cut))
    pen.lineTo((back, y + wing + cut))
    pen.lineTo((back + bevel, y + wing + cut - bevel))
    pen.lineTo((neck, y + stroke / 2))
    pen.lineTo((x, y + stroke / 2))
    # Inner elbow, then the short horizontal cap.
    bottom = y + stroke / 2 + inner
    _quarter(pen, x, bottom, 0, -inner, clockwise=False)
    pen.lineTo((x + inner, top - outer))
    _quarter(pen, x, top - outer, inner, 0, clockwise=False)
    pen.lineTo((26, top - stroke))
    pen.lineTo((26, top))
    pen.lineTo((x, top))
    _quarter(pen, x, top - outer, 0, outer)
    pen.lineTo((side, bottom))
    _quarter(pen, x, bottom, outer, 0)
    pen.lineTo((neck, y - stroke / 2))
    pen.lineTo((back + bevel, y - wing - cut + bevel))
    pen.lineTo((back, y - wing - cut))
    pen.closePath()


def _tab(pen, stroke):
    tip, wing, side = 318 - stroke, 228, 398
    back = tip - wing
    _polygon(pen, [(-side, stroke / 2), (back, stroke / 2), (back, wing), (tip, 0),
                   (back, -wing), (back, -stroke / 2), (-side, -stroke / 2)])
    _polygon(pen, [(side - stroke, 306), (side, 306), (side, -306), (side - stroke, -306)])


def _cross(pen, stroke, extent):
    # A single contour, including at the join of the two diagonals.
    b = stroke / sqrt(2)
    a = extent - b
    _polygon(pen, [(-extent, a), (-a, extent), (0, b), (a, extent), (extent, a), (b, 0),
                   (extent, -a), (a, -extent), (0, -b), (-a, -extent), (-extent, -a), (-b, 0)])


def _delete(pen, stroke):
    side, top = 444, 315
    radius = 59 + stroke
    x, y = side - radius, top - radius
    for inset, outline in ((0, pen), (stroke, ReverseContourPen(pen))):
        tip = -side + 1.28 * inset
        back = -185 + .48 * inset
        r = radius - inset
        outline.moveTo((tip, 0))
        outline.lineTo((back, top - inset))
        outline.lineTo((x, top - inset))
        _quarter(outline, x, y, 0, r)
        outline.lineTo((side - inset, -y))
        _quarter(outline, x, -y, r, 0)
        outline.lineTo((back, inset - top))
        outline.closePath()
    _cross(TransformPen(pen, (1, 0, 0, 1, 95, 0)), stroke, 156)


def _escape(pen, stroke):
    # A three-quarter ring interrupted by a north-west arrow.
    radius = 362
    inner = radius - stroke
    pen.moveTo((0, radius))
    for dx, dy in ((0, radius), (radius, 0), (0, -radius)):
        _quarter(pen, 0, 0, dx, dy)
    pen.lineTo((-inner, 0))
    for dx, dy in ((-inner, 0), (0, -inner), (inner, 0)):
        _quarter(pen, 0, 0, dx, dy, clockwise=False)
    pen.closePath()
    tip, cut = 332, stroke * .48
    join = tip - stroke - stroke / sqrt(2)
    half = stroke / (2 * sqrt(2))
    _polygon(pen, [(-tip, tip - cut), (cut - tip, tip), (-74, tip), (-74, tip - stroke),
                   (-join, tip - stroke), (half + 18, half - 18), (18 - half, -half - 18),
                   (stroke - tip, join), (stroke - tip, 74), (-tip, 74)])


def _check(pen, stroke):
    # Offset a 45° descending arm and a 5:4 rising arm along their normals,
    # then clip the bottom join to match the tips of the original arrows.
    half = stroke / 2
    d, k = half / sqrt(2), half / sqrt(41)
    x, y = -114, -236
    offset = (2 * d - half * sqrt(41) / 4) / 2.25
    rise = 2 * d - offset
    cut = stroke * .22
    _polygon(pen, [(-309 - d, -41 - d), (-309 + d, -41 + d), (x + offset, y + rise),
                   (302 - 5 * k, 284 + 4 * k), (302 + 5 * k, 284 - 4 * k),
                   (x - offset + .8 * cut, y - rise + cut),
                   (x - offset - cut, y - rise + cut)])


def _star(pen, stroke, hollow):
    # Flatten the points very slightly, increasing the valley radius with
    # weight so the solid star gains ink as well. Keep both advances equal.
    radius = 381 + stroke * .35
    valley = radius * (.39 + .00082 * stroke)
    height = 361 - radius
    points = []
    for i in range(10):
        angle = radians(i * 36)
        r = valley if i % 2 else radius
        points.append((r * sin(angle), r * cos(angle)))
    outer = []
    for i, (x, y) in enumerate(points):
        if i % 2:
            outer.append((x, y + height))
        else:
            for j in (i - 1, i + 1):
                u, v = points[j]
                outer.append((x + (u - x) * stroke / 1800, y + (v - y) * stroke / 1800 + height))
    _polygon(pen, outer)
    if hollow:
        # Insetting a star by scaling around its centre requires converting
        # the desired edge thickness to a fraction of the edge's apothem.
        x, y = points[1]
        scale = 1 - stroke * sqrt(x * x + (radius - y)**2) / (radius * x)
        _polygon(pen, [(x * scale, y * scale + height) for x, y in reversed(points)])


def _draw_master(gs, loc, italic):
    # Like the source arrows, shortcuts stay upright in the italic. Offset
    # their bearings to clear the preceding letter's sloping ascender.
    arrow = _points(gs, "arrowright")
    display = loc.get("opsz", 0)
    stroke = arrow[1][1] - arrow[0][1] + 8 - 10 * display
    # Enclosed shapes need lighter strokes to preserve their small counters.
    fine = stroke * .59 + 11 - 4 * display
    centre = otRound((arrow[1][1] + arrow[0][1]) / 2)
    margin = otRound(65 - 22 * display)
    left = margin + (38 if italic else 0)
    right = margin + (14 if italic else 0)
    drawings = {}
    for char, draw, *args in (
        ("⌘", _command, fine), ("⌥", _option, stroke), ("⇧", _shift, fine),
        ("⌃", _control, stroke), ("↵", _enter, stroke), ("⏎", _return, stroke * .84),
        ("⇥", _tab, stroke), ("⌫", _delete, fine), ("⌦", _delete, fine),
        ("⎋", _escape, fine), ("✓", _check, stroke), ("✕", _cross, stroke, 281 + stroke * .22),
        ("★", _star, fine, False), ("☆", _star, fine, True),
    ):
        pen = TTGlyphPen(gs)
        # Round before reflecting so both delete symbols are exact mirrors.
        target = (RoundingPen(TransformPen(ReverseContourPen(pen), (-1, 0, 0, 1, 0, 0)))
                  if char == "⌦" else pen)
        draw(target, *args)
        glyph = pen.glyph()
        glyph.recalcBounds(None)
        glyph.coordinates.translate((left - glyph.xMin, centre))
        advance = glyph.xMax - glyph.xMin + left + right
        drawings[CMAP[ord(char)]] = glyph, advance, 0
    return drawings


def add_symbols(font):
    model = design_space(font)
    italic = bool(font["post"].italicAngle)
    drawings = [_draw_master(font.getGlyphSet(location=loc, normalized=True), loc, italic)
                for loc in model.origLocations]
    _add_drawings(font, model, drawings)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap.update(CMAP)
