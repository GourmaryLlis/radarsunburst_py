"""A small composable plotting interface. Evaluation happens at build or draw time."""

from __future__ import annotations

import inspect
from dataclasses import dataclass, replace
from io import BytesIO
from typing import NamedTuple

import pandas as pd

from .core import radar_sunburst_data
from .rules import Rule, theme_radar_sunburst

_DATA_ARGS = {s for s in inspect.signature(radar_sunburst_data).parameters if not s.startswith("_")}
_RENDER_ARGS = {
    "metric_labels",
    "show_metric_labels",
    "blocks_colors",
    "group_colors",
    "metric_fill",
    "metric_colors",
    "radar_radius",
    "inner_radius",
    "metric_ring",
    "sunburst_radii",
    "label_size",
    "metric_label_size",
    "min_label_size",
    "label_colour",
    "metric_label_colour",
    "label_angle",
    "label_family",
    "line_width",
    "point_size",
    "fill_alpha",
    "border_width",
    "ticks",
    "radar_gap",
    "label_format",
    "label_face",
    "label_lineheight",
    "label_hjust",
    "label_vjust",
    "margin",
    "border_colour",
    "polar_grid",
    "orientation",
    "legend",
}
_CHANNELS = {"sunburst_fill", "sunburst_alpha", "sunburst_colour"}
_POLAR = {"polar_value", "polar_stack"}
_BOX_FIELDS = ("ymin", "lower", "middle", "upper", "ymax")
_LOCAL = {
    "length",
    "show",
    "width",
    "height",
    "alpha",
    "fill",
    "color",
    "linewidth",
    "linetype",
    "bend",
    "tip",
    "curvature",
    "size",
    "shape",
    "point_color",
    "point_fill",
    "point_stroke",
    "point_alpha",
    "coef",
    "outliers",
    *_BOX_FIELDS,
}
_ALIASES = {
    "value": "polar_value",
    "colour": "color",
    "col": "color",
    "fil": "fill",
    "point_colour": "point_color",
    "stack": "polar_stack",
    "sunburst_fil": "sunburst_fill",
    "sunburst_col": "sunburst_colour",
    "sunburst_color": "sunburst_colour",
    "percent": "label_format",
    "root_colors": "blocks_colors",
    "label_color": "label_colour",
    "border_color": "border_colour",
}


class _Overlay(NamedTuple):
    kind: str
    mapping: dict
    options: dict
    paths: dict


def _normalize(options):
    result = {}
    for key, v in options.items():
        name = _ALIASES.get(key, key)
        if name in result:
            raise ValueError(f"Duplicate aliases for {name}")
        result[name] = v
    return result


def aes(**kwargs):
    """Map metrics, hierarchy, stat and optional sunburst or polar columns.

    Use aes(metrics=["score", "time"], hierarchy=["team", "task"]) on
    ggplot or geom_radsun. Share polar_value and polar_stack on the chart,
    or use value (alias length), stack and style columns like size or alpha
    on an added geom. Strings select columns. Callables receive the layer's
    DataFrame. Local hierarchy matches renamed keys in a layer's df.
    In geom_polarstackbar, metrics lists wide segment columns. In a boxplot
    with stat="identity", map ymin, lower, middle, upper and ymax.
    """
    args = _normalize(kwargs)
    extra = args.keys() - _CHANNELS - _POLAR - _LOCAL - {"metrics", "hierarchy", "stat"}
    if extra:
        raise ValueError(f"Unknown mapping: {extra}")
    return args


def _base_mapping(mapping):
    args = aes(**(mapping or {}))
    if extra := args.keys() & _LOCAL:
        raise ValueError(f"Map {sorted(extra)} in the added geom, not on the base chart")
    return args


def labs(
    *,
    title=None,
    subtitle=None,
    caption=None,
    fill=None,
    colour=None,
    color=None,
    alpha=None,
    sunburst_colour=None,
):
    """Set chart and legend titles."""
    if color is not None:
        colour = color
    return Rule("labs", {k: v for k, v in locals().items() if v is not None and k != "color"})


