"""Composable rules shared by the static and interactive renderers."""

import json
import re
from dataclasses import dataclass
from functools import partial
from pathlib import Path

import numpy as np
from matplotlib.colors import LinearSegmentedColormap, to_hex, to_rgb, to_rgba

from .core import names, number, path_id

THEMES = json.loads(Path(__file__).with_name("themes.json").read_text())
EDGES = ("inner", "outer", "start", "end")
MARGINS = [
    "none",
    "all",
    "inner",
    "outer",
    "inner_outer",
    "internal",
    "start_end",
    "start",
    "end",
    "inner_start",
    "inner_end",
    "outer_start",
    "outer_end",
    "inner_outer_start",
    "inner_outer_end",
    "inner_start_end",
    "outer_start_end",
]


@dataclass(frozen=True)
class Rule:
    kind: str
    value: object
    key: str = ""


def theme_radar_sunburst(
    base_size=11,
    base_family="",
    preset="classic",
    grid_colour=None,
    axis_colour=None,
    grid_width=None,
    axis_width=None,
):
    """Choose one of five presets. Explicit chart options win over theme defaults."""
    if preset not in THEMES or number(base_size, "base_size") <= 0:
        raise ValueError("Invalid preset or base_size")
    style = dict(THEMES[preset], preset=preset, base_size=base_size, label_family=base_family)
    for k, v in {
        "grid_colour": grid_colour,
        "axis_colour": axis_colour,
        "grid_width": grid_width,
        "axis_width": axis_width,
    }.items():
        if v is not None:
            style[k] = v
    for k in ("label_size", "tick_size"):
        style[k] *= base_size / 11
    return Rule("theme", style)


theme_radsun_classic = partial(theme_radar_sunburst, preset="classic")
theme_radsun_standard = partial(theme_radar_sunburst, preset="standard")
theme_radsun_paper = partial(theme_radar_sunburst, preset="paper")
theme_radsun_night = partial(theme_radar_sunburst, preset="night")
theme_radsun_report = partial(theme_radar_sunburst, preset="report")


def scale_radar_manual(values):
    """Assign scores keyed by root, by series then root, or by a keyed DataFrame."""
    return Rule("override", ("manual", values))


def algorithm_radar_manual(fun):
    """Reduce a metric vector with optional root, metric and data keyword arguments."""
    if not callable(fun):
        raise TypeError("fun must be callable")
    return Rule("override", ("algorithm", fun))


def order_root_manual(order):
    return Rule("order", names(order, "order"))


def radius_root_manual(values, unit="degree"):
    if unit not in ("degree", "radius") or not isinstance(values, dict) or not values:
        raise ValueError("Expected a width dictionary and unit='degree' or 'radius'")
    if any(number(v, "width") <= 0 for v in values.values()):
        raise ValueError("Widths must be positive")
    return Rule("width", (values, unit))


def _at(rule, path, depth):
    key = names(path)
    if depth and len(key) != depth:
        raise ValueError(f"Expected {depth} path components")
    return Rule(rule.kind, rule.value, path_id(key))


def order_layer_manual(path, order, *, _depth=None):
    return _at(order_root_manual(order), path, _depth)


def radius_layer_manual(path, values, unit="degree", *, _depth=None):
    return _at(radius_root_manual(values, unit), path, _depth)


order_layer1_manual = partial(order_layer_manual, _depth=1)
order_layer2_manual = partial(order_layer_manual, _depth=2)
radius_layer1_manual = partial(radius_layer_manual, _depth=1)
radius_layer2_manual = partial(radius_layer_manual, _depth=2)


def margin_edges(margin, level):
    if isinstance(margin, int) and 0 <= margin < len(MARGINS):
        margin = MARGINS[margin]
    if isinstance(margin, str):
        if margin == "all":
            return EDGES
        if margin == "none":
            return ()
        if margin == "internal":
            return ("inner",) if level > 1 else ()
        margin = {"vertical": "start_end", "horizontal": "inner_outer"}.get(margin, margin).split(
            "_"
        )
    aliases = {"bottom": "inner", "top": "outer", "left": "start", "right": "end"}
    parts = [aliases.get(k, k) for k in names(margin, "margin")]
    return ordered_edges(parts)


def ordered_edges(parts):
    if set(parts) - set(EDGES) or len(set(parts)) != len(parts):
        raise ValueError("Unknown or duplicate margin")
    return tuple(k for k in EDGES if k in parts)


