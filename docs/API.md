# Python API

All snippets use `import radarsunburst as rs`. Pass column names as strings.
Use lists in place of R vectors and dictionaries for named values. Supply a
nonempty pandas DataFrame with unique, nonempty string column names.

## Assemble or inspect a chart

```python
import radarsunburst as rs

d = rs.radar_tickets
mapping = rs.aes(metrics=["reply", "solved"], hierarchy=["category", "issue"])
p = rs.ggplot(d, mapping) + rs.geom_radsun(ylim=[0, 100])
q = rs.ggplot(d) + rs.geom_radsun(mapping, ylim=[0, 100])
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
p = rs.ggplot(d, rs.aes(metrics="reply", hierarchy=["category", "issue"])) + rs.geom_radsun(
    stat="NA"
)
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

Add any of these layers after `geom_radsun()` or `radar_sunburst()`.
[The CSV example](../examples/visits.py) reads [visits.csv](../examples/visits.csv).
Run these snippets from the checkout root. Rows are simulated individual
visits. The empty station cells in South and Hill end the path at the root.

```python
import pandas as pd
import radarsunburst as rs

d = pd.read_csv("examples/visits.csv")
mapping = rs.aes(hierarchy=["region", "station"], metrics="score")
plot = rs.ggplot(d, mapping)
radar = plot + rs.geom_radsun(inner_radius=2, ylim=(0, 100))
base = plot + rs.geom_radsun(stat="NA", inner_radius=2)
score = rs.aes(value="score")
petals = base + rs.geom_flower(score, levels="all", allow_overlap=False)
bars = base + rs.geom_polarbar(score, base_radius=0)
ring_bars = base + rs.geom_polarbar(score, base_radius=0.35)
outer_bars = base + rs.geom_polarbar(score, base_radius=-1.2)
stacks = base + rs.geom_polarstackbar(
    rs.aes(stack="shift"), base_radius=0.4, stack_fills={"Early": "teal", "Late": "orange"}
)
inner_boxes = base + rs.geom_polarboxplot(score, base_radius=0.4)
boxes = base + rs.geom_polarboxplot(score, base_radius=-1, height=1.4, width=0.5)
print(rs.radsun_extract(boxes, "overlays")[["path", "lower", "middle", "upper"]])
```

For lollipops, keep all visits in the sunburst and summarise only early
visits in the stems. A second CSV with matching paths can replace `early`.

```python
early = d.loc[d["shift"] == "Early"]
points = base + rs.geom_polarlollipop(
    rs.aes(length="score", size="score", point_fill="score"),
    df=early,
    stat="mean",
    style_stat={"size": lambda values: len(values) ** 0.5, "point_fill": "max"},
    base_radius=-1.2,
    align_zero=False,
    shape={"North/N1": "diamond"},
    ylim=(0, 100),
)
print(rs.radsun_extract(points, "overlays")[["path", "n", "value", "size", "point_fill"]])
```

### Data selection and summaries

- Each layer reads the chart's rows by default. Local mappings override
  shared `polar_value` or `polar_stack`. A column name selects values.
  A callable receives the layer's DataFrame and returns one value per row.
- `df` supplies an independent DataFrame. It uses its own mappings, with
  no inherited measurements. Supply chart hierarchy columns from the
  root outwards or specify their local names with
  `aes(hierarchy=["area", "site"], value="reading")`. The match uses the
  full path. Row order and repetition affect statistics but never change
  the base angles. Paths missing from the layer are omitted. Unknown
  paths, skipped levels and missing roots raise errors. Inner marks and
  overlapping petals accept parent paths. Outer marks and exposed petals
  require a terminal arc in the original chart.
- Petals, bars and lollipops reduce the mapped `value` (`length` for lollipops) by
  path, using the mean by default. On chart rows, the first metric is the
  fallback. With no measurement they count rows. One observation gives
  its own value under the mean. Use `stat="identity"` to require exactly
  one row per path, or supply another radar statistic or callable. Optional
  arguments `path`, `root`, `metric` and `data` provide context to a callback.
- Long stacks count rows by root and `stack` when no value is mapped.
  `aes(stack="shift", value="score")` takes the mean per root and shift.
  Use `stat="sum"` for segment totals. Wide stacks use
  `aes(metrics=["early", "late"])` with one numeric column per segment.
  `stat="identity"` requires one row per root and segment. A
  `stack_fills` dictionary sets colours by segment name.
- Raw boxes use `stat="boxplot"` and the observations in each path. The
  box spans the first and third quartiles. The median is a line inside it.
  Whiskers end at the most extreme observations within `coef=1.5` IQR
  of the box. A single observation collapses all five positions to that
  value. `outliers=False` hides outliers and omits them from automatic
  limits. For precomputed boxes use `stat="identity"` and
  `aes(ymin="lo", lower="q1", middle="median", upper="q3", ymax="hi")`.
  These five columns must be ordered within each row, with one row per
  path. The outer two are whiskers. Scale bounds are specified outside
  `aes`. Precomputed summaries contain no individual outliers.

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
The overlap switch applies to the whole layer and cannot be set by path.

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

`base_radius=-1` starts outer marks at the rim. A lower value creates a
gap of `abs(base_radius) - 1` plot units, so `-1.25` lifts the marks by 0.25.
The interval strictly between -1 and 0 is invalid. Add two layers to
show two positions. The development switches `inner_out` and `outer_out`
have been removed.

Outer marks group rows by their complete terminal path. By default
`align_zero=True` puts all outer groups on a common scale beyond the
deepest occupied ring. Set `align_zero=False` to attach each group to
its own branch. When rows end at a parent with children, they use the
free angular interval before the first child. Each row contributes to one
outer group. Stacks have no outer position and reject `align_zero`.
Outer `height` defaults to 0.55. `zero_align` is an alias for `align_zero`.
The zero line is on by default for outer layers with `align_zero=True` or
`base_radius < -1`. Otherwise it is off by default. Set `zero_line=True` or
`False` explicitly. A scale excluding zero never shows a zero line. Aligned
groups share one arc. Unaligned groups use their full terminal arcs.
Defaults are `zero_color="#B3B3B3"`, `zero_linewidth=0.4`,
`zero_linetype="dashed"` and `zero_alpha=1`.
The default `width` is 0.8. Lollipop and outlier dots accept `size` in mm
with a default of 1.6.

### Customise and inspect marks

Every applicable visual attribute below accepts a scalar, a positional
list or a dictionary keyed by full path, e.g. `fill={"North/N1": "navy"}`.
Use a tuple key if a label itself contains a slash. A list follows the
displayed path order after filtering by depth and matching data, before
hiding marks with `show`. Stack styles apply once per root. For example,
the six regions in the CSV accept `width=[0.6, 0.8, 0.6, 1, 0.7, 0.9]`
on an inner bar. Petals, bars and stems also accept `value` in these forms.

Map attributes to columns in the layer's `aes` for repeated observations.
Numeric styles use the mean, text and Boolean styles use the first mode.
Select other reducers by attribute in `style_stat`, e.g.
`style_stat={"size": "max", "alpha": "median"}`. Colour columns can hold
valid colour names, hex codes or numeric values. Numeric summaries use an
RGB gradient from `#D8EAF3` to `#17476B`. Constant values use its midpoint.
Lists and dictionary entries override mapped results. A manual path rule
overrides both. The layer-wide placement, zero line and overlap settings
do not accept per-path styles.

Lollipop stems use `color`, `linewidth`, `linetype` and `alpha`. Dots use
`size`, `shape` (circle, square, diamond or triangle), `point_fill`,
`point_color` (outline), `point_stroke` (outline width) and `point_alpha`.
When omitted, the last four inherit `fill`, `color`, `linewidth` and
`alpha`, respectively.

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
