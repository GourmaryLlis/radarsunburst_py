"""Build the common drawing primitives once in Cartesian coordinates."""

from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from .core import Summary, names, number
from .rules import EDGES, color, mapped_scale, margin_edges, palette


def xy(t, r):
    return np.column_stack((r * np.sin(t), r * np.cos(t)))


def arc(start, end, inner, outer):
    theta = np.linspace(start, end, max(24, math.ceil((end - start) * 60)))
    return xy(theta, inner), xy(theta, outer)


@dataclass
class BuiltChart:
    summary: Summary
    style: dict
    labs: dict
    legend: str
    guides: dict = field(default_factory=dict)
    primitives: list = field(default_factory=list)
    points: pd.DataFrame = field(
        default_factory=lambda: pd.DataFrame(
            columns=["x", "y", "series", "axis", "value", "angle", "colour"]
        )
    )
    bounds: tuple = ()

    @property
    def overlays(self):
        return self.summary.overlays

    def add(self, role, coords, **style):
        self.primitives.append(dict(role=role, xy=coords, **style))

    @property
    def roles(self):
        return list(dict.fromkeys(v["role"] for v in self.primitives))

    @property
    def data(self):
        """One frame per role. Select frames using radsun_extract(build, 'layers')."""
        frames = []
        for role in self.roles:
            if role == "points":
                frames.append(self.points)
                continue
            rows = []
            for index, item in enumerate(self.primitives):
                if item["role"] != role:
                    continue
                meta = {k: v for k, v in item.items() if k not in ("xy", "role")}
                rows.extend(dict(x=x, y=y, group=index, **meta) for x, y in item["xy"])
            frames.append(pd.DataFrame(rows))
        return frames


def _fit(text, angle, size, minimum, inner, outer, node, extent, lineheight):
    """Shrink the label until its four estimated corners lie inside its annular sector."""
    lines = text.splitlines()
    if not lines:
        return 0
    width = (
        max(
            sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in line) for line in lines
        )
        * 0.6
    )
    height = 1 + (len(lines) - 1) * lineheight
    rotation = math.radians(angle) + node.midpoint
    unit = complex(math.cos(rotation), math.sin(rotation)) * extent / 180
    corners = [unit * complex(w, h) for w in (-width, width) for h in (-height, height)]
    while size >= minimum:
        ok = True
        for c in corners:
            pt = c * size + complex(0, (inner + outer) / 2)
            if not (
                inner + 0.015 < abs(pt) < outer - 0.015
                and abs(math.atan2(pt.real, pt.imag)) < (node.end - node.start) / 2 - 0.01
            ):
                ok = False
                break
        if ok:
            return size
        size *= 0.9
    return 0


def _radii(s, z, config):
    ring = config.get("metric_ring")
    if s.layout == "root" and (ring is not None or z["show_metric_labels"]):
        raise ValueError("metric_ring and show_metric_labels require group mode")
    if z["show_metric_labels"] and ring is None:
        raise ValueError("Supply metric_ring")
    inner = config.get("inner_radius")
    if inner is not None:
        inner = number(inner, "inner_radius")
        if inner < 0:
            raise ValueError("inner_radius must be nonnegative")
        if len(s.radar):
            if s.layout == "root":
                available = inner - z["radar_gap"]
                if available <= 0 or (
                    "radar_radius" in config and z["radar_radius"] > available + 1e-12
                ):
                    raise ValueError("inner_radius must accommodate radar_radius and radar_gap")
                if "radar_radius" not in config:
                    z["radar_radius"] = available
            elif ring is None and "radar_radius" not in config:
                if inner <= 0.08:
                    raise ValueError("Use inner_radius > 0.08 or supply a smaller radar_radius")
                z["radar_radius"] = inner - 0.08
    r = z["radar_radius"]
    if ring is not None and (len(ring) != 2 or not r < ring[0] < ring[1] < math.inf):
        raise ValueError("metric_ring must lie outside the radar")
    start = 0 if s.stat == "echofalse" else r + z["radar_gap"]
    if s.layout == "group":
        start = (ring[1] if ring is not None else r) + 0.08
    if inner is not None:
        start = inner
    boundaries = config.get("sunburst_radii")
    n = len(s.hierarchy)
    if boundaries is None:
        widths = z.get("ring", [0.55])
        boundaries = np.r_[
            start, start + np.cumsum([widths[min(i, len(widths) - 1)] for i in range(n)])
        ]
    radii = np.asarray(boundaries, dtype=float)
    if (
        radii.shape != (n + 1,)
        or not np.isfinite(radii).all()
        or radii[0] < 0
        or (start > 0 and radii[0] == 0)
        or not (np.diff(radii) > 0).all()
    ):
        raise ValueError(f"sunburst_radii must contain {n + 1} increasing finite nonnegative radii")
    if (s.layout == "root" or inner is not None) and not math.isclose(
        radii[0], start, abs_tol=1e-10
    ):
        raise ValueError(f"First sunburst_radii boundary must equal inner_radius ({start:g})")
    if s.layout == "group" and radii[0] <= (ring[1] if ring is not None else r):
        raise ValueError("inner_radius must be outside the radar and metric_ring")
    z["inner_radius"] = radii[0]
    z["sunburst_radii"] = radii
    return radii


