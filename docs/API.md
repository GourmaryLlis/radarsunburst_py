# Python API

All snippets use `import radarsunburst as rs`. Pass column names as strings.
Use lists in place of R vectors and dictionaries for named values. Supply a
nonempty pandas DataFrame with unique, nonempty string column names.

## Assemble or inspect a chart

```python
import radarsunburst as rs

d = rs.radar_tickets
p = rs.radar_sunburst(
    d, ["reply", "solved"], hierarchy=["category", "issue"], radar_limits=[0, 100]
)
q = rs.ggplot(
    d, rs.aes(metrics=["reply", "solved"], hierarchy=["category", "issue"])
) + rs.geom_radsun(radar_limits=[0, 100])
assert p.build().summary.radar.equals(q.build().summary.radar)
```

- `ggplot(data, mapping)` starts a chart. Add exactly one `geom_radsun()`.
  Layer settings take precedence over the parent. Use `aes()` for metrics,
  hierarchy, stat, sector channels and shared `polar_value` or `polar_stack`
  mappings. Put fixed style settings on the layer.
  Each `+` returns a new chart. Validation of the input and paths occurs at build time.
- `radar_sunburst()` constructs the same chart in one call. Its third positional
  argument is `group`. Always name `hierarchy=` to avoid ambiguity.
- `radar_sunburst_data()` computes the numerical summary without drawing.
  `ggplot_build(p)` and `p.build()` include the effects of added rules.
  `radsun_extract(p, "summary")` returns a Summary with a radar matrix, angles,
  limits and nodes. Other choices are `"nodes"`, `"points"`, `"overlays"`
  and `"layers"`.
  Pass the built object to avoid recomputing. The layer index selects a
  zero-based frame in `built.data`. Each frame groups primitives with one role.
- `labs(title=..., subtitle=..., caption=..., colour=..., fill=..., alpha=...,
  sunburst_colour=...)` sets text. `colour` or `color` names the radar key.
  A scale's `name` takes precedence. Choose `legend="right"`, `"bottom"` or `"none"`.
- `p.draw()` returns a Matplotlib Figure. `p.draw(ax=ax)` draws just the panel
  and title on an existing Axes. `p.save("plot.pdf", figsize=(10, 8), dpi=300)`
  accepts Matplotlib save options. `p.show()` opens a plotting window.
- `radar_sunburstly(p, width=1060, height=800, text=lambda tip: tip)` or
  `p.to_plotly()` returns a Plotly figure. Text callbacks take and return one
  string per tooltip. Extra keyword arguments update Plotly layout.
  `p.save("plot.html")` uses Plotly's HTML writer.

## Numbers and geometry

List hierarchy columns from the root outwards. A missing or blank child ends
that row's path. A missing root or a gap followed by a child raises an error.
The order is never inferred. Repeated leaf names are safe under different parents.
Every row counts once, including duplicates. A row ending early reserves a gap
in the next ring. Counts and proportions stay unchanged by visual overrides.

Each metric column produces one profile. Its point on a spoke is a summary
of that root's rows. Numeric values must be finite. Choose a missing-data
policy before plotting. By default `stat="mean"`. Further choices are
`median`, `min`, `max`, `sum`, `first`, `last`, `mode` (first tie),
`n`, `n_distinct`, `var`, `sd`, `se`, `cv`, `mad`, `iqr`, `range`,
`rms`, `trimmed_mean` (10% per tail), `geometric_mean`, `harmonic_mean`,
`q1`, `q3` and `p0` through `p100`. Aliases include `variance`, `std`,
`stdev`, `sem` and `count`. Sample variance uses n−1. An undefined statistic
raises an error with the root and metric. A callable must return one finite number.

```python
d = rs.radar_tickets
p = rs.radar_sunburst(d, "reply", hierarchy=["category", "issue"], stat="NA")
custom = p + rs.algorithm_radar_manual(lambda x, root, metric, data: x.max())
fixed = p + rs.scale_radar_manual(
    {"Delivery": 70, "Account": 80, "Billing": 90, "Other": 85, "Returns": 92}
)
print(fixed.build().summary.radar)
```

