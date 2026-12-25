"""Composable polar geometry specifications and full-path style rules."""

from collections.abc import Mapping
from numbers import Integral

import pandas as pd

from .chart import _BOX_FIELDS, aes
from .core import names, number, statistic
from .rules import Rule, color

_STYLE = {
    "show": True,
    "fill": None,
    "color": "white",
    "linewidth": 0.35,
    "linetype": "solid",
    "alpha": 0.85,
    "width": 0.8,
    "height": None,
}
_SHAPE = {"curvature": 0.65, "bend": 0.55, "tip": 0.5}
_POINT = {
    "point_color": None,
    "point_fill": None,
    "point_alpha": None,
    "point_stroke": None,
    "shape": "circle",
}
_ZERO = {
    "zero_line": None,
    "zero_color": "#B3B3B3",
    "zero_alpha": 1.0,
    "zero_linewidth": 0.4,
    "zero_linetype": "dashed",
}
_LINES = ("blank", "solid", "dashed", "dotted", "dotdash", "longdash", "twodash")
_ALIASES = {
    "col": "color",
    "colour": "color",
    "fil": "fill",
    "length": "value",
    "point_colour": "point_color",
    "zero_colour": "zero_color",
    "zero_align": "align_zero",
}
_PAINT = ("fill", "color", "point_fill", "point_color")


def _style_fields(kind):
    fields = _STYLE.copy()
    if kind == "flower":
        fields.update(_SHAPE, width=1.0)
    if kind in ("polarlollipop", "polarboxplot"):
        fields.update(size=1.6, color="#283142")
    if kind == "polarlollipop":
        fields.update(_POINT)
    if kind == "polarboxplot":
        fields.update(coef=1.5, outliers=True)
    else:
        fields["stat"] = None
    if kind in ("flower", "polarbar", "polarlollipop"):
        fields["value"] = None
    return fields


def _check_stat(v):
    if v != "identity" and statistic(v)[1] is None:
        raise ValueError("Use a statistic such as 'mean', 'n' or 'identity'")


def _validate(kind, style):
    for k, v in style.items():
        if v is None and (k in ("fill", "height", "value", "zero_line") or k.startswith("point_")):
            continue
        if k in ("align_zero", "show", "allow_overlap", "outliers", "zero_line") and not isinstance(
            v, bool
        ):
            raise TypeError(f"{k} must be True or False")
        if (
            k in ("bend", "tip", "alpha", "point_alpha", "zero_alpha")
            and not 0 <= number(v, k) <= 1
        ):
            raise ValueError(f"{k} must be between 0 and 1")
        if k in ("width", "curvature") and not 0 < number(v, k) <= 1:
            raise ValueError(f"{k} must be in (0, 1]")
        if k in ("linewidth", "coef", "point_stroke", "zero_linewidth") and number(v, k) < 0:
            raise ValueError(f"{k} must be nonnegative")
        if k in ("size", "height") and number(v, k) <= 0:
            raise ValueError(f"{k} must be positive")
        if k == "value" and number(v, k) < 0 and kind != "flower":
            raise ValueError(f"{kind} requires a nonnegative value for outward marks")
        if k == "base_radius":
            if v is None and kind == "polarstackbar":
                continue
            base = number(v, k)
            if -1 < base < 0:
                raise ValueError("base_radius cannot be strictly between -1 and 0")
            if kind == "polarlollipop" and base > -1:
                raise ValueError("geom_polarlollipop requires base_radius <= -1 for outer stems")
            if (kind == "polarstackbar" and base <= 0) or (kind == "polarboxplot" and base == 0):
                raise ValueError(f"geom_{kind} needs a positive base_radius for an inner circle")
        if k in _PAINT or k == "zero_color":
            try:
                style[k] = color(v, keep_alpha=True)
            except (TypeError, ValueError) as e:
                raise ValueError(
                    f"Invalid {k} colour {v!r}. Use colour names, hex codes or map a numeric column"
                ) from e
        if k in ("linetype", "zero_linetype"):
            if isinstance(v, Integral) and not isinstance(v, bool) and 0 <= v < len(_LINES):
                style[k] = _LINES[v]
            elif v not in _LINES:
                raise ValueError(f"Unknown {k} {v!r}")
        if k == "shape" and v not in ("circle", "square", "diamond", "triangle"):
            raise ValueError("shape must be circle, square, diamond or triangle")
        if k == "stat":
            if kind == "polarboxplot":
                if v not in ("boxplot", "identity"):
                    raise ValueError("geom_polarboxplot stat must be 'boxplot' or 'identity'")
            elif v is not None:
                _check_stat(v)
        if k == "origin" and (not isinstance(v, str) or v != "rim"):
            raise ValueError("Petals grow from the sector arc. Use origin='rim'")
    return style