def _fontface(value):
    choices = ["plain", "bold", "italic", "bold.italic", "symbol"]
    if isinstance(value, int) and 1 <= value <= 5:
        return choices[value - 1]
    if value not in choices:
        raise ValueError(f"Invalid font face {value}")
    return value


def _label(b, rec, inner, outer, extent, custom, config):
    z = b.style
    text = rec.label
    fmt = z["label_format"]
    if fmt != "name":
        text += f"\nn={rec.count}"
        if fmt != "none":
            text += f"\n{getattr(rec, fmt + '_proportion') * 100:.5g}%"
    text = str(custom.get("label", text))
    angle = z["label_angle"]
    if z["orientation"] == "horizontal":
        angle = 0
    elif z["orientation"] == "inward":
        angle = -math.degrees(rec.midpoint)
    elif (
        z.get("radial")
        and "label_angle" not in config
        and rec.level == len(b.summary.hierarchy)
        and rec.level > 1
    ):
        angle = (180 - math.degrees(rec.midpoint)) % 180 - 90
    angle = number(custom.get("angle", angle), "angle")
    child = rec.level > 1 and "fade" in z
    face = "plain" if child and "label_face" not in config else z["label_face"]
    size = z["label_size"] * (0.92 if child and "label_size" not in config else 1)
    size = number(custom.get("size", size), "size")
    lh = number(custom.get("lineheight", z["label_lineheight"]), "lineheight")
    opacity = number(custom.get("alpha", 1), "text alpha")
    if size <= 0 or lh <= 0 or not 0 <= opacity <= 1:
        raise ValueError("Invalid text size, lineheight or alpha")
    size = _fit(text, angle, size, z["min_label_size"], inner, outer, rec, extent, lh)
    if size:
        b.add(
            "labels",
            xy(rec.midpoint, (inner + outer) / 2),
            label=text,
            size=size,
            angle=angle,
            colour=color(custom.get("color", z["label_colour"])),
            face=_fontface(custom.get("fontface", face)),
            family=custom.get("family", z["label_family"]),
            alpha=opacity,
            lineheight=lh,
            hjust=custom.get("hjust", z["label_hjust"]),
            vjust=custom.get("vjust", z["label_vjust"]),
        )