def _node_rule(kind, kwargs, margin=None):
    aliases = {
        "col": "color",
        "colour": "color",
        "fil": "fill",
        "face": "fontface",
        "font": "family",
        "fontsize": "size",
        "text": "label",
    }
    fields = {
        "fill": {"fill"},
        "border": {"color", "linewidth", "linetype", "margin"},
        "text": {
            "color",
            "label",
            "size",
            "family",
            "fontface",
            "angle",
            "hjust",
            "vjust",
            "alpha",
            "lineheight",
        },
    }[kind]
    groups = {}
    for k, v in kwargs.items():
        field = k.rstrip("0123456789")
        item = groups.setdefault(k[len(field) :], {})
        field = aliases.get(field, field)
        if field in item or field not in fields | {"path"}:
            raise ValueError(f"Invalid or duplicate {kind} attribute {k}")
        item[field] = v
    updates = {}
    if margin is not None:
        updates[""] = {"margin": margin}
    for item in groups.values():
        if "path" not in item or len(item) < 2:
            raise ValueError("Each suffix needs a path and style")
        key = path_id(names(item.pop("path")))
        if kind == "border" and "color" in item:
            item["border"] = item.pop("color")
        updates.setdefault(key, {}).update(item)
    if not updates:
        raise ValueError("Supply path and style")
    return Rule("nodes", updates)


def sunburst_color_manual(margin=None, **kwargs):
    if isinstance(margin, str) and margin == "":
        margin = None
    if set(kwargs) == {"path"} and margin is not None:
        kwargs["margin"], margin = margin, None
    return _node_rule("border", kwargs, margin)


def sunburst_fill_manual(**kwargs):
    return _node_rule("fill", kwargs)


def sunburst_text_manual(**kwargs):
    return _node_rule("text", kwargs)


sunburst_label_manual = sunburst_font_manual = sunburst_size_manual = sunburst_text_manual


def color(v, *, keep_alpha=False):
    if isinstance(v, str) and re.fullmatch("gr[ae]y[0-9]{1,3}", v):
        v = str(int(v[4:]) / 100)
    if keep_alpha and isinstance(v, str) and v.lower() == "transparent":
        v = "none"
    code = to_hex(v, keep_alpha=keep_alpha)
    return code[:-2] if keep_alpha and code.endswith("ff") else code


def rgba_with_opacity(col, opacity):
    """Multiply alpha instead of replacing the opacity encoded in a colour."""
    r, g, b, a = to_rgba(col)
    return r, g, b, a * opacity


def palette(colors, keys, default, *, keep_alpha=False):
    if not len(keys):
        return {}
    if colors is None:
        colors = default
        if len(colors) < len(keys):
            cmap = LinearSegmentedColormap.from_list("palette", colors, N=len(keys))
            colors = [cmap(i) for i in range(len(keys))]
        colors = colors[: len(keys)]
    if isinstance(colors, dict):
        if set(keys) != set(colors):
            raise ValueError(f"Expected colours keyed by {keys}")
        colors = [colors[k] for k in keys]
    if isinstance(colors, str):
        colors = [colors] * len(keys)
    if len(colors) != len(keys):
        raise ValueError(f"Expected {len(keys)} colours")
    return {k: color(c, keep_alpha=keep_alpha) for k, c in zip(keys, colors)}


# sRGB <-> CIE Lab, D65. Interpolate stops in the same space as ggplot2.
_RGB = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.072175],
        [0.0193339, 0.119192, 0.9503041],
    ]
)
_WHITE = np.array([0.95047, 1, 1.08883])
_D = 6 / 29


def _lab(rgb):
    x = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4) @ _RGB.T / _WHITE
    f = np.where(x > _D**3, np.cbrt(x), x / (3 * _D**2) + 4 / 29)
    return np.array([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])]).T


def _rgb(lab):
    l, a, b = lab.T
    f = (l + 16) / 116
    t = np.array([f + a / 500, f, f - b / 200]).T
    x = np.clip(
        np.where(t > _D, t**3, 3 * _D**2 * (t - 4 / 29)) * _WHITE @ np.linalg.inv(_RGB).T, 0, 1
    )
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def _gradient(
    channel,
    stops,
    values=None,
    *,
    name=None,
    limits=None,
    breaks=None,
    labels=None,
    midpoint=None,
    na_value=None,
    guide=True,
    space="Lab",
    transform="identity",
):
    if stops is None or isinstance(stops, str) or len(stops) < 2:
        raise ValueError("Supply at least two gradient stops")
    if values is None:
        values = np.linspace(0, 1, len(stops))
    if (
        len(stops) != len(values)
        or values[0] != 0
        or values[-1] != 1
        or not np.all(np.diff(values) > 0)
    ):
        raise ValueError("values must increase from 0 to 1, one per stop")
    if channel == "alpha":
        if not all(0 <= number(v, "alpha") <= 1 for v in stops):
            raise ValueError("alpha must be in [0, 1]")
        na_value = 0 if na_value is None else number(na_value, "na_value")
        if not 0 <= na_value <= 1:
            raise ValueError("na_value must be in [0,1]")
    else:
        stops = [color(v) for v in stops]
        na_value = color(na_value or "grey50")
    if limits is not None and (
        len(limits) != 2 or not number(limits[0], "lower") < number(limits[1], "upper")
    ):
        raise ValueError("limits must increase")
    if midpoint is not None:
        number(midpoint, "midpoint")
    if space not in ("Lab", "RGB"):
        raise ValueError("Use Lab or RGB")
    return Rule(
        "scales",
        {
            "stops": stops,
            "values": values,
            "name": name,
            "limits": limits,
            "breaks": breaks,
            "labels": labels,
            "midpoint": midpoint,
            "na_value": na_value,
            "guide": guide,
            "space": space,
            "transform": transform,
        },
        channel,
    )


