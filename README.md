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

## Installation

Python 3.10 or later. Native pandas, NumPy and Matplotlib, with optional Plotly.
No R installation or data downloads at plot time. After publication on PyPI, install with

```bash
python -m pip install "radarsunburst[interactive]"
```

For the development version, install from GitHub.

```bash
python -m pip install "radarsunburst[interactive] @ git+https://github.com/GourmaryLlis/radarsunburst_py.git"
```

Omit `[interactive]` for static output. From a local checkout, `python -m pip install .`
also works. The distribution is `radarsunburst`. Import `radarsunburst`
or its alias `radarsunburst_py`.

## First chart

```python
import radarsunburst as rs

p = rs.radar_sunburst(rs.radar_school, ["A", "B"], hierarchy="subject", orientation="horizontal")
p.save("classes.png")
```

Use `p.show()` for a window, `p.draw()` for a Matplotlib figure, or `p` as the
last expression in a notebook. Save as PDF or SVG by changing the extension.

## Add levels, reorder the roots and show rates

```python
import radarsunburst as rs

p = (
    rs.ggplot(rs.radar_tickets, rs.aes(
        hierarchy=["category", "issue", "detail"],
        metrics=["reply", "solved"], sunburst_alpha="solved",
    ))
    + rs.geom_radsun(style="semicircle", orientation="inward", radar_limits=[0, 100],
                     metric_labels=["Reply in 1 h", "Solved in 24 h"])
    + rs.order_root_manual(["Delivery", "Account", "Other", "Returns", "Billing"])
    + rs.sunburst_alpha_gradient(low=.1, high=1, name="Solved in 24 h (%)")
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

![Class scores by subject with uneven numbers of assessment items](https://raw.githubusercontent.com/GourmaryLlis/radarsunburst_py/main/docs/images/school.png)

## Compatibility and development

This is a native port of [R radarsunburst 0.7.1](https://github.com/GourmaryLlis/radarsunburst).
The 45 R export names are available in Python. Its lightweight `ggplot` syntax
builds a Python Chart. Arbitrary ggplot2 or plotnine layers cannot be added.
Fonts, tick placement, legends and exact pixels depend on the backend.
Numerical regression tests compare six layouts with output generated in R.

- [API, defaults and differences](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/API.md)
- [Build, verify and prepare a release](https://github.com/GourmaryLlis/radarsunburst_py/blob/main/docs/RELEASING.md)

Muyao Shen · MIT license for the code. OpenAI Codex assisted with the port,
examples, documentation and tests. External data sources retain their respective terms.