def geom_radsun(mapping=None, metrics=None, group=None, hierarchy=None, *, data=None, **kwargs):
    """Create the radar and hierarchy layer to add to a ggplot specification.

    Map metrics and hierarchy with aes(metrics=["x", "y"], hierarchy="group").
    inner_radius fixes the first ring boundary, including with a hidden radar.
    Set ylim=(low, high) or ymin and/or ymax to control the numeric radar domain.
    """
    if isinstance(mapping, pd.DataFrame):
        if data is not None:
            raise ValueError("Duplicate data")
        data, mapping = mapping, None
    for key, val in {
        "data": data,
        "metrics": metrics,
        "group": group,
        "hierarchy": hierarchy,
    }.items():
        if val is not None:
            kwargs[key] = val
    options = _normalize(kwargs)
    local = _base_mapping(mapping)
    if local.keys() & options.keys():
        raise ValueError("Duplicate local mapping")
    extra = options.keys() - _DATA_ARGS - _RENDER_ARGS - _CHANNELS - _POLAR
    if extra:
        raise TypeError(f"Unknown arguments: {extra}")
    return Rule("layer", {**local, **options})


@dataclass(frozen=True, repr=False)
class Chart:
    options: dict
    rules: tuple = ()
    has_layer: bool = False

    def __add__(self, rule):
        if not isinstance(rule, Rule):
            raise TypeError("Expected a radarsunburst layer, scale, theme or rule")
        if rule.kind == "layer":
            if self.has_layer:
                raise ValueError("Only one geom_radsun per chart")
            return replace(self, options={**self.options, **rule.value}, has_layer=True)
        if rule.kind in ("overlay", "overlay_style") and not self.has_layer:
            raise ValueError(f"Add geom_radsun() before geom_{rule.key}() or its manual rules")
        return replace(self, rules=(*self.rules, rule))

    def build(self):
        return ggplot_build(self)

    def draw(self, ax=None, *, figsize=None, dpi=110):
        """Draw on an optional Matplotlib Axes and return its Figure."""
        from .render import draw

        return draw(self.build(), ax, figsize, dpi)

    def save(self, filename, *, figsize=None, dpi=300, **kwargs):
        """Save a static figure using the filename extension, or a Plotly HTML."""
        if str(filename).lower().endswith(".html"):
            self.to_plotly().write_html(filename, **kwargs)
            return
        from matplotlib import pyplot as plt

        fig = self.draw(figsize=figsize)
        try:
            fig.savefig(filename, dpi=dpi, **kwargs)
        finally:
            plt.close(fig)

    def show(self):
        from matplotlib import pyplot as plt

        self.draw()
        plt.show()

    def to_plotly(self, **kwargs):
        from .interactive import radar_sunburstly

        return radar_sunburstly(self, **kwargs)

    def _repr_png_(self):
        buf = BytesIO()
        self.save(buf, dpi=115, format="png")
        return buf.getvalue()


def ggplot(data=None, mapping=None):
    """Start a radarsunburst plot. This lightweight interface does not require plotnine."""
    return Chart(dict(data=data, **_base_mapping(mapping)))


def radar_sunburst(data, metrics=None, group=None, hierarchy=None, *, theme=None, **kwargs):
    """Create one radar profile per metric on a pandas DataFrame.

    Pass hierarchy as an ordered sequence of column names from root to leaf.
    Each row counts once. A missing child ends that path. The default statistic
    is the mean within each root. Provide radar_limits for comparable plots.
    Set stat="NA" to leave a hole or stat="echofalse" for a pure sunburst.
    Set inner_radius to fix the starting radius even with a hidden radar.
    A visible radar fills that space less an explicit radar_gap, unless a
    smaller radar_radius is supplied. Use ylim=(low, high) or one or both of
    ymin and ymax as alternatives to radar_limits. Additional polar layers
    may be added with + after this call.
    Explicit group selects the legacy layout with evenly spaced metric axes.

    The returned Chart can be modified with +, inspected with .build(), saved
    with .save(), displayed with .show() or converted with .to_plotly().

    >>> import radarsunburst as rs
    >>> p = rs.radar_sunburst(rs.radar_school, ["A", "B"], hierarchy="subject")
    >>> p.build().summary.radar.shape
    (2, 6)
    """
    p = ggplot(data) + geom_radsun(metrics=metrics, group=group, hierarchy=hierarchy, **kwargs)
    if theme is not None and (not isinstance(theme, Rule) or theme.kind != "theme"):
        raise TypeError("Pass a theme_radsun_*() preset")
    return p if theme is None else p + theme