def _blocks(b, radii, config, channels, scales, updates, extent):
    s, z = b.summary, b.style
    unknown = set(updates) - set(s.nodes.id) - {""}
    if unknown:
        raise ValueError(f"Unknown sector path ID {unknown}")
    roots = palette(config.get("blocks_colors"), s.root_order, z["blocks"])
    if "sunburst_fill" not in channels:
        b.guides["fill"] = (b.labs.get("fill", "Categories"), list(roots.items()))
    mapped = {}
    for channel in ("fill", "colour", "alpha"):
        key = "sunburst_" + channel
        if key not in channels:
            continue
        scale = scales.get(channel, {})
        mapped[channel], guide = mapped_scale(s.nodes[key], channel, scale, z["blocks"])
        name = channels[key] if isinstance(channels[key], str) else key
        guide_key = key if channel == "colour" else channel
        if scale.get("guide") not in (False, "none") and guide:
            b.guides[guide_key] = (scale.get("name") or b.labs.get(guide_key, name), guide)
    margin = updates.get("", {}).get("margin", z["margin"])
    for i, rec in enumerate(s.nodes.itertuples(index=False)):
        inner, outer = radii[rec.level - 1 : rec.level + 1]
        lower, upper = arc(rec.start, rec.end, inner, outer)
        item = updates.get(rec.id, {})
        fill = mapped["fill"][i] if "fill" in mapped else roots[rec.root]
        border = mapped["colour"][i] if "colour" in mapped else z["border_colour"]
        opacity = (
            mapped["alpha"][i]
            if "alpha" in mapped
            else max(0.45, 1 - z.get("fade", 0) * (rec.level - 1))
        )
        edges = margin_edges(item.get("margin", margin), rec.level)
        width = number(item.get("linewidth", z["border_width"]), "linewidth")
        if width < 0:
            raise ValueError("linewidth must be non-negative")
        line = item.get("linetype", "solid")
        types = ("blank", "solid", "dashed", "dotted", "dotdash", "longdash", "twodash")
        if isinstance(line, int) and 0 <= line < len(types):
            line = types[line]
        if line not in types:
            raise ValueError(f"Unknown linetype {line}")
        if line == "blank" or not width:
            edges = ()
        edge = color(item.get("border", border))
        tip = f"Category path: {' / '.join(rec.path)}\nCount: {rec.count}\nShare of all: {rec.global_proportion:.2%}\nShare of parent: {rec.parent_proportion:.2%}"
        for key in channels:
            value = getattr(rec, key)
            name = channels[key] if isinstance(channels[key], str) else key
            tip += f"\n{name}: " + (
                "NA"
                if pd.isna(value)
                else f"{value:.5g}"
                if isinstance(value, float)
                else str(value)
            )
        b.add(
            "blocks",
            np.vstack([upper, lower[::-1]]),
            fill=color(item.get("fill", fill)),
            alpha=opacity,
            colour=edge,
            linewidth=width if edges == EDGES else 0,
            linetype=line,
            id=rec.id,
            tooltip=tip,
        )
        if edges != EDGES:
            parts = {
                "inner": lower,
                "outer": upper,
                "start": [lower[0], upper[0]],
                "end": [lower[-1], upper[-1]],
            }
            for side in edges:
                b.add(
                    "borders", np.asarray(parts[side]), colour=edge, linewidth=width, linetype=line
                )
        _label(b, rec, inner, outer, extent, item, config)


