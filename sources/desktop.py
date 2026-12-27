"""Make named variable styles match the individual desktop fonts."""

from fontTools.varLib import instancer


def prepare_desktop(font, optical_size):
    """Rebase the finished variable font before making any instances."""
    axes = {a.axisTag: a for a in font["fvar"].axes}
    optical = axes["opsz"]
    # Core Text adds another Regular or Italic when no named instance
    # matches the axis defaults. Move the origin, not just fvar.defaultValue:
    # avar, outlines, advances, and positioning all use normalized coordinates.
    instancer.instantiateVariableFont(
        font, {"opsz": (optical.minValue, optical_size, optical.maxValue)}, inplace=True
    )
    fvar = font["fvar"]
    defaults = {a.axisTag: a.defaultValue for a in fvar.axes}
    names = font["name"]
    # Core Text appends the style to the Macintosh full name. Keep the
    # Windows full name intact, including its Regular or Italic suffix.
    names.setName(names.getDebugName(1), 4, 1, 0, 0)
    prefix = names.getDebugName(6).split("-", 1)[0]
    for instance in fvar.instances:
        if instance.coordinates == defaults:
            instance.subfamilyNameID = 2
            instance.postscriptNameID = 6
        else:
            style = names.getDebugName(instance.subfamilyNameID)
            instance.postscriptNameID = names.addName(prefix + "-" + style.replace(" ", ""))

    # Omit the default size from style labels synthesized from STAT.
    stat = font["STAT"].table
    for value in stat.AxisValueArray.AxisValue:
        if (value.Format == 1 and value.Value == optical_size
                and stat.DesignAxisRecord.Axis[value.AxisIndex].AxisTag == "opsz"):
            value.Flags |= 0x02  # ELIDABLE_AXIS_VALUE_NAME
