"""Plot one radar profile and the eight outward layouts from a CSV.

Run python examples/visits.py output [--html] from the checkout.
The example observations are simulated. One row represents one visit.
"""

import argparse
from pathlib import Path

import pandas as pd

import radarsunburst as rs

# 1. Read the observations and identify the root and station columns.
visits = pd.read_csv(Path(__file__).with_name("visits.csv"))
mapping = rs.aes(hierarchy=["region", "station"], metrics="score")
plot = rs.ggplot(visits, mapping)

# Use the centre for the score profile or reserve it for a polar layer.
radar = plot + rs.geom_radsun(inner_radius=2, ylim=(0, 100))
base = plot + rs.geom_radsun(stat="NA", inner_radius=2, legend="none")
score = rs.aes(value="score")

# 2. Add one layer at a time. Each chart starts from the same observations.
# A region has three rounds, including where the station column is empty.
petals = (
    rs.ggplot(visits, rs.aes(hierarchy=["region", "round"]))
    + rs.geom_radsun(stat="NA", inner_radius=0.8, legend="none")
    + rs.geom_flower(score, levels="all", allow_overlap=False, height=1.6, ylim=(0, 100))
    + rs.flower_manual(path=["North", "2"], tip=0.65)
)

# Inner bars use one mean per region. Choose the starting radius explicitly.
centre = base + rs.geom_polarbar(score, base_radius=0, ylim=(0, 100))
inner = base + rs.geom_polarbar(score, base_radius=0.45, ylim=(0, 100))

# Outer bars use terminal paths. South and Hill end at the first ring.
outer = base + rs.geom_polarbar(
    score, base_radius=-1.1, align_zero=True, zero_color="#7B8794", height=1.2, ylim=(0, 100)
)

# Count early and late visits separately, then place the segments end to end.
stacks = base + rs.geom_polarstackbar(
    rs.aes(stack="shift"),
    base_radius=0.4,
    stack_fills={"Early": "#177B8A", "Late": "#D89346"},
)

# Use the raw scores to compute one box per region or per terminal path.
inside_boxes = base + rs.geom_polarboxplot(score, base_radius=0.35, ylim=(0, 100))
outside_boxes = base + rs.geom_polarboxplot(
    score, base_radius=-1.15, height=1.8, width=0.48, ylim=(0, 100)
)

# The sunburst keeps all visits. Stems summarise only early visits.
# A separate CSV with matching paths can replace this filtered DataFrame.
early = visits.loc[visits["shift"] == "Early"]
dots = base + rs.geom_polarlollipop(
    rs.aes(length="score", size="score", point_fill="score"),
    df=early,
    stat="mean",
    style_stat={"size": lambda values: len(values) ** 0.5, "point_fill": "max"},
    base_radius=-1.2,
    align_zero=False,
    height=1.4,
    linewidth=0.5,
    point_stroke=0.2,
    shape={"North/N1": "diamond"},
    ylim=(0, 100),
)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--html", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    charts = {
        "radar": radar,
        "petals": petals,
        "centre": centre,
        "inner": inner,
        "outer": outer,
        "stacks": stacks,
        "inside_boxes": inside_boxes,
        "outside_boxes": outside_boxes,
        "dots": dots,
    }
    for name, chart in charts.items():
        chart.save(args.output / f"{name}.pdf")
        if args.html:
            chart.save(args.output / f"{name}.html")