def _style_stats(mapping, stats):
    if not isinstance(stats, Mapping):
        raise TypeError("style_stat must map aesthetic names to statistics")
    result = {}
    for arg, stat in stats.items():
        field = _ALIASES.get(arg, arg)
        if (
            field in result
            or field not in mapping
            or field in {"hierarchy", "metrics", "polar_value", "polar_stack", *_BOX_FIELDS}
        ):
            raise ValueError(f"style_stat needs a unique mapped style field, got {arg!r}")
        _check_stat(stat)
        result[field] = stat
    return result


def _layer(kind, mapping, options):
    if mapping is not None and not isinstance(mapping, Mapping):
        raise TypeError("Use aes(value=...) to select columns for the layer")
    mapping = aes(**({} if mapping is None else mapping))
    if "length" in mapping and kind == "polarlollipop":
        if "polar_value" in mapping:
            raise ValueError("Supply only one of value and length")
        mapping["polar_value"] = mapping.pop("length")
    defaults = _style_fields(kind)
    styles = defaults.keys() - {"value", "stat"}
    allowed = {"polar_value", "hierarchy", *styles}
    if kind == "flower":
        defaults.update(levels="all", origin="rim", allow_overlap=False)
    else:
        defaults.update(_ZERO)
        if kind == "polarstackbar":
            defaults.update(base_radius=None, stack_fills=None)
            allowed.update(("polar_stack", "metrics"))
            if "metrics" in mapping and ("polar_stack" in mapping or "polar_value" in mapping):
                raise ValueError("Choose wide aes(metrics=...) or long aes(stack=..., value=...)")
        else:
            defaults.update(base_radius=-1, align_zero=True)
        if kind == "polarboxplot":
            defaults.update(stat="boxplot")
            allowed.update(_BOX_FIELDS)
    if mapping.keys() - allowed:
        raise ValueError(f"Unsupported geom_{kind} mappings: {sorted(mapping.keys() - allowed)}")
    defaults.update(ylim=None, ymin=None, ymax=None, df=None, style_stat={})
    supplied, manual = {}, {}
    for arg, v in options.items():
        if arg == "length" and kind != "polarlollipop":
            raise TypeError("Only geom_polarlollipop supports length as an alias for value")
        key = _ALIASES.get(arg, arg)
        if key in supplied or key in manual or key not in defaults:
            raise TypeError(f"Invalid or duplicate geom_{kind} option {arg!r}")
        if (key in styles or key == "value") and isinstance(v, (list, Mapping)):
            if not v:
                raise ValueError(f"{key} needs a nonempty list or path mapping")
            manual[key] = v
        else:
            supplied[key] = v
    defaults.update(supplied)
    df = defaults["df"]
    if "hierarchy" in mapping and df is None:
        raise ValueError("Local aes(hierarchy=...) requires a layer df")
    if df is not None:
        if not isinstance(df, pd.DataFrame):
            raise TypeError("df must be a pandas DataFrame")
        if df.empty:
            raise ValueError("df must contain observations")
        names(df.columns, "df column names")
    if kind == "polarboxplot":
        five = mapping.keys() & set(_BOX_FIELDS)
        if defaults["stat"] == "identity":
            if "polar_value" in mapping or len(five) != len(_BOX_FIELDS):
                raise ValueError(
                    "stat='identity' requires only ymin, lower, middle, upper and ymax for box values"
                )
        elif five:
            raise ValueError("Use stat='identity' for mapped boxplot five-number summaries")
    defaults["style_stat"] = _style_stats(mapping, defaults["style_stat"])
    _validate(kind, defaults)
    defaults["_manual"] = manual
    return Rule("overlay", (mapping, defaults), kind)


