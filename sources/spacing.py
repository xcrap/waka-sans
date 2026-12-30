"""Build spacing and attachment data from the actual Waka Sans outlines."""

from math import ceil, floor, hypot, radians, sqrt, tan
from unicodedata import category, name as unicode_name, normalize

from fontTools.misc.roundTools import otRound
from fontTools.otlLib.builder import buildLookup, buildPairPosGlyphsSubtable, buildValue
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegion
from fontTools.varLib.models import VariationModel, supportScalar
from fontTools.varLib.varStore import VarStoreInstancer


def design_space(font):
    """Use the source's normalized master coordinates, including its Light master."""
    regions = font["HVAR"].table.VarStore.VarRegionList.Region
    locations = [{}]
    for region in regions:
        support = region.get_support(font["fvar"].axes)
        peak = {axis: triple[1] for axis, triple in support.items()}
        if peak not in locations:
            locations.append(peak)
    return VariationModel(locations)


def bounds(glyphs, name):
    pen = BoundsPen(glyphs)
    glyphs[name].draw(pen)
    return pen.bounds


def tabular_metrics(font):
    """Use upright zero as the width reference in both styles.

    Copy variation supports and deltas, since HVAR indices are local to
    each file. Both styles share the same normalized design coordinates.
    """
    hvar = font["HVAR"].table
    index = hvar.AdvWidthMap.mapping["zero"]
    data = hvar.VarStore.VarData[index >> 16]
    regions = hvar.VarStore.VarRegionList.Region
    changes = [
        (regions[i].get_support(font["fvar"].axes), delta)
        for i, delta in zip(data.VarRegionIndex, data.Item[index & 0xFFFF]) if delta
    ]
    return font["hmtx"]["zero"][0], changes


def tabular_deltas(font, mapping, metrics):
    """Match the HVAR width in gvar and recenter each digit at every master.

    Static TrueType instances get their advances from the phantom points.
    A width in HVAR alone leaves the static files at the default width.
    """
    # After rebasing the optical origin, the extrema of italic 1 and 7
    # move nonlinearly between Regular and Ultra. Sample the intermediate
    # SemiBold cut too, for every optical master, before centering.
    base_model = design_space(font)
    locations = base_model.origLocations
    middle = font.normalizeLocation({"wght": 600})["wght"]
    model = VariationModel(locations + [dict(loc, wght=middle)
                                        for loc in locations if not loc.get("wght")])
    sets = [font.getGlyphSet(location=loc, normalized=True) for loc in model.origLocations]
    width, changes = metrics
    widths = [otRound(width + sum(dw * supportScalar(loc, axes) for axes, dw in changes))
              for loc in model.origLocations]
    hvar = font["HVAR"].table
    store = hvar.VarStore
    regions = store.VarRegionList.Region
    tags = [axis.axisTag for axis in font["fvar"].axes]
    indices = [regions.index(buildVarRegion(axes, tags)) for axes, _ in changes]
    index = len(store.VarData) << 16
    store.VarData.append(buildVarData(indices, [[dw for _, dw in changes]]))
    store.VarDataCount = len(store.VarData)
    for digit, twin in mapping.items():
        hvar.AdvWidthMap.mapping[twin] = index
        offsets = []
        for gs, advance in zip(sets, widths):
            left, _, right, _ = bounds(gs, digit)
            offsets.append(otRound((advance - left - right) / 2))
        shifts = model.getDeltas(offsets, round=otRound)
        font["glyf"][twin].components[0].x = shifts[0]
        font["hmtx"][twin] = (width, font["glyf"][digit].xMin + shifts[0])
        font["gvar"].variations[twin] = [
            TupleVariation(axes, [(dx, 0), (0, 0), (0, 0), (0, 0), (0, 0)])
            for axes, dx in zip(model.supports[1:], shifts[1:]) if dx
        ] + [
            TupleVariation(axes, [(0, 0), (0, 0), (dw, 0), (0, 0), (0, 0)])
            for axes, dw in changes
        ]


class Adjustments:
    """Share identical kerning and anchor deltas in one GDEF variation block."""

    def __init__(self, font, model=None):
        self.model = model if model is not None else design_space(font)
        self.store = font["GDEF"].table.VarStore
        self.axes = [axis.axisTag for axis in font["fvar"].axes]
        self.rows = {}

    def encode(self, values):
        default, *deltas = self.model.getDeltas(values, round=otRound)
        if not any(deltas):
            return default, None
        index = self.rows.setdefault(tuple(deltas), len(self.rows))
        return default, buildVarDevTable((len(self.store.VarData) << 16) | index)

    def finish(self):
        regions = self.store.VarRegionList
        indices = []
        for support in self.model.supports[1:]:
            region = buildVarRegion(support, self.axes)
            if region not in regions.Region:
                regions.Region.append(region)
            indices.append(regions.Region.index(region))
        regions.RegionCount = len(regions.Region)
        self.store.VarData.append(buildVarData(indices, self.rows))
        self.store.VarDataCount = len(self.store.VarData)