def ggplot_build(chart):
    """Compute one reusable set of geometry and styles for both renderers."""
    from .scene import BuiltChart, build

    if isinstance(chart, BuiltChart):
        return chart
    if not isinstance(chart, Chart) or not chart.has_layer:
        raise TypeError("Supply a chart with geom_radsun")
    params = {k: v for k, v in chart.options.items() if k in _DATA_ARGS}
    channels = {k: v for k, v in chart.options.items() if k in _CHANNELS}
    config = {k: v for k, v in chart.options.items() if k in _RENDER_ARGS}
    polar = {k: v for k, v in chart.options.items() if k in _POLAR}
    overlays = []
    settings = {
        "theme": theme_radar_sunburst().value,
        "override": None,
        "nodes": {},
        "order": {},
        "width": {},
        "scales": {},
        "labs": {},
    }
    for rule in chart.rules:
        if rule.kind == "overlay":
            mapping, options = rule.value
            shared = polar.copy() if options["df"] is None else {}
            if rule.key != "polarstackbar":
                shared.pop("polar_stack", None)
            if "metrics" in mapping or options["stat"] == "identity" and rule.key == "polarboxplot":
                shared.clear()
            overlays.append(_Overlay(rule.key, {**shared, **mapping}, options.copy(), {}))
        elif rule.kind == "overlay_style":
            layer = next((v for v in reversed(overlays) if v.kind == rule.key), None)
            if layer is None:
                raise ValueError(f"Add geom_{rule.key}() before its manual rules")
            for path, values in rule.value.items():
                target = layer.paths.setdefault(path, {}) if path else layer.options
                target.update(values)
                if not path:
                    manual = layer.options["_manual"].copy()
                    for field in values.keys() - {"stat"}:
                        manual.pop(field, None)
                        layer.mapping.pop(_ALIASES.get(field, field), None)
                    layer.options["_manual"] = manual
        elif rule.kind in ("order", "width", "scales"):
            settings[rule.kind][rule.key] = rule.value
        elif rule.kind == "nodes":
            for key, style in rule.value.items():
                settings["nodes"].setdefault(key, {}).update(style)
        elif rule.kind == "labs":
            settings["labs"].update(rule.value)
        else:
            settings[rule.kind] = rule.value
    summary = radar_sunburst_data(
        **params,
        _orders=settings["order"],
        _widths=settings["width"],
        _override=settings["override"],
        _channels_map=channels,
    )
    return build(
        summary,
        config,
        settings["theme"],
        channels,
        settings["scales"],
        settings["nodes"],
        settings["labs"],
        params["data"],
        overlays,
    )


def radsun_extract(x, what="summary"):
    """Read summary, nodes, points, overlays, or the zero-based layer table.

    The overlays table has a row per rendered path, position and stack part.
    It records values before scaling, radial endpoints, angular bounds in
    radians clockwise from twelve o'clock and box statistics where relevant.
    """
    b = ggplot_build(x)
    if what == "summary":
        return b.summary
    if what == "nodes":
        return b.summary.nodes.copy()
    if what == "points":
        return b.points.copy()
    if what == "overlays":
        return b.overlays.copy()
    if what == "layers":
        return pd.DataFrame({"index": range(len(b.roles)), "role": b.roles})
    raise ValueError("Choose summary, nodes, points, overlays or layers")