`None` and `"NA"` leave an empty centre. The last manual algorithm or score
rule replaces the statistic except for `"echofalse"`, which hides the radar
and starts the sunburst at zero by default. Multi-series input uses a dictionary
of dictionaries keyed first by series, then by root, or a DataFrame keyed by
the root column.
Callbacks receive a NumPy vector. The optional named parameters `root`,
`metric` and `data` supply the current category, column and matching rows.

- `style="circle"` needs at least three roots for a profile. `"semicircle"` and
  `"fan"` need two. Open profiles omit the closing edge and filled area.
  `fandegree` defaults to 120 and must lie strictly between 0 and 360. Use
  either this or the older `fan_angle` (up to 180). `rotation` is clockwise
  in degrees. Extracted start, end and midpoint angles use clockwise radians
  from twelve o'clock. `degrees` is the sector width.
- `radius="count"` allocates root angles by row count. `"uniform"` gives equal
  root angles. Descendants follow counts within a parent. `root_order`,
  `group_order` and `branch_order` require complete orders. Branch keys are
  parent IDs from the nodes table. Manual order rules allow partial lists.
- `radar_limits` defaults to the score range with 5% padding. Constant scores
  receive at least one unit of padding. Explicit limits must contain all scores.
  Use `ylim=[0, 100]` as an alternative, or specify `ymin` and `ymax` separately.
  An omitted endpoint stays automatic. Choose one form per call. These are
  radial data values. The Cartesian display bounds follow the drawing.
  `ticks` controls labels. `polar_grid` accepts `"auto"`, `"arc"` and `"full"`.
- `inner_radius` sets the first sunburst boundary in plot units, even with
  `stat="echofalse"`. Choose a positive value for a radar or inner marks.
  A hidden radar also allows zero. In root mode the default radar fills
  that space, less any explicit `radar_gap`. An explicit `radar_radius`
  may be smaller. The radar and gap must fit within `inner_radius`.
  If you specify `sunburst_radii`, start the list at `inner_radius`.
- Explicit `group="series"` selects grouped mode. Each group has one mean
  profile on at least three evenly spaced metric axes. Use `group_colors`
  for profiles and `metric_ring=[1.05, 1.3]` with `show_metric_labels=True`
  for a separate labelled ring. Grouped mode uses raw data for automatic limits.

## Petals and polar layers

Add these layers after `geom_radsun()` or `radar_sunburst()`. They share the
chart's DataFrame and hierarchy. A local `aes(value=..., stack=...)` selects
columns or DataFrame callbacks. Use `polar_value` and `polar_stack` to share
mappings across layers. Local mappings take precedence.

```python
import pandas as pd
import radarsunburst as rs

d = pd.DataFrame(
    {
        "team": ["A"] * 5 + ["B"] * 5 + ["C"] * 5,
        "queue": ["chat", "phone", "chat", "phone", "chat"] * 3,
        "minutes": [2, 4, 6, 8, 24, 3, 5, 6, 7, 9, 1, 3, 4, 5, 7],
    }
)
base = rs.ggplot(d, rs.aes(hierarchy="team", polar_value="minutes")) + rs.geom_radsun(
    stat="NA", inner_radius=1.4
)
petals = (
    base
    + rs.geom_flower(stat="p75", ymax=10)
    + rs.flower_manual(path1="A", bend1=0.7, tip1=0.4, path2="C", fill2="teal")
)
bars = base + rs.geom_polarbar(base_radius=0, stat="median")
ring_bars = base + rs.geom_polarbar(base_radius=0.35)
outer_bars = base + rs.geom_polarbar()
stacks = base + rs.geom_polarstackbar(
    rs.aes(stack="queue"), base_radius=0.4, stack_fills={"chat": "teal", "phone": "orange"}
)
points = base + rs.geom_polarlollipop(size=3, ymax=12)
inner_boxes = base + rs.geom_polarboxplot(base_radius=0.4)
boxes = base + rs.geom_polarboxplot(coef=1.5, outliers=True, height=1.4, width=0.5)
print(rs.radsun_extract(boxes, "overlays")[["path", "lower", "middle", "upper"]])
```