def masters(font, changes):
    for loc in changes.model.origLocations:
        yield (font.getGlyphSet(location=loc, normalized=True),
               VarStoreInstancer(changes.store, font["fvar"].axes, loc))


def varied(value, device, instancer):
    if device is None:
        return value
    return value + instancer[(device.StartSize << 16) | device.EndSize]


def variable_anchor(changes, coords):
    anchor = ot.Anchor()
    xs, ys = zip(*coords)
    anchor.XCoordinate, anchor.XDeviceTable = changes.encode(xs)
    anchor.YCoordinate, anchor.YDeviceTable = changes.encode(ys)
    anchor.Format = 3 if anchor.XDeviceTable or anchor.YDeviceTable else 1
    return anchor


def repair_marks(font, changes):
    """Attach marks to missing bases and stack the next mark above the first."""
    lookups = font["GPOS"].table.LookupList.Lookup
    base = next(lookup for lookup in lookups if lookup.LookupType == 4).SubTable[0]
    above = "uni0307"
    classes = {name: record.Class for name, record in
               zip(base.MarkCoverage.glyphs, base.MarkArray.MarkRecord)}
    mark_class = classes[above]
    stack = next(sub for lookup in lookups if lookup.LookupType == 6
                 for sub in lookup.SubTable if above in sub.Mark1Coverage.glyphs)
    grid = list(masters(font, changes))
    slope = tan(radians(-font["post"].italicAngle))
    glyph_order = font.getReverseGlyphMap()
    bases = dict(zip(base.BaseCoverage.glyphs, base.BaseArray.BaseRecord))
    latin = {g: normalize("NFD", chr(c))[0] for c, g in font.getBestCmap().items()
             if chr(c).isalpha() and "LATIN" in unicode_name(chr(c), "")}

    def top(name, existing):
        coords = []
        for gs, instancer in grid:
            xmin, ymin, xmax, ymax = bounds(gs, name)
            if existing is None:
                # The attachment sits on the letter's slanted center line.
                x = (xmin + xmax + slope * (ymax - ymin)) / 2
                y = ymax
            else:
                x = varied(existing.XCoordinate, getattr(existing, 'XDeviceTable', None), instancer)
                y = varied(existing.YCoordinate, getattr(existing, 'YDeviceTable', None), instancer)
                if ymax > y + 24:
                    x += slope * (ymax - y)
                    y = ymax
            coords.append((otRound(x), otRound(y)))
        return variable_anchor(changes, coords)

    # O/o with an ogonek can also be followed by a macron. The shaper may
    # compose the macron first, so cover the accented bases too. An ogonek
    # attaches at the foot of the bowl, not at its widest point. The source
    # anchors are missing in roman O and float clear of the lighter bowls.
    ogoneks = {}
    for letter in ("O", "o"):
        coords = [(otRound(InkProfile(gs, letter).right[0]), 0) for gs, _ in grid]
        ogoneks[letter] = variable_anchor(changes, coords)
    for name, letter in sorted(latin.items()):
        if name not in bases:
            record = bases[name] = ot.BaseRecord()
            record.BaseAnchor = [None] * base.ClassCount
            font["GDEF"].table.GlyphClassDef.classDefs.setdefault(name, 1)
        record = bases[name]
        old = record.BaseAnchor[mark_class]
        if old is None or font["glyf"][name].yMax > old.YCoordinate + 24:
            record.BaseAnchor[mark_class] = top(name, old)
        if letter in ogoneks:
            record.BaseAnchor[classes["uni0328"]] = ogoneks[letter]
        # Ḑ and Ḩ have no precomposed glyphs. Keep existing cedilla anchors
        # (notably the italic ones) and center missing ones at the baseline.
        if letter in ("D", "H") and record.BaseAnchor[classes["uni0327"]] is None:
            coords = []
            for gs, _ in grid:
                left, bottom, right, top_y = bounds(gs, letter)
                coords.append((otRound((left + right - slope * (top_y - bottom)) / 2), 0))
            record.BaseAnchor[classes["uni0327"]] = variable_anchor(changes, coords)
    base.BaseCoverage.glyphs = sorted(bases, key=glyph_order.get)
    base.BaseArray.BaseRecord = [bases[n] for n in base.BaseCoverage.glyphs]
    base.BaseArray.BaseCount = len(bases)

    # Decomposed sequences may have no precomposed first accent.
    marks = dict(zip(stack.Mark2Coverage.glyphs, stack.Mark2Array.Mark2Record))
    for name in stack.Mark1Coverage.glyphs:
        if name not in marks:
            record = marks[name] = ot.Mark2Record()
            record.Mark2Anchor = [top(name, None)]
    stack.Mark2Coverage.glyphs = sorted(marks, key=glyph_order.get)
    stack.Mark2Array.Mark2Record = [marks[n] for n in stack.Mark2Coverage.glyphs]
    stack.Mark2Array.Mark2Count = len(marks)


