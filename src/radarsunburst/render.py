"""Matplotlib adapter for the common geometry."""

from matplotlib.font_manager import fontManager
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle

from .rules import rgba_with_opacity

MM = 72 / 25.4
LINES = {
    "solid": "-",
    "dashed": "--",
    "dotted": ":",
    "dotdash": "-.",
    "longdash": (0, (6, 3)),
    "twodash": (0, (5, 2, 2, 2)),
    "blank": "none",
}
SHAPES = {19: "o", 1: "o", 18: "D", 15: "s"}


def _justify(x, vertical=False):
    a, b, c = ("bottom", "center", "top") if vertical else ("left", "center", "right")
    if isinstance(x, str):
        if x in ("center", "centre", "middle"):
            return b
        if x in (a, "inward"):
            return a
        if x in (c, "outward"):
            return c
        raise ValueError(f"Unknown text alignment {x!r}")
    return a if x < 0.33 else c if x > 0.67 else b


def _family(requested):
    if requested:
        return requested
    available = {font.name for font in fontManager.ttflist}
    for font in ("Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "SimHei"):
        if font in available:
            return ["DejaVu Sans", font]
    return "DejaVu Sans"


def _legends(fig, b, ink, x, top, bottom, family, scale):
    if not b.guides:
        return
    h = fig.get_figheight() * 72
    count = sum(2 + len(items) for _, items in b.guides.values())
    size = min(b.style["base_size"] * 0.85 * scale, h * (top - bottom) / count / 1.45)
    if b.legend == "bottom":
        size = min(10 * scale, b.style["base_size"] * 0.8)
    gap = size * 1.65 / h
    y = (top + bottom) / 2 + gap * count / 2 - gap * 0.55
    for j, (key, (title, items)) in enumerate(b.guides.items()):
        if b.legend == "bottom":
            x = 0.04 + 0.92 * j / len(b.guides)
            y = bottom - 0.028
        fig.text(
            x, y, title, fontsize=size * 1.05, weight="bold", family=family, color=ink, va="center"
        )
        y -= gap * 1.2
        w = size / fig.get_figwidth() / 72
        for label, value in items:
            if key == "series":
                artist = Line2D(
                    [x, x + 1.55 * w],
                    [y, y],
                    marker=SHAPES[b.style["shape"]],
                    color=value,
                    markersize=size * 0.42,
                    linewidth=size * 0.14,
                    transform=fig.transFigure,
                )
            else:
                artist = Rectangle(
                    (x + 0.15 * w, y - 0.32 * gap),
                    1.18 * w,
                    0.64 * gap,
                    facecolor=ink
                    if key == "alpha"
                    else "none"
                    if key == "sunburst_colour"
                    else value,
                    edgecolor=value if key == "sunburst_colour" else "none",
                    lw=1.6,
                    alpha=value if key == "alpha" else 1,
                    transform=fig.transFigure,
                )
            fig.add_artist(artist)
            fig.text(x + 2 * w, y, str(label), fontsize=size, family=family, color=ink, va="center")
            y -= gap
        y -= 0.8 * gap


def draw(b, ax, figsize, dpi):
    from matplotlib import pyplot as plt

    z = b.style
    bg = z["border_colour"] if z["preset"] in ("night", "paper") else "white"
    ink = z["metric_label_colour"]
    family = _family(z["label_family"])
    (x0, x1), (y0, y1) = b.bounds
    ratio = (y1 - y0) / (x1 - x0)
    side = b.legend == "right" and b.guides
    bottom_legend = b.legend == "bottom" and b.guides
    own = ax is None
    if own:
        w = 11.6
        h = max(5.8, min(14, ratio * (8.9 if side else 10.8) + 1.4))
        if bottom_legend:
            h += 1.55
        fig = plt.figure(figsize=figsize or (w, h), dpi=dpi, facecolor=bg)
        w, h = fig.get_size_inches()
        scale = min(1.0, w / 11.6)
        top = (
            1
            - (0.24 + 0.42 * bool(b.labs.get("title")) + 0.32 * bool(b.labs.get("subtitle")))
            * scale
            / h
        )
        bottom = (0.24 + 0.22 * len(b.labs.get("caption", "").splitlines())) * scale / h
        if bottom_legend:
            bottom += (2 + max(len(items) for _, items in b.guides.values())) * 0.23 * scale / h
        right = 0.76 if side else 0.98
        ax = fig.add_axes([0.02, bottom, right - 0.02, top - bottom])
        size = z["base_size"] * scale
        if b.labs.get("title"):
            fig.text(
                0.038,
                1 - 0.16 * scale / h,
                b.labs["title"],
                fontsize=size * 1.56,
                weight="bold",
                color=ink,
                va="top",
                family=family,
            )
        if b.labs.get("subtitle"):
            fig.text(
                0.038,
                1 - (0.2 + 0.4 * bool(b.labs.get("title"))) * scale / h,
                b.labs["subtitle"],
                fontsize=size * 0.98,
                color=ink,
                va="top",
                family=family,
            )
        if b.labs.get("caption"):
            fig.text(
                0.038,
                0.1 * scale / h,
                b.labs["caption"],
                fontsize=size * 0.79,
                color=ink,
                va="bottom",
                family=family,
            )
        _legends(fig, b, ink, right + 0.013, top, bottom, family, scale)
    else:
        fig = ax.figure
        if b.labs.get("title"):
            ax.set_title(b.labs["title"], color=ink)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_axis_off()
    pos = ax.get_position()
    unit = fig.get_figwidth() * pos.width / (x1 - x0)
    extent = max(abs(x0), abs(x1), abs(y0), abs(y1))
    scale = min(1, unit * 2 * extent / 8)
    for i, item in enumerate(b.primitives):
        role = item["role"]
        pts = item["xy"]
        col = item.get("colour", "none")
        width = item.get("linewidth", 0) * MM * scale
        line = LINES[item.get("linetype", "solid")]
        layer = i + 1
        if "overlay" in item:
            col = rgba_with_opacity(col, item["alpha"])
        if "marker" in item:
            ax.plot(
                *pts.T,
                linestyle="none",
                marker={"circle": "o", "diamond": "D", "square": "s", "triangle": "^"}[
                    item.get("shape", "circle")
                ],
                markerfacecolor=rgba_with_opacity(item["marker"], item["alpha"]),
                markeredgecolor=col,
                markeredgewidth=width,
                markersize=item["size"] * MM * scale,
                zorder=layer,
            )
        elif "fill" in item:
            ax.add_patch(
                Polygon(
                    pts,
                    facecolor=rgba_with_opacity(item["fill"], item.get("alpha", 1)),
                    edgecolor=col if width else "none",
                    linewidth=width,
                    linestyle=line,
                    joinstyle="round",
                    zorder=layer,
                )
            )
        elif role == "points":
            ax.plot(
                *pts.T,
                linestyle="none",
                marker=SHAPES[z["shape"]],
                color=col,
                markerfacecolor=bg if z["shape"] == 1 else col,
                markersize=item["size"] * MM * scale,
                zorder=layer,
            )
        elif "label" in item:
            face = item.get("face", "plain")
            ax.text(
                *pts[0],
                item["label"],
                rotation=item.get("angle", 0),
                rotation_mode="anchor",
                ha=_justify(item.get("hjust", 0.5)),
                va=_justify(item.get("vjust", 0.5), True),
                color=col,
                alpha=item.get("alpha", 1),
                fontsize=item["size"] * MM * scale,
                weight="bold" if "bold" in face else "normal",
                style="italic" if "italic" in face else "normal",
                linespacing=item.get("lineheight", 1.2),
                family=item.get("family") or family,
                zorder=layer,
            )
        elif width:
            ax.plot(*pts.T, color=col, linewidth=width, linestyle=line, zorder=layer)
    return fig