| Layer | What each mark measures |
| --- | --- |
| `geom_flower` | One outward petal per exposed sector arc at the selected levels. The default statistic is the mean. |
| `geom_polarbar` | One annular bar per path. The default statistic is the mean. |
| `geom_polarstackbar` | One segment per observed `stack` group within each root. Values are summed by default. |
| `geom_polarlollipop` | A stem and dot at a path's statistic, by default its mean. |
| `geom_polarboxplot` | Sample quartiles, median and whiskers. Whiskers end at the most extreme observations within `coef` times the interquartile range of the box. |

If `value` is omitted, the first metric supplies the measurements. Without
a metric or value mapping, petals, bars, stacks and lollipops count rows.
Stacks require `stack`. Map `stack_fills` by group name to set segment colours.
Boxplots need numeric observations and accept `coef=1.5` and `outliers=True`.
Setting `outliers=False` also omits those points when computing automatic limits.
The other four layers accept the radar statistics listed above or a callable
taking the group's values. Optional named parameters `path`, `root`, `metric`
and `data` provide context.

Each layer has its own `ylim` or `ymin` and `ymax`. Automatic limits cover the
data and zero, without padding. When every value is zero the range is `[0, 1]`.
Limits must include the plotted values. Bars, stacks and lollipops require
nonnegative summaries and nonnegative lower bounds, including manual values.
Stacks require a zero lower bound and enough room for every cumulative total.
Bars and lollipops start at zero or the specified positive lower bound.
Petals and boxes accept signed data. Petal height is measured from `ymin`.

### Flower shape

Each petal grows from its sector's outer arc (`origin="rim"`). Two curved
sides start at the ends of the arc and meet at a single tip. The arc follows
the sector width. The tip's distance from that arc measures the statistic.

The default `levels="all"` includes exposed arcs at every depth. Use
`levels=1` for roots or a list of one-based depths such as `[1, 3]`.
With `allow_overlap=False`, each petal summarises rows ending at that path.
If some records continue into child sectors, the petal uses the free part of
the parent arc. A fully covered parent has no exposed arc. To draw a petal
over its children, select its level and set `allow_overlap=True`. The base
then spans the whole parent arc and its value includes all descendant rows.

`height=0.9` sets the available radial length in plot units. `width=1`
uses the full available arc. Reduce the width to add space between petals.
`curvature=0.65` controls how far the sides bow, `bend=0.55` moves the
bend along the radius, and `tip=0.5` centres the tip clockwise between the
ends of the base. Width and curvature must be positive and at most one.
Bend and tip range from zero to one.

### Bar, stack, lollipop and boxplot positions

All scales increase outwards. These are the supported starting positions.

| Layer | From centre | From inner circle | Outside sunburst |
| --- | --- | --- | --- |
| `geom_polarbar` | `base_radius=0` | `base_radius=0.4` | Default |
| `geom_polarstackbar` | — | Required, default radius is 25% of `inner_radius` | — |
| `geom_polarboxplot` | — | `base_radius=0.4` | Default |
| `geom_polarlollipop` | — | — | Only position |

Inner marks summarise all rows of each root. `inner_radius` on the chart
sets the first sunburst boundary. The layer's `base_radius` sets the
smaller circle where its scale begins and must be less than `inner_radius`.
Only plain bars may start at zero. Inner `height` defaults to the available
space, `inner_radius - base_radius`, and cannot exceed it.

Bars and boxes accept `inner_out` and `outer_out`. Setting `base_radius`
or `inner_out=True` selects the inner position. With no explicit radius,
`inner_out=True` starts bars at zero and boxes at 25% of `inner_radius`.
Add `outer_out=True` to draw both positions together. Use `show=False` to
hide a layer. Stacks and lollipops have a single position and reject the
two switches. Inward drawing is unsupported.