class InkProfile(BasePen):
    """Left and right edges in thin horizontal bands, including accents."""

    BAND = 4
    ROWS_PER_BAND = 16

    def __init__(self, glyphs, name):
        super().__init__(glyphs)
        self.left = {}
        self.right = {}
        glyphs[name].draw(self)
        self.xmin = min(self.left.values())
        self.xmax = max(self.right.values())
        # Enclose every 16 rows by their outermost edges. Two bands with
        # enough clearance cannot hide a closer pair of individual rows.
        self.left_bands = {}
        self.right_bands = {}
        for row, left in self.left.items():
            band = row // self.ROWS_PER_BAND
            right = self.right[row]
            self.left_bands[band] = min(self.left_bands.get(band, left), left)
            self.right_bands[band] = max(self.right_bands.get(band, right), right)

    def may_touch(self, other, origin, gap):
        if origin + other.xmin - self.xmax >= gap:
            return False
        for band, end in self.right_bands.items():
            start = other.left_bands.get(band)
            if start is not None and origin + start - end < gap:
                return True
        return False

    def _moveTo(self, point):
        self.start = self.last = point

    def _lineTo(self, point):
        (x, y), (u, v) = self.last, point
        self.last = point
        if y > v:
            x, y, u, v = u, v, x, y
        slope = (u - x) / (v - y) if v != y else 0
        for row in range(floor(y / self.BAND), floor(v / self.BAND) + 1):
            a = x + max(0, row * self.BAND - y) * slope
            b = u - max(0, v - (row + 1) * self.BAND) * slope
            self.left[row] = min(self.left.get(row, a), a, b)
            self.right[row] = max(self.right.get(row, b), a, b)

    def _qCurveToOne(self, control, end):
        x, y = self.last
        cx, cy = control
        u, v = end
        # Chord error below one font unit for each quadratic segment.
        steps = max(1, ceil(sqrt(hypot(x - 2*cx + u, y - 2*cy + v) / 4)))
        for i in range(1, steps + 1):
            t = i / steps
            s = 1 - t
            self._lineTo((s*s*x + 2*s*t*cx + t*t*u, s*s*y + 2*s*t*cy + t*t*v))

    def _closePath(self):
        self._lineTo(self.start)


def position_subtables(lookup):
    """Large kerning tables can make the serializer use ExtensionPos."""
    for sub in lookup.SubTable:
        yield sub.ExtSubTable if lookup.LookupType == 9 else sub


def pair_adjustments(font, instancer):
    """Read the actual pair and class adjustments in the original kern lookup."""
    gpos = font["GPOS"].table
    feature = next(f.Feature for f in gpos.FeatureList.FeatureRecord if f.FeatureTag == "kern")
    lookup = gpos.LookupList.Lookup[feature.LookupListIndex[0]]

    def amount(value):
        if value is None:
            return 0
        return varied(value.XAdvance, getattr(value, "XAdvDevice", None), instancer)

    pairs = {}
    for sub in position_subtables(lookup):
        if sub.Format == 1:
            for first, group in zip(sub.Coverage.glyphs, sub.PairSet):
                for pair in group.PairValueRecord:
                    pairs.setdefault((first, pair.SecondGlyph), amount(pair.Value1))
        else:
            coverage = set(sub.Coverage.glyphs)
            first_classes, second_classes = sub.ClassDef1.classDefs, sub.ClassDef2.classDefs
            values = [[amount(rec.Value1) for rec in row.Class2Record] for row in sub.Class1Record]

    def kern(left, right):
        if (left, right) in pairs:
            return pairs[left, right]
        if left in coverage:
            return values[first_classes.get(left, 0)][second_classes.get(right, 0)]
        return 0

    return kern