def geom_flower(mapping=None, *, df=None, allow_overlap=False, **options):
    """Grow outward petals from the sector rims at one or more levels.

    Map aes(value="score") for the mean by path. Other choices include a
    radar statistic, callable or stat="identity" for one row per path.
    Use df to select a separate DataFrame. Match names from the root out
    or supply the local column names in aes(hierarchy=[...]).
    Without a mapping the chart's first metric supplies the measurements
    on the original rows. Otherwise the fallback is row counts.

    levels="all" selects every depth. Restrict it with a depth or a list.
    With allow_overlap=False a parent contributes only the free arc and
    rows ending there. True includes the whole sector and all descendants.
    This switch applies to the whole layer. The base follows the outer arc
    (origin="rim"). width=1 uses that entire arc. Two cubic Bezier curves
    meet at a single tip. curvature=0.65 controls the bow, bend=0.55 the
    radial bend location, and tip=0.5 the angular position of the apex.
    height defaults to 0.9. Petal length is measured from the lower scale
    bound. Use ylim=(low, high) or ymin and ymax to set the scale.

    Map shape controls and show, fill, color, linewidth, linetype, alpha,
    width or height to columns in aes. Use style_stat={"bend": "median"}
    to override the numeric mean or categorical mode. Set fixed styles and
    value directly, by list or by path dictionary. See geom_polarbar and
    flower_manual for path controls.
    """
    return _layer("flower", mapping, dict(options, df=df, allow_overlap=allow_overlap))


def geom_polarbar(mapping=None, *, df=None, base_radius=-1, **options):
    """Draw outward bars at the centre, an inner circle or the outer rim.

    base_radius=0 starts at the centre. A positive value must be below
    inner_radius and sets the inner circle. Inner bars summarise each
    root. base_radius=-1 starts at the outer rim, -1.2 leaves a 0.2 gap.
    Values strictly between -1 and 0 are invalid. Add two layers for two
    positions. Outer bars group rows at their terminal paths.
    align_zero=True (alias zero_align) aligns outer groups at the deepest
    ring. False follows each branch's end. zero_line defaults to True
    outside when aligned or lifted, otherwise False. Explicitly enable
    or disable it with True or False. The scale must include zero to
    draw it. Set zero_color="#B3B3B3", zero_alpha=1, zero_linewidth=0.4,
    zero_linetype="dashed" to customise its appearance.

    Use aes(value="score") for a column, or value for a fixed scalar,
    list or path dictionary. stat defaults to the mean of observations.
    A radar statistic, callable or "identity" (one row per path) works.
    Without a measurement, count rows. The chart's first metric is the
    default on its own rows. df supplies separate data, matched using
    consecutive hierarchy columns from the root. Use aes(hierarchy=[...])
    to rename them. Missing paths are omitted. An unknown path or a path
    without an exposed terminal arc on an outer layer raises an error.
    The original chart determines the sector angles.

    width=0.8 is a fraction of the arc. height is in radius units,
    defaulting to 0.55 outside and inner_radius - base_radius inside.
    Use ylim or ymin/ymax for data limits. Bars and their lower bound
    must be nonnegative. Set width, height, show, fill, color, linewidth,
    linetype or alpha to a scalar, a list in displayed path order before
    hiding marks, or a dictionary such as {"North/N1": 0.4}. Alternatively
    map columns in aes. Numeric columns use the mean, text or booleans
    use the mode. style_stat={"width": "max"} changes a mapped statistic.
    Numeric colours form a light-to-dark blue gradient. Text colours use
    names, "none", "transparent" or hex codes, including #RRGGBBAA.
    alpha multiplies the opacity already in the colour. Path overrides
    such as polarbar_manual(path="North", fill="red") take precedence.
    """
    return _layer("polarbar", mapping, dict(options, df=df, base_radius=base_radius))


def geom_polarstackbar(mapping=None, *, df=None, base_radius=None, **options):
    """Stack nonnegative segments outward from an inner circle per root.

    aes(stack="shift") counts each shift within each root. Add value="score"
    for the mean per shift. With wide data use aes(metrics=["am", "pm"])
    for one segment per column. Change the statistic with stat="sum" or
    use stat="identity" for one row per root and segment. stack_fills maps
    segment names to colours. Limits begin at zero and must contain all
    cumulative totals. Use 0 < base_radius < inner_radius. The default is
    one quarter of inner_radius. df can hold a separate table per root.
    Mapped styles and lists apply once per root. See geom_polarbar for
    df matching, style_stat, zero_line, limits and path controls.
    """
    return _layer("polarstackbar", mapping, dict(options, df=df, base_radius=base_radius))


