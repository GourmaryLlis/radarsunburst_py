"""Reproduce the R 0.7.1 gallery. Run with --html for standalone Plotly copies."""

import re
import sys
from pathlib import Path

import radarsunburst as rs


def tickets():
    # One row per ticket. The average of 0/100 flags is a percentage.
    p = (
        rs.ggplot(
            rs.radar_tickets,
            rs.aes(
                hierarchy=["category", "issue", "detail"],
                metrics=["reply", "solved"],
                sunburst_alpha="solved",
            ),
        )
        + rs.geom_radsun(
            orientation="inward",
            style="semicircle",
            radius="count",
            radar_radius=1.65,
            radar_gap=0.1,
            sunburst_radii=[1.75, 2.52, 3.2, 3.8],
            radar_limits=[0, 100],
            ticks=[0, 25, 50, 75, 100],
            blocks_colors=["#19ADA1", "#EB8D38", "#96B865", "#778DE2", "#DB7097"],
            label_size=4.25,
            min_label_size=2.2,
            border_width=0.67,
            metric_labels=["Reply in 1 h", "Solved in 24 h"],
        )
        # Frame the shorter branches with the two deepest ones.
        + rs.order_root_manual(["Delivery", "Account", "Other", "Returns", "Billing"])
        + rs.order_layer1_manual("Account", ["Profile", "Login"])
        + rs.order_layer1_manual("Billing", ["Invoice", "Payment"])
        + rs.order_layer2_manual(["Delivery", "Delay"], ["Overseas", "Local"])
        + rs.sunburst_alpha_gradient(
            low=0.1,
            high=1,
            breaks=[10, 50, 95],
            labels=["10%", "50%", "95%"],
            name="Solved by block (24 h)",
        )
        + rs.theme_radsun_standard(base_size=12)
        + rs.labs(
            title="Which support queues fall behind?",
            subtitle="1,000 simulated tickets   /   Arc width shows share of all tickets",
            fill="Primary issue",
            colour="Tickets meeting target (%)",
            caption="Darker blocks have higher 24-hour resolution rates. Outer labels count tickets. Intl. = overseas.",
        )
    )
    labels = {}
    for i, n in enumerate(rs.radsun_extract(p, "nodes").itertuples(), 1):
        amount = f"{100 * n.global_proportion:.0f}%" if n.level == 1 else str(n.count)
        labels[f"path{i}"] = n.path
        labels[f"label{i}"] = n.label.replace("Overseas", "Intl.") + "\n" + amount
    return p + rs.sunburst_label_manual(**labels)


def enrichment():
    # Full-set scores repeat across rows. The display filter applies only to genes.
    p = (
        rs.ggplot(
            rs.radar_enrichment,
            rs.aes(
                hierarchy=["system", "pathway", "gene"],
                metrics=["score", "rich"],
                stat="first",
                sunburst_alpha=lambda d: d["logFC"].abs(),
            ),
        )
        + rs.geom_radsun(
            orientation="horizontal",
            radius="uniform",
            radar_limits=[0, 10],
            radar_radius=2.12,
            radar_gap=0.09,
            sunburst_radii=[2.21, 3.8, 5.25, 6.52],
            ticks=[0, 2.5, 5, 10],
            metric_fill=False,
            metric_labels=["−log10(P)", "Rich factor (%)"],
            metric_colors=["#004FA9", "#C33817"],
            blocks_colors=["#18AFA0", "#F69B36", "#7891E3", "#E97D9C", "#86B748"],
            label_colour="#102B40",
            border_width=0.64,
            label_size=4.6,
            min_label_size=2.4,
            line_width=1,
            point_size=2.7,
        )
        + rs.order_layer1_manual("Digestion", ["Saliva", "Protein uptake *"])
        + rs.sunburst_alpha_gradientn(
            [0.1, 0.72, 1],
            values=[0, 0.38, 1],
            breaks=[2.1, 2.7, 4],
            labels=["2.1", "2.7", "4.0"],
            name="Mean |log2 FC|",
            na_value=1,
        )
        + rs.sunburst_fill_manual(path=["Development", "Axon guidance"], fill="#E8EDF2")
        + rs.theme_radsun_standard(base_size=14)
        + rs.labs(
            title="Immune pathways stand out in lung tumours",
            subtitle="KEGG enrichment    /    60 matched tissue pairs    /    5 significant subcategories",
            colour="Subcategory metrics",
            fill="Subcategory",
            caption="GSE19804    /    * Pathway BH q < 0.05.    Darker blocks show larger absolute changes.\nOuter ring: 27 hits with |log2 fold change| ≥ 2.    Grey indicates no qualifying hit.",
        )
    )
    labels = {}
    for i, n in enumerate(rs.radsun_extract(p, "nodes").itertuples(), 1):
        labels[f"path{i}"] = n.path
        labels[f"size{i}"] = [4.9, 4.25, 4.1][n.level - 1]
        if n.level != 3:
            labels[f"label{i}"] = re.sub(r" ([A-Za-z])", r"\n\1", n.label, count=1)
    return p + rs.sunburst_text_manual(**labels)


def school():
    return (
        rs.ggplot(
            rs.radar_school,
            rs.aes(metrics=["A", "B"], hierarchy=["subject", "topic", "item"]),
        )
        + rs.geom_radsun(
            orientation="inward",
            style="semicircle",
            radar_radius=1.65,
            radar_limits=[0, 100],
            ticks=[0, 25, 50, 75, 100],
            metric_labels=["Class A", "Class B"],
        )
        + rs.theme_radsun_paper(base_size=12)
        + rs.labs(
            title="Where do the two classes differ?",
            subtitle="Mean score out of 100    /    Wider subjects contain more tasks",
            fill="Subject",
            colour="Mean score",
            caption="Read outwards from subject to topic to task. Service has no subgroups.",
        )
    )


def fan():
    # Compare reply and resolution rates on an open, rotated profile.
    return (
        rs.ggplot(
            rs.radar_tickets,
            rs.aes(
                hierarchy=["category", "issue"],
                metrics=["reply", "solved"],
                sunburst_alpha="reply",
                sunburst_fill=lambda d: d["reply"] - d["solved"],
                sunburst_color="solved",
            ),
        )
        + rs.geom_radsun(
            style="fan",
            fandegree=140,
            rotation=35,
            orientation="inward",
            radar_limits=[0, 100],
            label_colour="black",
            border_width=1,
        )
        + rs.sunburst_color_gradient2(
            name="Solved (%)", low="red", mid="#B3B3B3", high="blue", midpoint=70
        )
        + rs.sunburst_fill_gradient2(name="Difference", low="skyblue", mid="white", high="orange")
        + rs.sunburst_alpha_gradient(low=0.1, high=1, name="Reply (%)")
        + rs.theme_radsun_standard()
    )


if __name__ == "__main__":
    folder = Path(__file__).resolve().parents[1] / "docs" / "images"
    folder.mkdir(parents=True, exist_ok=True)
    for example in (tickets, enrichment, school, fan):
        chart = example()
        chart.save(
            folder / f"{example.__name__}.png",
            figsize=(11.6, {enrichment: 10.2, fan: 8.5}.get(example, 5.95)),
            dpi=200,
        )
        if "--html" in sys.argv:
            chart.save(folder / f"{example.__name__}.html")