def _accent_pairs(groups, kern, samples, index, count):
    """Fill holes at italic masters before testing the actual accented ink."""
    # At the italic text master an inherited +60 on í before tall stems
    # breaks the rhythm of Família and Bíblia. Start with the unkerned
    # spacing of the stems. The ink pass still protects the acute itself.
    for base in "bhkl":
        for right in groups[base]:
            amount = kern("iacute", right)
            if amount > 0:
                samples.setdefault(("iacute", right), [0] * count)[index] = -amount
    for left, first in groups.items():
        for right, second in groups.items():
            if len(first) == len(second) == 1:
                continue
            amount = kern(left, right)
            if amount >= 0:
                continue
            # The source has class kerning on accented pairs in its middle
            # optical master, but many of those pairs drop to zero at either
            # end. Leave every existing nonzero adjustment in place.
            for a in first:
                for b in second:
                    if not kern(a, b):
                        samples.setdefault((a, b), [0] * count)[index] = amount


def _display_gaps(groups):
    # Display headlines use up to 42 units of negative tracking. Leave a
    # little ink clearance on the affected joins only, fading to the normal
    # spacing by the middle optical master. Include their accented forms.
    targets = {
        56: "ri it re tu tf",
        54: "Az",
        49: "es od go ca as ta rm Ap ps ed ms st bs us at ns Sa",
        47: "th os",
        44: "t’",
        42: "rv rf ty ry ky",
        40: "ff",
        38: "Re to",
        37: "eg",
        32: "AI tw rw yw",
    }
    return {(a, b): gap for gap, pairs in targets.items() for left, right in pairs.split()
            for a in groups[left] for b in groups[right]}


def _grade_clearance(font, samples, locations):
    """Reserve ink room at the affected masters without varying any advances by grade."""
    # Measured at positive grade in both slopes. At Light the top of an
    # accent can cross the edge of a bar, and the descender of j can reach
    # the opening delimiter. These joins change abruptly between masters.
    italic = bool(font["post"].italicAngle)
    margins = {
        (100, 9): {"Tī": 46, "fī": 26, "Tĩ": 6, "Tï": 5},
        (100, 24): {"Tī": 16, "fī": 12, "Tĭ": 6, "fĭ": 6},
        (100, 40): {"Tī": 34, "fī": 34, "Tĭ": 12, "fĭ": 10, "Tï": 12, "fï": 8},
        (300, 9): {"(j": 6, "Tī": 16, "fī": 24, "Tî": 8, "fî": 9, "Tĩ": 4},
        (300, 24): {"(j": 12, "Tī": 18, "fī": 26, "Tî": 18},
        (300, 40): {"(j": 66, "[j": 60, "{j": 34, "[ì": 26, "{ì": 24, "í]": 30, "í}": 30,
                    "]j": 42, "_j": 54 if italic else 14, "Fí": 12 if italic else 22,
                    "Tí": 32, "fí": 22, "Tî": 32, "fî": 44,
                    "Tī": 38, "fī": 38, "Tï": 16, "fï": 14, "Tĩ": 12, "fĩ": 14},
        (400, 40): {"(j": 5, "[j": 8, "]j": 8, "_j": 8 if italic else 4,
                    "Fí": 5, "Tí": 4, "fí": 3, "Tî": 4, "fî": 4},
    }
    if italic:
        # The tips of the two acute accents cross near Medium at +100.
        margins[400, 40]["íĺ"] = 14
    cmap = font.getBestCmap()
    for (weight, size), pairs in margins.items():
        loc = font.normalizeLocation({"wght": weight, "opsz": size})
        index = next(i for i, node in enumerate(locations)
                     if all(abs(loc[k] - node.get(k, 0)) < .0001 for k in loc))
        for pair, amount in pairs.items():
            names = tuple(cmap[ord(ch)] for ch in pair)
            samples.setdefault(names, [0] * len(locations))[index] += amount


