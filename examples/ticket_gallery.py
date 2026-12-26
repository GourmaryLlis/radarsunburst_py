"""Run python examples/ticket_gallery.py OUTPUT.png to redraw the README figure."""

import argparse
from math import degrees
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import to_hex, to_rgb
from matplotlib.lines import Line2D

import radarsunburst as rs

INK = "#19324B"
MUTED = "#536B80"
COLORS = ["#10897E", "#4270C4", "#8863B7", "#DB6152", "#DB912C"]
KEYS = ["category", "issue", "detail"]
DATA = rs.radar_tickets


def ticket_plot(data=DATA, keys=KEYS, hole=1.35, band=0.76):
    plot = rs.ggplot(data, rs.aes(hierarchy=keys, metrics="solved")) + rs.geom_radsun(
        stat="NA",
        legend="none",
        inner_radius=hole,
        sunburst_radii=[hole + i * band for i in range(len(keys) + 1)],
        blocks_colors=COLORS,
        border_width=0.75,
        label_size=5.1,
        min_label_size=2.9,
        label_colour="white",
        label_format="name",
        orientation="inward",
    )
    palette = dict(zip(DATA.category.unique(), COLORS))
    for node in rs.radsun_extract(plot, "nodes").itertuples():
        angle = (90 - degrees(node.midpoint)) % 180 - 90
        if node.level > 1:
            tint = 0.53 if node.level == 2 else 0.74
            rgb = to_rgb(palette[node.root])
            fill = to_hex([v + (1 - v) * tint for v in rgb])
            plot += rs.sunburst_fill_manual(path=node.path, fill=fill)
        plot += rs.sunburst_text_manual(
            path=node.path, angle=angle, color=INK if node.level > 1 else "white"
        )
    return plot


def panels():
    # Keep terminal groups in their original order, but give each the same depth in A.
    flat = DATA.assign(topic=DATA.detail.fillna(DATA.issue).fillna("General"))
    rim = ticket_plot(flat, ["category", "topic"], hole=1.4, band=0.95)
    outer = ticket_plot()
    inner = ticket_plot(hole=3.35, band=0.68)
    petals = rs.geom_flower(
        rs.aes(value="solved"),
        levels="all",
        allow_overlap=False,
        height=2.35,
        curvature=0.96,
        bend=0.45,
        linewidth=0.56,
        alpha=0.77,
        ylim=(0, 100),
    )
    yield "Outer petals", "Resolved in 24 h by topic", rim + petals
    yield "Exposed petals", "Every ring, without overlap", outer + petals
    yield (
        "Bars from the centre",
        "One-hour replies by category",
        inner + rs.geom_polarbar(rs.aes(value="reply"), base_radius=0, width=0.86, ylim=(0, 100)),
    )
    yield (
        "Bars from an inner circle",
        "One-hour replies by category",
        inner
        + rs.geom_polarbar(rs.aes(value="reply"), base_radius=1.15, width=0.86, ylim=(0, 100)),
    )
    yield (
        "Bars from the rim",
        "Resolved in 24 h by path",
        outer
        + rs.geom_polarbar(
            rs.aes(value="solved"),
            base_radius=-1,
            height=1.85,
            width=0.8,
            ylim=(0, 100),
            zero_linewidth=0.52,
            zero_color="#7B8DA2",
        ),
    )
    # Independent simulated measurements. The original tickets still set sector angles.
    sample = pd.read_csv(Path(__file__).with_name("ticket_hours.csv"))
    hours = sample.melt(id_vars=KEYS, value_name="hours")
    box = {"df": hours, "color": INK, "linewidth": 0.57, "alpha": 0.85, "size": 3, "ylim": (0, 48)}
    yield (
        "Outer boxplots",
        "Resolution time by path (h)",
        outer
        + rs.geom_polarboxplot(
            rs.aes(value="hours"), base_radius=-1, height=2.75, width=0.54, **box
        ),
    )
    yield (
        "Inner boxplots",
        "Resolution time by category (h)",
        inner + rs.geom_polarboxplot(rs.aes(value="hours"), base_radius=0.54, width=0.46, **box),
    )
    yield (
        "Outer lollipops",
        "Resolved in 24 h by path",
        outer
        + rs.geom_polarlollipop(
            rs.aes(length="solved"),
            base_radius=-1,
            height=1.9,
            ylim=(0, 100),
            size=6,
            point_color="white",
            point_stroke=0.7,
            linewidth=1.05,
            color=INK,
            zero_color="#7B8DA2",
            zero_linewidth=0.52,
        ),
    )


def render(path):
    fig = plt.figure(figsize=(12, 21), facecolor="white")
    for i, (title, subtitle, plot) in enumerate(panels()):
        row, col = divmod(i, 2)
        x, y = 0.26 + col * 0.48, 0.976 - row * 0.247
        fig.text(x, y, f"{chr(65 + i)}   {title}", ha="center", size=18, weight="bold", color=INK)
        fig.text(x, y - 0.017, subtitle, ha="center", size=13.5, color=MUTED)
        ax = fig.add_axes([x - 0.222, y - 0.226, 0.444, 0.205])
        plot.draw(ax=ax)
        if row == 0:
            ax.set_xlim(-5.25, 5.85)
            ax.set_ylim(-5.95, 5.15)
        if not col and row:
            fig.add_artist(Line2D([0.048, 0.952], [y + 0.021] * 2, color="#D8E2EB", lw=1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=185)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    render(parser.parse_args().output)
