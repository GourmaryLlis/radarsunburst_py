"""Reproduce the five polar examples with python examples/polar.py OUTPUT [--html]."""

import argparse
from pathlib import Path

import radarsunburst as rs


def tickets(**options):
    return rs.radar_sunburst(
        rs.radar_tickets,
        hierarchy=["category", "issue", "detail"],
        stat="NA",
        inner_radius=1.9,
        sunburst_radii=[1.9, 2.6, 3.25, 3.95],
        blocks_colors=["#0E827A", "#434E8C", "#BC4D40", "#3B739F", "#7A597F"],
        legend="none",
        **options,
    )


def flower():
    return (
        tickets(radius="uniform")
        + rs.geom_flower(rs.aes(value="reply"), ylim=[0, 100], curvature=0.85)
        + rs.flower_manual(path="Delivery", tip=0.4, bend=0.75)
        + rs.geom_polarbar(rs.aes(value="solved"), ylim=[0, 100], height=0.9, align_zero=False)
        + rs.labs(
            title="How quickly are tickets handled?",
            subtitle="Petals show replies within 1 hour. Outer bars show resolutions within 24 hours.",
            caption="Each length runs from 0 to 100%. The five categories have equal angular width.",
        )
    )


def polarbar():
    return (
        tickets()
        + rs.geom_polarbar(
            rs.aes(value="reply"), inner_out=True, outer_out=False, height=0.9, ylim=[0, 100]
        )
        + rs.geom_polarbar(
            rs.aes(value="solved"), inner_in=True, outer_out=False, height=0.9, ylim=[0, 100]
        )
        + rs.geom_polarbar(stat="n", height=1.1, align_zero=True)
        + rs.labs(
            title="Three positions on one chart",
            subtitle="Inside, reply rates grow from the centre and resolution rates grow inward.",
            caption="Inner scales run from 0 to 100%. Outside, counts share a common zero radius.",
        )
    )


def polarstackbar():
    return (
        tickets(style="semicircle", orientation="inward")
        + rs.geom_polarstackbar(
            rs.aes(stack="solved"),
            stack_fills={"0": "#EBA447", "100": "#203453"},
            height=1.7,
            align_zero=False,
        )
        + rs.labs(
            title="Ticket counts by resolution time",
            subtitle="Navy counts tickets resolved within 24 hours. Amber counts the rest.",
            caption="Each stack starts at its branch's outer edge. Longer stacks mean more tickets.",
        )
    )


def polarlollipop():
    return (
        tickets(style="fan", fandegree=215, orientation="inward")
        + rs.geom_polarlollipop(
            rs.aes(value="solved"), height=1.35, size=3.5, linewidth=0.58, ylim=[0, 100]
        )
        + rs.labs(
            title="Which issues are resolved within 24 hours?",
            subtitle="Each stem starts at the same radius. Dot distances give the percentage solved.",
            caption="Local and overseas delays are separate groups. Other ends at the first ring.",
        )
    )


def polarboxplot():
    # Drop the placeholder row for a pathway with no observed hit.
    d = rs.radar_enrichment.dropna(subset=["logFC"])
    return (
        rs.radar_sunburst(
            d,
            hierarchy="system",
            stat="echofalse",
            radius="uniform",
            inner_radius=2.8,
            sunburst_radii=[2.8, 3.55],
            legend="none",
        )
        + rs.sunburst_text_manual(path="Cell junctions", label="Cell\njunctions")
        + rs.geom_polarboxplot(
            rs.aes(value="logFC"),
            inner_out=True,
            outer_out=False,
            width=0.44,
            ylim=[-5, 5],
            linewidth=0.6,
            size=3,
            alpha=0.65,
        )
        + rs.labs(
            title="Spread of log fold changes",
            subtitle="Each box spans the middle 50% of hits. The line inside marks the median.",
            caption="The radial scale runs from -5 to 5. Dots show outliers among 27 pathway hits.",
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--html", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for example in (flower, polarbar, polarstackbar, polarlollipop, polarboxplot):
        chart = example()
        chart.save(args.output / f"{example.__name__}.png", dpi=125)
        if args.html:
            chart.save(args.output / f"{example.__name__}.html")