def geom_polarlollipop(mapping=None, *, df=None, base_radius=-1, **options):
    """Draw outward stems and dots at terminal paths of the sunburst.

    base_radius must be <= -1. Map aes(length="score", size="volume") or
    supply value (alias length) and size as scalars, lists or dictionaries.
    stat controls stem values. A single observation is unchanged by the
    default mean. Use stat="identity" to reject repeated observations.
    Values and the lower bound must be nonnegative.

    color, linewidth, linetype and alpha control the stem. size sets dot
    diameter in mm (1.6 by default). Set shape to "circle", "square",
    "diamond" or "triangle". point_fill, point_color, point_stroke and
    point_alpha independently override fill, outline colour, stroke width
    and opacity for dots. Map these in aes or set them directly. Choose
    style_stat={"size": "max"} to use a different aggregation per style.
    See geom_polarbar for df, align_zero, zero_line and scales.
    """
    return _layer("polarlollipop", mapping, dict(options, df=df, base_radius=base_radius))


def geom_polarboxplot(mapping=None, *, df=None, base_radius=-1, stat="boxplot", **options):
    """Draw boxes inside the first ring or outside terminal sectors.

    Set base_radius to a positive inner circle or <= -1 for outer boxes.
    stat="boxplot" computes quartiles from raw aes(value="score") or
    first-metric observations. A single observation yields a collapsed box.
    Whiskers end within coef (default 1.5) times the IQR from each quartile.
    Use outliers=False to omit outliers from both the plot and automatic
    limits. size sets outlier diameter in mm. With stat="identity" map
    aes(ymin="lo", lower="q1", middle="median", upper="q3", ymax="hi").
    Supply one ordered summary per path. The mapped endpoints are whiskers,
    while ymin and ymax outside aes control the numeric scale.
    See geom_polarbar for separate df, align_zero, zero_line and style_stat.
    """
    return _layer("polarboxplot", mapping, dict(options, df=df, base_radius=base_radius, stat=stat))


def _manual(kind, kwargs):
    fields = _style_fields(kind)
    groups = {}
    for key, v in kwargs.items():
        field = key.rstrip("0123456789")
        if field == "length" and kind != "polarlollipop":
            raise ValueError("Only polarlollipop_manual supports length as an alias for value")
        item = groups.setdefault(key[len(field) :], {})
        field = _ALIASES.get(field, field)
        if v is None or field in item or field not in fields and field != "path":
            raise ValueError(f"Invalid or duplicate {kind} attribute {key!r}")
        item[field] = v
    if not groups:
        raise ValueError(f"Supply a style to {kind}_manual")
    updates = {}
    for suffix, item in groups.items():
        path = names(item.pop("path")) if "path" in item else ()
        if not item or (suffix and not path):
            raise ValueError("Each numbered suffix needs a path and style")
        updates.setdefault(path, {}).update(_validate(kind, item))
    return Rule("overlay_style", updates, kind)


def flower_manual(**kwargs):
    """Adjust the last flower layer globally or by exact root-to-node path.

    Use path="A", fill="red" or path1=("A", "B"), show1=False, path2="C",
    value2=2, curvature2=0.9. Omit path for global changes. See geom_flower.
    """
    return _manual("flower", kwargs)


flower_fill_manual = flower_color_manual = flower_shape_manual = flower_manual


def algorithm_flower_manual(fun):
    """Set a petal statistic taking x and optional path, root, metric and data."""
    if not callable(fun):
        raise TypeError("fun must be callable")
    return flower_manual(stat=fun)


def scale_flower_manual(values):
    """Set finite petal values by root name, e.g. {"A": 1, "B": 4}.

    Unspecified roots keep their current statistic. Use flower_manual with
    a complete path and value for deeper petals.
    """
    if not isinstance(values, Mapping) or not values:
        raise ValueError("Supply a nonempty mapping of root names to finite numbers")
    fields = {}
    for i, (root, value) in enumerate(values.items(), 1):
        if not isinstance(root, str) or not root.strip():
            raise ValueError("Use nonempty root names in scale_flower_manual")
        fields[f"path{i}"] = root
        fields[f"value{i}"] = number(value, f"value for root {root!r}")
    return flower_manual(**fields)


def polarbar_manual(**kwargs):
    """Adjust the last polarbar layer globally or by path. See flower_manual."""
    return _manual("polarbar", kwargs)


def polarstackbar_manual(**kwargs):
    """Adjust stack styles or stat globally or by path. See flower_manual."""
    return _manual("polarstackbar", kwargs)


def polarlollipop_manual(**kwargs):
    """Adjust stems, point_fill, point_color, point_stroke, point_alpha, shape, size, stat or length by path."""
    return _manual("polarlollipop", kwargs)


def polarboxplot_manual(**kwargs):
    """Adjust boxplot styles, coef, outliers or size globally or by path."""
    return _manual("polarboxplot", kwargs)