def _radar(b, radii, config, offset):
    s, z = b.summary, b.style
    r = z["radar_radius"]
    circle = s.style == "circle"
    angles = s.angles.to_numpy()
    keys = list(s.radar.index)
    labels = names(config.get("metric_labels", s.metrics), "metric_labels")
    if len(labels) != len(s.metrics):
        raise ValueError("Need one label per metric")
    titles = dict(zip(s.metrics, labels)) if s.layout == "root" else dict(zip(keys, keys))
    mc, gc = config.get("metric_colors"), config.get("group_colors")
    if s.layout == "root" and mc is not None:
        if gc is not None:
            raise ValueError("Choose metric_colors or group_colors")
        gc = mc
    cols = palette(gc, keys, z["series"])
    fills = config.get("metric_fill")
    area = circle and z["fill_alpha"] > 0 and fills is not False
    fillcols = palette(fills, keys, z["series"]) if area and fills is not None else cols
    b.guides["series"] = (
        b.labs.get("colour", "Series" if s.layout == "root" else "Radar groups"),
        [(titles[k], cols[k]) for k in keys],
    )
    if config.get("metric_ring") is not None:
        ring = config["metric_ring"]
        colors = palette(mc if mc is not None else "#E5E7EB", s.metrics, z["blocks"])
        half = s.span / len(angles) / 2
        for t, k, label in zip(angles, s.metrics, labels):
            low, high = arc(t - half, t + half, *ring)
            b.add(
                "metric_ring",
                np.vstack([high, low[::-1]]),
                fill=colors[k],
                colour="#ffffff",
                linewidth=z["border_width"],
            )
            if z["show_metric_labels"]:
                b.add(
                    "metric_labels",
                    xy(t, np.mean(ring)),
                    label=label,
                    size=z["metric_label_size"],
                    angle=-math.degrees(t) if z["orientation"] == "inward" else 0,
                    colour=z["metric_label_colour"],
                )
    lo, hi = s.radar_limits

    def radius(v):
        return (v - lo) / (hi - lo) * r

    ticks = config.get("ticks")
    if ticks is None:
        ticks = [lo]
        for t in MaxNLocator(5).tick_values(lo, hi):
            if lo < t <= hi and radius(t) - radius(ticks[-1]) >= 0.038 * radii[-1]:
                ticks.append(t)
    ticks = [number(t, "tick") for t in ticks]
    if not ticks or len(ticks) != len(set(ticks)) or min(ticks) < lo or max(ticks) > hi:
        raise ValueError("ticks must be distinct and inside radar_limits")
    ticks = sorted({lo, *ticks})
    curved = not circle or z["polar_grid"] != "auto"
    extent = math.pi if z["polar_grid"] == "full" else s.span / 2
    theta = (
        np.linspace(offset - extent, offset + extent, 241) if curved else np.r_[angles, angles[0]]
    )
    grid = sorted({*ticks, hi}) if curved else ticks
    if "band" in z:
        for i in range(1, len(grid), 2):
            b.add(
                "bands",
                np.vstack([xy(theta, radius(grid[i])), xy(theta[::-1], radius(grid[i - 1]))]),
                fill=z["band"],
            )
    for v in grid:
        b.add(
            "grid",
            xy(theta, radius(v)),
            colour=z["grid_colour"],
            linewidth=z["grid_width"],
            linetype=z["grid_type"],
        )
    for t in angles:
        b.add(
            "axes",
            xy(np.array([t, t]), np.array([0, r])),
            colour=z["axis_colour"],
            linewidth=z["axis_width"],
            linetype=z["axis_type"],
        )
    if not circle:
        for t in (offset - s.span / 2, offset + s.span / 2):
            b.add(
                "boundaries",
                xy(np.array([t, t]), np.array([0, r])),
                colour=z["axis_colour"],
                linewidth=z["axis_width"],
            )
    rows = []
    for k in keys:
        scores = s.radar.loc[k].to_numpy(dtype=float)
        pts = xy(angles, radius(scores))
        line = np.vstack([pts, pts[0]]) if circle else pts
        tips = []
        for (x, y), a, value, t in zip(pts, s.radar.columns, scores, angles):
            rows.append(
                {
                    "x": x,
                    "y": y,
                    "series": k,
                    "axis": a,
                    "value": value,
                    "angle": t,
                    "colour": cols[k],
                }
            )
            tips.append(f"{titles[k]} / {a}\n{s.stat}: {value:.5g}")
        if area:
            b.add("area", line, series=k, fill=fillcols[k], alpha=z["fill_alpha"])
        b.add("lines", line, series=k, colour=cols[k], linewidth=z["line_width"])
        b.add(
            "points",
            pts,
            series=k,
            colour=cols[k],
            tooltip=tips,
            size=z["point_size"],
            label=titles[k],
        )
    b.points = pd.DataFrame(rows)
    spoke = 0 if circle else offset - s.span / 2
    for v in ticks:
        pad = 0.05 * radii[-1]
        inset = min(0.08 * r, 0.03 * radii[-1])
        pos = xy(spoke, min(radius(v), r - inset) if circle and s.layout == "root" else radius(v))
        pos += (
            np.array([0.035 * r, 0]) if circle else [-pad * math.cos(spoke), pad * math.sin(spoke)]
        )
        b.add(
            "ticks",
            pos,
            label=f"{v:.5g}",
            size=z["tick_size"],
            colour=z["metric_label_colour"],
            hjust=0 if circle else 0.5,
        )