def protect_pairs(font, changes):
    """Restore missing kerning, then keep close pairs clear across the grid."""
    cmap = font.getBestCmap()
    # Include straight quotes, file separators and every dash. Resolve aliases
    # by glyph so a shared hyphen gets only one correction. A few symbols used
    # directly beside text (including the ASCII backtick) are outside Unicode P.
    punctuation = {n for c, n in cmap.items()
                   if category(chr(c)).startswith("P") or category(chr(c)) == "Sc"
                   or chr(c) in "`|ªº°™"}
    letters = {n for c, n in cmap.items()
               if (chr(c).isalpha() and "LATIN" in unicode_name(chr(c), ""))
               or chr(c).isdigit()}
    # The optional I and l forms and their accented composites have their
    # own ink profiles and are reached through GSUB, outside the cmap.
    letters.update(n for n in font.getGlyphOrder() if n.endswith(".ss01"))
    groups = {}
    for c, name in cmap.items():
        base = normalize("NFD", chr(c))[0]
        if base.isascii() and base.isalpha():
            groups.setdefault(base, []).append(name)
    groups["’"] = [cmap[ord("’")]]
    display = _display_gaps(groups)

    # Keep the redesigned W family's dedicated spacing except for the
    # three crowded joins at the left tip of lowercase w.
    glyphs = sorted(letters | punctuation)
    regular = [n for n in glyphs if not n.startswith(("W", "w"))]
    neighbors = {n: regular for n in regular}
    for n in glyphs:
        if n in punctuation:
            neighbors[n] = glyphs
        elif n.startswith(("W", "w")):
            neighbors[n] = sorted(punctuation)
    for base in "try":
        for n in groups[base]:
            neighbors[n] = regular + groups["w"]
    model = changes.model
    count = len(model.origLocations)
    samples = {}
    locations = list(model.origLocations)
    # Narrow accents can move past a crossbar between two masters. Sample
    # the intermediate instances too, without adding axes to the typeface.
    for weight in (100, 150, 200, 250, 300, 325, 350, 375, 400, 500, 600, 700, 800, 900, 1000):
        for size in (9, 14, 24, 32, 39.5, 40):
            loc = font.normalizeLocation({"wght": weight, "opsz": size})
            if not any(all(abs(loc[k] - node.get(k, 0)) < 0.0001 for k in loc)
                       for node in locations):
                locations.append(loc)

    for index, loc in enumerate(locations):
        gs = font.getGlyphSet(location=loc, normalized=True)
        instancer = VarStoreInstancer(changes.store, font["fvar"].axes, loc)
        profiles = {name: InkProfile(gs, name) for name in glyphs}
        kern = pair_adjustments(font, instancer)
        if index < count and font["post"].italicAngle:
            _accent_pairs(groups, kern, samples, index, count)
        headline = loc.get("opsz") == 1
        active = [(i, scalar) for i, scalar in enumerate(model.getMasterScalars(loc))
                  if scalar > 0.0001]
        for left, a in profiles.items():
            advance = gs[left].width
            for right in neighbors[left]:
                b = profiles[right]
                gap = 32 if right == 'g' and left in ('o', 'p', 'b') else 18
                if right in ("prime", "doubleprime") and left == "f":
                    gap = 48
                if headline:
                    gap = display.get((left, right), gap)
                origin = advance + kern(left, right)
                values = samples.get((left, right))
                if values:
                    origin += sum(values[i] * scale for i, scale in active)
                if not a.may_touch(b, origin, gap):
                    continue
                rows = a.right.keys() & b.left.keys()
                if not rows:
                    continue
                overlap = max(a.right[row] - b.left[row] for row in rows) - origin
                needed = ceil(overlap + gap - (0 if index < count else 0.1))
                if needed <= 0:
                    continue
                values = samples.setdefault((left, right), [0] * count)
                if index < count:
                    values[index] += needed
                else:
                    # Raise only the contributing corners by the shortfall.
                    for i, scale in active:
                        values[i] += needed

    _grade_clearance(font, samples, model.origLocations)
    pairs = {}
    for pair, values in samples.items():
        amount, device = changes.encode(values)
        value = {"XAdvance": amount}
        if device is not None:
            value["XAdvDevice"] = device
        pairs[pair] = (buildValue(value), None)

    table = font["GPOS"].table
    kern = next(f.Feature for f in table.FeatureList.FeatureRecord if f.FeatureTag == "kern")
    # Keep corrections in a separate lookup so the original negative
    # adjustment and its variation data are still applied exactly once.
    subtable = buildPairPosGlyphsSubtable(pairs, font.getReverseGlyphMap())
    kern.LookupListIndex.append(len(table.LookupList.Lookup))
    kern.LookupCount = len(kern.LookupListIndex)
    table.LookupList.Lookup.append(buildLookup([subtable]))
    table.LookupList.LookupCount = len(table.LookupList.Lookup)


def finish_positioning(font):
    changes = Adjustments(font)
    repair_marks(font, changes)
    protect_pairs(font, changes)
    changes.finish()