Outer marks group rows by their complete terminal path. By default
`align_zero=True` puts all outer groups on a common scale beyond the
deepest occupied ring. Set `align_zero=False` to attach each group to
its own branch. When rows end at a parent with children, they use the
free angular interval before the first child. Each row contributes to one
outer group. Stacks have no outer position and reject `align_zero`.
Outer `height` defaults to 0.55.
The default `width` is 0.8. Lollipop and outlier dots accept `size` in mm
with a default of 1.6.

### Customise and inspect marks

Use `show`, `fill`, `color` (also `colour` or `col`), `linewidth`, `linetype`,
`alpha`, `height` and `width` on a layer. For exceptions add `flower_manual`,
`polarbar_manual`, `polarstackbar_manual`, `polarlollipop_manual` or
`polarboxplot_manual` after that layer. Each modifies the most recent layer
of its kind. Omit the path for a global setting, supply `path="A"` for a
root, or use `path=["Delivery", "Delay"]` for a child in the tickets example.
Numbered suffixes target several paths at once. Path overrides win over
global settings. To show just one petal, use `geom_flower(show=False)`
followed by `flower_manual(path="A", show=True)`.

Use `fill="transparent"` for an outline alone, or `color="none"` to hide
the stroke. Both spellings work for either colour and for `stack_fills`.
With `#RRGGBBAA` colours, the layer's `alpha` multiplies each colour's own
opacity once. For example, `fill="#00808080", color="navy", alpha=0.5`
draws a roughly 25% opaque fill and a 50% opaque outline.

For petals, bars and
lollipops, `value` fixes the result for a path and takes precedence over
`stat`. Boxplot paths can override `coef` and `outliers`.
`flower_color_manual`, `flower_fill_manual` and `flower_shape_manual`
share the flower controls. Use `algorithm_flower_manual(fun)` for a custom
statistic or `scale_flower_manual({"A": 9, "B": 7, "C": 5})` for fixed
values keyed by root.

`radsun_extract(p, "overlays")` returns one row per mark or stack segment.
Read `geom`, `position`, `path`, `level`, `stack` and `value` for identities and
summaries, `start` and `end` for clockwise angles in radians, `ymin` and
`ymax` for data limits, and `origin`, `baseline`, `r0` and `r1` for plotted
radii. `origin` marks the lower limit of the radial scale. `position` is
`rim` for petals, `inner_out` for inner marks and `outer_out` for outer marks.
`from` and `to` give the data values at `r0` and `r1`. For boxes these
are the quartiles. Boxplots also expose `whisker_min`, `lower`, `middle`,
`upper`, `whisker_max` and `outliers`.

## Widths, order and local styles

```python
p = (
    rs.radar_sunburst(rs.radar_tickets, "reply", hierarchy=["category", "issue", "detail"])
    + rs.order_root_manual(["Billing", "Delivery"])
    + rs.radius_root_manual({"Delivery": 100}, unit="degree")
    + rs.order_layer1_manual("Delivery", ["Delay"])
    + rs.radius_layer1_manual("Delivery", {"Delay": 2}, unit="radius")
    + rs.order_layer2_manual(["Delivery", "Delay"], ["Local", "Overseas"])
    + rs.radius_layer2_manual(["Delivery", "Delay"], {"Local": 1.5}, unit="radius")
    + rs.sunburst_color_manual(margin="none", path1="Billing", col1="navy", margin1="outer")
    + rs.sunburst_fill_manual(path="Billing", fil="orange")
    + rs.sunburst_text_manual(path="Billing", label="Bills", face="bold", size=4)
)
print(p.build().summary.nodes.head())
```

Use `order_layer_manual(path, order)` and `radius_layer_manual(path, values, unit)`
for arbitrary depth. A path is a single string or a sequence of original names.
Unlisted siblings retain their order. Degree overrides divide any remainder
among unlisted siblings. A complete assignment must fill the available span.
Relative weights (`unit="radius"`) default to 1 for unlisted siblings.
Weights must be positive. Multiple rules for the same parent's ordering or
width use the last rule.

