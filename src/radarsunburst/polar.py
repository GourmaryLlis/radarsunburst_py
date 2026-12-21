"""Composable polar geometry specifications and full-path style rules."""

from collections.abc import Mapping
from numbers import Integral

from .chart import aes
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
_PLACEMENT = {"inner_in": False, "inner_out": False, "outer_out": True, "align_zero": True}
_LINES = ("blank", "solid", "dashed", "dotted", "dotdash", "longdash", "twodash")
_ALIASES = {"col": "color", "colour": "color", "fil": "fill"}


def _style_fields(kind):
    fields = _STYLE.copy()
    if kind == "flower":
        fields.update(_SHAPE, width=0.85)
    if kind in ("polarlollipop", "polarboxplot"):
        fields.update(size=1.6, color="#283142")
    if kind == "polarboxplot":
        fields.update(coef=1.5, outliers=True)
    if kind != "polarboxplot":
        fields["stat"] = None
    if kind in ("flower", "polarbar", "polarlollipop"):
        fields["value"] = None
    return fields


def _validate(style):
    for k, v in style.items():
        if k in (
            "inner_in",
            "inner_out",
            "outer_out",
            "align_zero",
            "show",
            "allow_overlap",
            "outliers",
        ) and not isinstance(v, bool):
            raise TypeError(f"{k} must be True or False")
        if k in ("bend", "tip", "alpha") and not 0 <= number(v, k) <= 1:
            raise ValueError(f"{k} must be between 0 and 1")
        if k in ("width", "curvature") and not 0 < number(v, k) <= 1:
            raise ValueError(f"{k} must be in (0, 1]")
        if k in ("linewidth", "coef") and number(v, k) < 0:
            raise ValueError(f"{k} must be nonnegative")
        if (k == "size" or (k == "height" and v is not None)) and number(v, k) <= 0:
            raise ValueError(f"{k} must be positive")
        if k == "value" and v is not None:
            number(v, k)
        if k in ("fill", "color") and not (k == "fill" and v is None):
            try:
                style[k] = color(v, keep_alpha=True)
            except (TypeError, ValueError) as e:
                raise ValueError(f"Invalid {k} colour {v!r}") from e
        if k == "linetype":
            if isinstance(v, Integral) and not isinstance(v, bool) and 0 <= v < len(_LINES):
                style[k] = _LINES[v]
            elif v not in _LINES:
                raise ValueError(f"Unknown linetype {v!r}")
        if k == "stat" and v is not None and statistic(v)[1] is None:
            raise ValueError("Select a numeric stat for an overlay, e.g. 'mean' or 'n'")
        if k == "origin" and v not in ("center", "rim"):
            raise ValueError("origin must be 'center' or 'rim'")
    return style


def _layer(kind, mapping, options):
    if mapping is not None and not isinstance(mapping, Mapping):
        raise TypeError("Use aes(value=...) with the chart's current data")
    mapping = aes(**({} if mapping is None else mapping))
    allowed = {"polar_value"}
    if kind == "polarstackbar":
        allowed.add("polar_stack")
    if mapping.keys() - allowed:
        raise ValueError(f"geom_{kind} accepts only these mappings: {sorted(allowed)}")
    defaults = _style_fields(kind)
    defaults.update(ylim=None, ymin=None, ymax=None)
    if kind == "flower":
        defaults.update(levels=1, origin="center", allow_overlap=False)
    else:
        defaults.update(_PLACEMENT)
    if kind == "polarstackbar":
        defaults["stack_fills"] = None
    supplied = {}
    for arg, v in options.items():
        key = _ALIASES.get(arg, arg)
        if key == "value":
            raise TypeError(f"Use aes(value=...) or {kind}_manual(value=...)")
        if key in supplied or key not in defaults:
            raise TypeError(f"Invalid or duplicate geom_{kind} option {arg!r}")
        supplied[key] = v
    defaults.update(supplied)
    return Rule("overlay", (mapping, _validate(defaults)), kind)


def geom_flower(mapping=None, **options):
    """Draw outward petals at selected hierarchy levels with the chart's rows.

    Map aes(value="score") or use the first metric, falling back to row
    counts. stat accepts a radar statistic or callable. levels=1 selects
    the root ring, a sequence selects several rings and "all" selects all.
    origin="center" draws from the centre, bounded by inner_radius unless
    allow_overlap=True. origin="rim" starts outside the deepest descendant
    or at the selected rim when overlap is allowed. Set height in radius units.
    curvature=0.65 controls angular spread, bend=0.55 locates the control
    points radially and tip=0.5 locates the apex within the selected width.
    Set width (0.85), fill, color, linewidth, linetype, alpha and show here
    or by path with flower_manual. Use ylim or ymin/ymax for the data scale.
    Colour values accept "transparent", "none" and #RRGGBBAA. Layer alpha
    multiplies the opacity of each fill and outline separately.
    """
    return _layer("flower", mapping, options)


def geom_polarbar(mapping=None, **options):
    """Draw annular bars using the current data and optional aes(value="score").

    Independent switches enable inner_in (toward the centre), inner_out
    (from the centre) and outer_out (beyond terminal sectors, default True).
    align_zero=False follows each branch's actual end. Set height in radius
    units, width as a fraction of each sector, and ylim or ymin/ymax in data
    units. stat accepts a radar statistic or callable. With no mapping the
    first metric is used, or row counts if absent. Adjust show, fill, color,
    linewidth, linetype and alpha globally or by path with polarbar_manual.
    For fills and strokes, use "transparent" or "none" to hide paint, or
    #RRGGBBAA for partial opacity. Layer alpha multiplies that opacity.
    """
    return _layer("polarbar", mapping, options)


def geom_polarstackbar(mapping=None, **options):
    """Stack positive and negative values separately by aes(stack="group").

    Add value="score" in aes for sums (or choose stat), otherwise use the
    first metric or counts. stack_fills maps category names to colours.
    See geom_polarbar for positions, height, width, limits and styles.
    """
    return _layer("polarstackbar", mapping, options)


def geom_polarlollipop(mapping=None, **options):
    """Draw stems and dots from the same mappings and options as geom_polarbar.

    Set size for dots, color for strokes and fill for dot interiors.
    """
    return _layer("polarlollipop", mapping, options)


def geom_polarboxplot(mapping=None, **options):
    """Draw radial boxplots of raw aes(value="score") or first-metric rows.

    Whiskers end at observed values within coef (default 1.5) times the IQR
    from each quartile. Set outliers=False to omit outlier points and size
    for their diameter. See geom_polarbar for positions, limits and styles.
    """
    return _layer("polarboxplot", mapping, options)


def _manual(kind, kwargs):
    fields = _style_fields(kind)
    groups = {}
    for key, v in kwargs.items():
        field = key.rstrip("0123456789")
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
        updates.setdefault(path, {}).update(_validate(item))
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
    """Adjust stem/dot styles, size, stat or value globally or by path."""
    return _manual("polarlollipop", kwargs)


def polarboxplot_manual(**kwargs):
    """Adjust boxplot styles, coef, outliers or size globally or by path."""
    return _manual("polarboxplot", kwargs)
