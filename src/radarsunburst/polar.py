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
_PLACEMENT = {
    "flower": {"levels": "all", "origin": "rim", "allow_overlap": False},
    "polarbar": {"inner_out": False, "outer_out": True, "base_radius": None, "align_zero": True},
    "polarstackbar": {"base_radius": None},
    "polarlollipop": {"align_zero": True},
    "polarboxplot": {
        "inner_out": False,
        "outer_out": True,
        "base_radius": None,
        "align_zero": True,
    },
}
_LINES = ("blank", "solid", "dashed", "dotted", "dotdash", "longdash", "twodash")
_ALIASES = {"col": "color", "colour": "color", "fil": "fill"}


def _style_fields(kind):
    fields = _STYLE.copy()
    if kind == "flower":
        fields.update(_SHAPE, width=1.0)
    if kind in ("polarlollipop", "polarboxplot"):
        fields.update(size=1.6, color="#283142")
    if kind == "polarboxplot":
        fields.update(coef=1.5, outliers=True)
    if kind != "polarboxplot":
        fields["stat"] = None
    if kind in ("flower", "polarbar", "polarlollipop"):
        fields["value"] = None
    return fields


def _validate(kind, style):
    for k, v in style.items():
        if k in (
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
        if k == "value" and v is not None and number(v, k) < 0 and kind != "flower":
            raise ValueError(f"{kind}_manual requires a nonnegative value for outward marks")
        if k == "base_radius" and v is not None:
            base = number(v, k)
            if kind != "polarbar" and base <= 0:
                raise ValueError(f"geom_{kind} needs a positive base_radius for an inner circle")
            if base < 0:
                raise ValueError("base_radius must be nonnegative")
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
        if k == "origin" and (not isinstance(v, str) or v != "rim"):
            raise ValueError("Petals grow from the sector arc. Use origin='rim'")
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
    defaults.update(_PLACEMENT[kind])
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
    _validate(kind, defaults)
    if kind in ("polarbar", "polarboxplot"):
        has_base = defaults["base_radius"] is not None
        inner = supplied.get("inner_out", has_base)
        outer = supplied.get("outer_out", not inner)
        if has_base and not inner:
            raise ValueError("base_radius needs inner_out=True or an omitted inner_out")
        if not (inner or outer):
            raise ValueError("Enable inner_out or outer_out. Use show=False to hide a layer")
        defaults.update(inner_out=inner, outer_out=outer)
    return Rule("overlay", (mapping, defaults), kind)


def geom_flower(mapping=None, **options):
    """Draw outward petals at selected hierarchy levels with the chart's rows.

    Map aes(value="score") or use the first metric, falling back to row
    counts. stat accepts a radar statistic or callable. levels="all" (default)
    draws on exposed arcs of all rings. Supply a depth or sequence to restrict
    them. A parent with children contributes only its terminal rows and their
    free arc. Use allow_overlap=True for whole sectors and all their rows,
    including those with children. Each petal starts at its own rim.
    Width defaults to the full arc. Both sides curve to the tip with cubic
    Bezier controls. curvature=0.65 sets angular curvature, bend=0.55 locates
    the bend radially and tip=0.5 centres the apex. Height defaults to 0.9.
    Set width, fill, color, linewidth, linetype, alpha and show here
    or by path with flower_manual. Use ylim or ymin/ymax for the data scale.
    Colour values accept "transparent", "none" and #RRGGBBAA. Layer alpha
    multiplies the opacity of each fill and outline separately.
    """
    return _layer("flower", mapping, options)


def geom_polarbar(mapping=None, **options):
    """Draw annular bars using the current data and optional aes(value="score").

    By default bars start at the outermost ring. Set inner_out=True for
    bars from the centre or supply base_radius to start at a smaller circle.
    To draw both add outer_out=True. The inner range extends to inner_radius
    unless a smaller height is specified. Bars and their lower scale bound
    must be nonnegative.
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
    """Stack nonnegative values outward from an inner circle by aes(stack="group").

    Add value="score" in aes for sums (or choose stat), otherwise use the
    first metric or counts. stack_fills maps category names to colours.
    Set 0 < base_radius < inner_radius (default a quarter of inner_radius).
    Limits must start at zero and include the largest sum. See geom_polarbar
    for height, width and styles.
    """
    return _layer("polarstackbar", mapping, options)


def geom_polarlollipop(mapping=None, **options):
    """Draw outward stems and dots along the outer rim of the sunburst.

    Set size for dots, color for strokes and fill for dot interiors.
    Values and the lower bound must be nonnegative. See geom_polarbar for
    mapping, stat, align_zero and limits.
    """
    return _layer("polarlollipop", mapping, options)


def geom_polarboxplot(mapping=None, **options):
    """Draw radial boxplots of raw aes(value="score") or first-metric rows.

    Use the outer rim by default. Supply base_radius or set inner_out=True
    for an inner circle. Its radius defaults to a quarter of inner_radius
    and must be positive. Specify both inner_out=True and outer_out=True
    to draw both. Whiskers end within coef (default 1.5) times the IQR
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
    """Adjust stem/dot styles, size, stat or value globally or by path."""
    return _manual("polarlollipop", kwargs)


def polarboxplot_manual(**kwargs):
    """Adjust boxplot styles, coef, outliers or size globally or by path."""
    return _manual("polarboxplot", kwargs)