Manual styles accept any number of matching suffixes, e.g.
`path1=..., fill1=..., path2=..., fill2=...`. Colour accepts `color`, `col` and
`colour`. Fill accepts `fill` and `fil`. Border options include `linewidth`,
`linetype` and `margin`. `sunburst_label_manual`, `sunburst_font_manual`
and `sunburst_size_manual` are aliases of `sunburst_text_manual`. Options include
`label`, `color`, `family`, `fontface`, `size`, `angle`, `hjust`, `vjust`, `alpha`
and `lineheight`. Renaming a label leaves its original path intact.

Margin codes 0 through 16 in order are `none`, `all`, `inner`, `outer`,
`inner_outer`, `internal`, `start_end`, `start`, `end`, `inner_start`,
`inner_end`, `outer_start`, `outer_end`, `inner_outer_start`, `inner_outer_end`,
`inner_start_end`, `outer_start_end`. Internal draws inner arcs below the root.
Horizontal and vertical aliases are `horizontal` and `vertical`.

## Themes and scales

Use `theme_radar_sunburst(preset="classic", base_size=11, base_family="")` or
`theme_radsun_classic()`, `theme_radsun_standard()`, `theme_radsun_paper()`,
`theme_radsun_night()` and `theme_radsun_report()`. Presets can change rings,
grid, markers, contrast, widths, labels and area fill. Adjust `grid_colour`,
`axis_colour`, `grid_width` and `axis_width` on the theme.

Layer settings override theme defaults. Classic starts with `radar_radius=1`,
`radar_gap=0` and ring widths of 0.55. `sunburst_radii` takes one more boundary
than hierarchy levels. Without an explicit `inner_radius`, aligned mode starts
at radar radius plus gap, or zero for a pure sunburst.
Use `blocks_colors`, `metric_colors`, `metric_labels`,
`metric_fill` (colours or False), `point_size`, `line_width`, `fill_alpha`,
`border_colour`, `border_width`, `margin` and `metric_label_colour` for marks.
Text controls include `label_colour`, `label_family`, `label_face`, `label_size`,
`min_label_size`, `metric_label_size`, `label_angle`, `label_lineheight`,
`label_hjust` and `label_vjust`. Small labels shrink, then disappear if they
cannot fit. `orientation` accepts `auto`, `inward` or `horizontal`.
`label_format` accepts `name`, `none` (include counts), `parent`, `root` or `global`.

Map `sunburst_fill`, `sunburst_color` or `sunburst_alpha` to a column or
DataFrame callback. Numeric channels use each node's mean of nonmissing rows.
Categorical colours use the mode. Opacity must be numeric. Use one scale per
channel. Aliases `fil`, `col` and `colour` work for mappings and gradient names.

| Channel | Two stops | Diverging | Multiple stops |
| --- | --- | --- | --- |
| Fill | `sunburst_fill_gradient` | `sunburst_fill_gradient2` | `sunburst_fill_gradientn` |
| Border | `sunburst_color_gradient` | `sunburst_color_gradient2` | `sunburst_color_gradientn` |
| Opacity | `sunburst_alpha_gradient` | `sunburst_alpha_gradient2` | `sunburst_alpha_gradientn` |

Use `low`, `high` and, for diverging scales, `mid` and `midpoint`.
Multi-stop scales take `colors` or `colours`, or `alphas` for opacity,
and optional increasing `values` from 0 to 1. Other settings include `limits`,
`breaks`, `labels`, `name`, `na_value`, `guide=False`, `space="Lab"` or
`"RGB"`, and `transform` (identity, log10, log, sqrt or a callable).
An opacity midpoint is in transformed units. Colour midpoints use data units.
Default opacity runs from 0.1 to 1 with a diverging centre of 0.55.

## Boundaries

The API mirrors the R package where useful. It uses Python strings, explicit
callbacks and zero-based layer indices. It does not evaluate arbitrary ggplot2
expressions, themes, scales or facets. Continuous keys use sampled swatches.
Font matching, label alignment, default ticks, colour interpolation, legend layout
and Plotly hover behaviour may vary across devices and backends.