def build(s, config, theme, channels, scales, updates, labs, data, overlays):
    z = {
        "label_colour": "white",
        "border_width": 0.55,
        "line_width": 0.65,
        "point_size": 2,
        "fill_alpha": 0.04,
        "radar_radius": 1,
        "orientation": "auto",
        "polar_grid": "auto",
        "label_angle": 0,
        "label_face": "bold",
        "label_lineheight": 1.2,
        "label_hjust": 0.5,
        "label_vjust": 0.5,
        "metric_label_size": 3,
        "min_label_size": 1.5,
        "margin": "all",
        "show_metric_labels": False,
        "label_format": "name" if s.layout == "root" else "root",
    }
    z.update(theme)
    z.update(config)
    if z["polar_grid"] == "auto":
        z["polar_grid"] = theme.get("polar_grid", "auto")
    explicit = config.get("sunburst_radii") is not None or config.get("inner_radius") is not None
    z.setdefault("radar_gap", 0 if explicit else z.get("gap", 0) * z["radar_radius"])
    for k in (
        "label_size",
        "metric_label_size",
        "min_label_size",
        "label_lineheight",
        "point_size",
        "radar_radius",
    ):
        if number(z[k], k) <= 0:
            raise ValueError(f"{k} must be positive")
    for k in ("line_width", "border_width", "grid_width", "axis_width", "radar_gap"):
        if number(z[k], k) < 0:
            raise ValueError(f"{k} must be nonnegative")
    if (
        not 0 <= number(z["fill_alpha"], "fill_alpha") <= 1
        or abs(number(z["label_angle"], "label_angle")) > 90
    ):
        raise ValueError("Invalid fill_alpha or label_angle")
    for k, allowed in {
        "orientation": ("auto", "inward", "horizontal"),
        "polar_grid": ("auto", "arc", "full"),
        "label_format": ("none", "parent", "root", "global", "name"),
    }.items():
        if z[k] not in allowed:
            raise ValueError(f"{k} must be one of {allowed}")
    if not isinstance(z["show_metric_labels"], bool):
        raise TypeError("show_metric_labels must be boolean")
    for key in (
        "grid_colour",
        "axis_colour",
        "label_colour",
        "metric_label_colour",
        "border_colour",
    ):
        z[key] = color(z[key])
    if not isinstance(z["label_family"], str):
        raise TypeError("label_family must be a string")
    _fontface(z["label_face"])
    radii = _radii(s, z, config)
    if config.get("inner_radius") is not None or overlays:
        s.inner_radius = radii[0]
        s.sunburst_radii = tuple(radii)
    offset = math.radians(s.rotation)
    legend = config.get("legend", "bottom" if z["preset"] == "report" else "right")
    if legend not in ("bottom", "right", "none", False):
        raise ValueError("Use legend='right', 'bottom' or 'none'")
    b = BuiltChart(s, z, labs, legend)
    outer = radii[-1]
    if overlays:
        from .overlays import add_overlays

        outer = max(outer, add_overlays(b, data, radii, overlays))
    if len(s.radar):
        _radar(b, radii, config, offset)
    _blocks(b, radii, config, channels, scales, updates, outer)
    order = [
        "bands",
        "grid",
        "axes",
        "boundaries",
        "metric_ring",
        "blocks",
        "borders",
        "overlays",
        "area",
        "lines",
        "points",
        "ticks",
        "metric_labels",
        "labels",
    ]
    b.primitives.sort(key=lambda i: order.index("overlays" if "overlay" in i else i["role"]))
    bounds = xy(np.linspace(offset - s.span / 2, offset + s.span / 2, 721), outer)
    bounds = np.vstack([bounds, [[0, 0]]])
    if z["polar_grid"] == "full" and len(s.radar):
        bounds = np.vstack([bounds, np.array([[-1, -1], [1, 1]]) * z["radar_radius"]])
    pad = outer * (0.035 if s.style == "circle" else 0.087)
    b.bounds = tuple(zip(bounds.min(axis=0) - pad, bounds.max(axis=0) + pad))
    if legend in (False, "none"):
        b.guides.clear()
    return b