def _linear(channel, name=None, *, low="#132B43", high="#56B1F7", **kwargs):
    return _gradient(channel, [low, high], name=name, **kwargs)


def _diverging(
    channel, name=None, *, low="#832424", mid="white", high="#3A3A98", midpoint=0, **kwargs
):
    return _gradient(channel, [low, mid, high], name=name, midpoint=midpoint, **kwargs)


def _multi(channel, colours=None, values=None, *, colors=None, **kwargs):
    if (colours is None) == (colors is None):
        raise ValueError("Pass colours or colors")
    return _gradient(channel, colours if colors is None else colors, values, **kwargs)


sunburst_fill_gradient = sunburst_fil_gradient = partial(_linear, "fill")
sunburst_fill_gradient2 = sunburst_fil_gradient2 = partial(_diverging, "fill")
sunburst_fill_gradientn = sunburst_fil_gradientn = partial(_multi, "fill")
sunburst_color_gradient = sunburst_col_gradient = sunburst_colour_gradient = partial(
    _linear, "colour"
)
sunburst_color_gradient2 = sunburst_col_gradient2 = sunburst_colour_gradient2 = partial(
    _diverging, "colour"
)
sunburst_color_gradientn = sunburst_col_gradientn = sunburst_colour_gradientn = partial(
    _multi, "colour"
)


def sunburst_alpha_gradient(low=0.1, high=1, **kwargs):
    return _gradient("alpha", [low, high], **kwargs)


def sunburst_alpha_gradient2(low=0.1, mid=0.55, high=1, midpoint=0, **kwargs):
    return _gradient("alpha", [low, mid, high], midpoint=midpoint, **kwargs)


def sunburst_alpha_gradientn(alphas, values=None, **kwargs):
    return _gradient("alpha", alphas, values, **kwargs)


def mapped_scale(series, channel, scale, default):
    if series.dtype.kind not in "iuf":
        if scale:
            raise ValueError("Continuous gradients need numeric data")
        lookup = palette(None, series.dropna().unique().tolist(), default)
        return [lookup.get(x, "#808080") for x in series], list(lookup.items())
    cfg = scale or (sunburst_alpha_gradient() if channel == "alpha" else _linear(channel)).value
    raw = series.to_numpy(dtype=float)
    finite = raw[np.isfinite(raw)]
    limits = cfg["limits"]
    lo, hi = (
        limits
        if limits is not None
        else (finite.min(), finite.max())
        if finite.size
        else (0.0, 1.0)
    )
    breaks = cfg["breaks"]
    if breaks is None:
        breaks = np.unique(np.linspace(lo, hi, 3))
    labels = cfg["labels"]
    if labels is None:
        labels = [f"{v:.3g}" for v in breaks]
    if len(labels) != len(breaks):
        raise ValueError("breaks and labels must match")
    transform = cfg["transform"]
    fn = (
        transform
        if callable(transform)
        else {"identity": np.asarray, "log10": np.log10, "sqrt": np.sqrt, "log": np.log}.get(
            transform
        )
    )
    if fn is None:
        raise ValueError(f"Unknown transform {transform}")
    with np.errstate(all="ignore"):
        lower, upper = fn(np.array([lo, hi]))
    if not np.isfinite([lower, upper]).all():
        raise ValueError("Scale limits outside transform domain")
    x = np.r_[raw, breaks]
    invalid = ~np.isfinite(x) | (x < lo) | (x > hi)
    y = fn(np.where(invalid, lo, x))
    mid = cfg["midpoint"]
    if mid is not None:
        with np.errstate(all="ignore"):
            center = mid if channel == "alpha" else fn(mid)
        if not np.isfinite(center):
            raise ValueError("midpoint outside transform domain")
        width = max(abs(lower - center), abs(upper - center))
        t = 0.5 + 0.5 * (y - center) / (width or 1)
    else:
        t = (y - lower) / (upper - lower) if upper > lower else np.full(len(x), 0.5)
    if channel == "alpha":
        out = np.interp(t, cfg["values"], cfg["stops"]).tolist()
    else:
        rgb = np.array([to_rgb(c) for c in cfg["stops"]])
        lab = cfg["space"] == "Lab"
        seq = _lab(rgb) if lab else rgb
        interp = np.array([np.interp(t, cfg["values"], v) for v in seq.T]).T
        out = [to_hex(c) for c in (_rgb(interp) if lab else interp)]
    for i in np.flatnonzero(invalid):
        out[i] = cfg["na_value"]
    return out[: len(raw)], [
        (str(label), v)
        for label, v, bad in zip(labels, out[len(raw) :], invalid[len(raw) :])
        if not bad
    ]
