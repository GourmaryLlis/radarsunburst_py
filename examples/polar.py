"""Render the eight supported positions with python examples/polar.py OUTPUT [--html]."""

import argparse
from pathlib import Path

import radarsunburst as rs


def tickets(inner_radius=1.9, **options):
    return rs.radar_sunburst(
        rs.radar_tickets,
        hierarchy=["category", "issue", "detail"],
        stat="NA",
        inner_radius=inner_radius,
        sunburst_radii=[inner_radius + offset for offset in (0, 0.7, 1.35, 2.05)],
        blocks_colors=["#0E827A", "#434E8C", "#BC4D40", "#3B739F", "#7A597F"],
        legend="none",
        **options,
    )


def flower():
    return (
        tickets(inner_radius=1.25, radius="uniform")
        + rs.geom_flower(rs.aes(value="reply"), height=1.65, ylim=[0, 100], curvature=0.85)
        + rs.flower_manual(path=["Delivery", "Delay", "Local"], tip=0.4, bend=0.75)
        + rs.labs(
            title="Which issues get a quick reply?",
            subtitle="Each petal grows from the arc of its final sector.",
            caption="Length shows the share answered in one hour, on a scale from 0 to 100%.",
        )
    )


def bars_center():
    return (
        tickets()
        + rs.geom_polarbar(rs.aes(value="reply"), base_radius=0, ylim=[0, 100])
        + rs.labs(
            title="One-hour replies by category",
            subtitle="Each bar starts at the centre. Its length gives the reply rate.",
            caption="The first ring begins at 100%. Delivery reaches 85%.",
        )
    )


def bars_inner():
    return (
        tickets()
        + rs.geom_polarbar(rs.aes(value="solved"), base_radius=0.55, ylim=[0, 100])
        + rs.labs(
            title="One-day resolution by category",
            subtitle="Bars start on a small circle at radius 0.55.",
            caption="The scale runs from 0 to 100%. Delivery reaches 45%.",
        )
    )


def polarbar():
    return (
        tickets(inner_radius=1.25)
        + rs.geom_polarbar(stat="n", base_radius=-1, height=1.1, align_zero=True)
        + rs.labs(
            title="Ticket counts by final path",
            subtitle="Bars share a zero circle at the outermost ring.",
            caption="Other has 80 tickets. Its bar starts at the same radius as Local with 120.",
        )
    )


def polarstackbar():
    return (
        tickets(inner_radius=2.7, style="semicircle", orientation="inward")
        + rs.geom_polarstackbar(
            rs.aes(stack="solved"),
            stack_fills={"0": "#EBA447", "100": "#203453"},
            base_radius=0.7,
        )
        + rs.labs(
            title="Ticket counts by resolution time",
            subtitle="Navy counts tickets resolved within 24 hours. Amber counts the rest.",
            caption="Stacks start at radius 0.7. Their lengths give the total in each category.",
        )
    )


def polarlollipop():
    return (
        tickets(style="fan", fandegree=215, orientation="inward")
        + rs.geom_polarlollipop(
            rs.aes(length="solved"),
            base_radius=-1.15,
            height=1.35,
            size=3.5,
            linewidth=0.58,
            point_stroke=0.28,
            ylim=[0, 100],
        )
        + rs.labs(
            title="Which issues are resolved within 24 hours?",
            subtitle="Each stem starts at the same radius. Dot distances give the percentage solved.",
            caption="Local and overseas delays are separate groups. Other ends at the first ring.",
        )
    )


def _boxes(inner):
    # Drop the placeholder row for a pathway with no observed hit.
    d = rs.radar_enrichment.dropna(subset=["logFC"])
    return (
        rs.radar_sunburst(
            d,
            hierarchy="system",
            stat="echofalse",
            radius="uniform",
            inner_radius=2.8 if inner else 1.4,
            sunburst_radii=[2.8, 3.55] if inner else [1.4, 2.15],
            legend="none",
        )
        + rs.sunburst_text_manual(path="Cell junctions", label="Cell\njunctions")
        + rs.geom_polarboxplot(
            rs.aes(value="logFC"),
            base_radius=0.55 if inner else -1,
            height=None if inner else 2.2,
            width=0.44,
            ylim=[-5, 5],
            linewidth=0.6,
            size=3,
            alpha=0.65,
        )
        + rs.labs(
            title="Log fold changes inside the ring"
            if inner
            else "Log fold changes outside the ring",
            subtitle="Each box spans the middle 50% of hits. The line inside marks the median.",
            caption="The radial scale runs from -5 to 5. Dots show outliers among 27 pathway hits.",
        )
    )


def boxes_inner():
    return _boxes(True)


def polarboxplot():
    return _boxes(False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--html", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    examples = (
        flower,
        bars_center,
        bars_inner,
        polarbar,
        polarstackbar,
        boxes_inner,
        polarboxplot,
        polarlollipop,
    )
    for example in examples:
        chart = example()
        chart.save(args.output / f"{example.__name__}.png", dpi=125)
        if args.html:
            chart.save(args.output / f"{example.__name__}.html")
