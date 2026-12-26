# radarsunburst for Python

**Which categories are large, how do they perform, and what is inside each one?**
A radar profile compares numerical measures across categories. Its spokes sit at
the midpoints of the matching arcs. The surrounding rings break each category
down into smaller parts, even when some branches end early.

In the gallery, full circles use horizontal labels. On fans and semicircles the bottom of each sector label faces the centre.
Use one row per counted observation. Examples include support tickets with
response targets, product orders with delivery times, or assessment items with
scores for two classes. Use comparable units on the radar and keep axis order
fixed across charts. Read individual points for values. Reordering axes or
changing sector widths can change polygon area without changing the scores.

![Support tickets with unequal shares, different branch depths and two service targets](https://raw.githubusercontent.com/GourmaryLlis/radarsunburst_py/main/docs/images/tickets.png)

Delivery accounts for 32% of these simulated tickets. The blue point shows
that 85% received a reply within one hour. Only 45% were solved in a day.
The outer labels show counts. A darker block means more of its tickets met
the resolution target.

## Eight views of the same ticket queue

![Eight ticket charts in four rows pairing two petal layouts, centre and inner bars, outer bars and boxes, then inner boxes and outer lollipops](https://raw.githubusercontent.com/GourmaryLlis/radarsunburst_py/main/docs/images/ticket-layouts.png)

*Sector width counts 1,000 simulated tickets across five categories. A and B show
24-hour resolution rates on a common rim and on exposed arcs at each depth.
C and D compare one-hour reply rates from two starting radii. E and H show the
same resolution rates as bars and lollipops. F and G use 132 supplemental
simulated resolution times, grouped by path and by category respectively.*

[Reproduce the figure](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/examples/ticket_gallery.py)
with the [supplemental hours table](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/examples/ticket_hours.csv).

## Installation

Python 3.10 or later. Native pandas, NumPy and Matplotlib, with optional Plotly.
The package runs without R and includes its example datasets. Install or
upgrade to version 0.2.0 or later for petals and polar layers.

```bash
python -m pip install --upgrade "radarsunburst[interactive]>=0.2.0"
```

Omit `[interactive]` for static output. From a local checkout, `python -m pip install .`
also works. The distribution is `radarsunburst`. Import `radarsunburst`
or its alias `radarsunburst_py`.

## First chart

```python
import radarsunburst as rs

p = rs.ggplot(
    rs.radar_tickets, rs.aes(metrics=["reply", "solved"], hierarchy="category")
) + rs.geom_radsun(style="semicircle", orientation="inward", ylim=[0, 100])
p.save("tickets.png")
```

Use `p.show()` for a window, `p.draw()` for a Matplotlib figure, or `p` as the
last expression in a notebook. Save as PDF or SVG by changing the extension.

## Add levels, reorder the roots and show rates

```python
import radarsunburst as rs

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
        style="semicircle",
        orientation="inward",
        radar_limits=[0, 100],
        metric_labels=["Reply in 1 h", "Solved in 24 h"],
    )
    + rs.order_root_manual(["Delivery", "Account", "Other", "Returns", "Billing"])
    + rs.sunburst_alpha_gradient(low=0.1, high=1, name="Solved in 24 h (%)")
    + rs.theme_radsun_standard()
    + rs.labs(title="Which support queues fall behind?", fill="Issue")
)
p.save("tickets.svg")
print(rs.radsun_extract(p, "nodes")[["path", "count", "degrees"]])
print(p.build().summary.radar)
```

```python
# With the interactive extra
p.save("tickets.html")
fig = p.to_plotly()
fig.show()
```

Hover over a block to see its count, path and shares. Click a radar series in
the legend to hide or restore it. The sector swatches are reading keys.

## Use petals and bars with the same ticket data

Each petal grows from the exposed arc of a sector. Its length shows the
percentage of tickets on that path answered within an hour. The bars grow
from a small circle inside the sunburst and show the percentage solved
within a day for each category. Both scales run from 0 to 100%.

```python
import radarsunburst as rs

p = (
    rs.ggplot(rs.radar_tickets, rs.aes(hierarchy=["category", "issue", "detail"]))
    + rs.geom_radsun(stat="NA", inner_radius=1.6)
    + rs.geom_flower(rs.aes(value="reply"), ylim=[0, 100], height=1.3)
    + rs.flower_manual(path=["Delivery", "Delay", "Local"], bend=0.7, curvature=0.9)
    + rs.geom_polarbar(rs.aes(value="solved"), base_radius=0.45, ylim=[0, 100])
)
p.save("ticket-rates.png")
print(rs.radsun_extract(p, "overlays")[["geom", "path", "value", "baseline"]])
```

Use `base_radius=0` for bars starting at the centre and a positive radius
for an inner circle. Outer bars, lollipops and boxes default to
`base_radius=-1`. Set `-1.2` to leave a gap of 0.2. Stacks require an
inner circle. A dashed zero line appears by default for aligned or lifted
outer marks. Set `zero_line=False` to hide it.

All five layers accept `df=` for a separate table matched by path. Map
style columns and choose each statistic independently, or supply values by
list or full path. The [CSV example](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/examples/visits.py) reads
[180 visits](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/examples/visits.csv) and draws a radar profile and all eight
layouts. From a repository checkout, run `python examples/visits.py output` to save nine PDFs. The
[API guide](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/API.md#petals-and-polar-layers) covers the allowed
positions, mappings, statistics and path controls.
Run `python examples/polar.py output` in an installed checkout to save all
eight examples as PNGs. Add `--html` for interactive copies.

## Enrichment example

![Five subcategories with two pathways each and an outer ring of filtered gene hits](https://raw.githubusercontent.com/GourmaryLlis/radarsunburst_py/main/docs/images/enrichment.png)

Each first-level sector has equal width here. The blue line is −log10 of the
raw enrichment P value and the red line is the rich factor in percent. Read
the two quantities separately. The grey branch has no hit passing the display
filter. The 27 hits represent 21 distinct genes. The enrichment scores were
computed before filtering. See [data, thresholds and sources](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/DATA.md).

The [rotated fan](https://raw.githubusercontent.com/GourmaryLlis/radarsunburst_py/main/docs/images/fan.png)
uses inward labels. Its border shows resolution rate, fill shows the gap between
reply and resolution rates, and opacity shows reply rate.

## Reproduce the gallery

Run `python examples/gallery.py --html` from an installed checkout with Plotly.
The [full examples](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/examples/gallery.py)
write four high-resolution PNGs and four standalone HTML files to `docs/images/`.
Leave out `--html` for static images only.

## Compatibility and development

This is a native port of [R radarsunburst](https://github.com/GourmaryLlis/radarsunburst).
Its lightweight `ggplot` syntax builds a Python Chart. Arbitrary ggplot2 or
plotnine layers cannot be added.
Fonts, tick placement, legends and exact pixels depend on the backend.
Numerical regression tests compare six layouts with output generated in R.

- [API, defaults and differences](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/API.md)
- [Build, verify and prepare a release](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/RELEASING.md)

Muyao Shen · MIT license for the code. OpenAI Codex assisted with the port,
examples, documentation and tests. External data sources retain their respective terms.
