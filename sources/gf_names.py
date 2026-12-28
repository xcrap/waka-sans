"""Publish menu names and design axes for the Waka Sans family."""

from fontTools.ttLib import newTable


def _variable_names(font):
    names = font["name"]
    optical = next(axis for axis in font["fvar"].axes if axis.axisTag == "opsz")
    # Distinct variation PostScript prefixes keep the two faces separate
    # in applications generating names for arbitrary axis coordinates.
    prefix = names.getDebugName(6).split("-", 1)[0]
    if font["OS/2"].fsSelection & 1:
        prefix += "Italic"
    for record in names.names:
        if record.nameID == 25:
            record.string = prefix
        elif record.nameID == optical.axisNameID:
            record.string = "Optical Size"

    stat = font["STAT"].table
    axes = stat.DesignAxisRecord.Axis
    old_tags = [axis.AxisTag for axis in axes]
    # Grade is appended after the upstream STAT table is built. Keep ital
    # last in menu order without changing fvar or variation support indices.
    axes.sort(key=lambda axis: axis.AxisTag == "ital")
    positions = {}
    for index, axis in enumerate(axes):
        axis.AxisOrdering = index
        positions[axis.AxisTag] = index

    values = []
    for value in stat.AxisValueArray.AxisValue:
        tag = old_tags[value.AxisIndex]
        # These endpoints are valid coordinates but are not named stops
        # in Google's axis registry. Both remain accessible via the sliders.
        if (tag, value.Value) in (("opsz", 40), ("wght", 1000)):
            continue
        value.AxisIndex = positions[tag]
        values.append(value)
    stat.AxisValueArray.AxisValue = sorted(values, key=lambda value: value.AxisIndex)
    stat.AxisValueCount = len(values)
    names.removeUnusedNames(font)


def prepare_names(font):
    """Finalize the variable font or an individually named static instance."""
    names = font["name"]
    # Only non-RIBBI static styles need a separate typographic name pair.
    if (names.getDebugName(16) == names.getDebugName(1)
            and names.getDebugName(17) == names.getDebugName(2)):
        names.removeNames(nameID=16)
        names.removeNames(nameID=17)
    font["OS/2"].fsSelection |= 1 << 8  # Weight, width and slope naming
    if "meta" not in font:
        font["meta"] = newTable("meta")
    font["meta"].data.update(dlng="Latn", slng="Latn")
    if "fvar" in font:
        _variable_names(font)
