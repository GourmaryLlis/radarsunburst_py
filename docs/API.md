# Python API

All snippets use `import radarsunburst as rs`. Pass column names as strings.
Use lists in place of R vectors and dictionaries for named values. Supply a
nonempty pandas DataFrame with unique, nonempty string column names.

## Assemble or inspect a chart

```python
import radarsunburst as rs
d = rs.radar_tickets
p = rs.radar_sunburst(d, ["reply", "solved"], hierarchy=["category", "issue"],
                      radar_limits=[0, 100])
q = (rs.ggplot(d, rs.aes(metrics=["reply", "solved"], hierarchy=["category", "issue"]))
     + rs.geom_radsun(radar_limits=[0, 100]))
assert p.build().summary.radar.equals(q.build().summary.radar)
```

- `ggplot(data, mapping)` starts a chart. Add exactly one `geom_radsun()`.
  Layer settings take precedence over the parent. Use `aes()` for metrics,
  hierarchy, stat and sector channels. Put fixed style settings on the layer.
  Each `+` returns a new chart. Validation of the input and paths occurs at build time.
- `radar_sunburst()` constructs the same chart in one call. Its third positional
  argument is `group`. Always name `hierarchy=` to avoid ambiguity.
- `radar_sunburst_data()` computes the numerical summary without drawing.
  `ggplot_build(p)` and `p.build()` include the effects of added rules.
  `radsun_extract(p, "summary")` returns a Summary with a radar matrix, angles,
  limits and nodes. Other choices are `"nodes"`, `"points"` and `"layers"`.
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
d = rs.radar_school
p = rs.radar_sunburst(d, "A", hierarchy=["subject", "topic", "item"], stat="NA")
custom = p + rs.algorithm_radar_manual(lambda x, root, metric, data: x.max())
fixed = p + rs.scale_radar_manual(
    {"Art": 70, "Sport": 80, "Science": 90, "Music": 85, "Reading": 92, "Service": 86}
)
print(fixed.build().summary.radar)
```

`None` and `"NA"` leave an empty centre. The last manual algorithm or score
rule replaces the statistic except for `"echofalse"`, which fills the centre
with a pure sunburst. Multi-series input uses a dictionary of dictionaries
keyed first by series, then by root, or a DataFrame keyed by the root column.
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
  `ticks` controls labels. `polar_grid` accepts `"auto"`, `"arc"` and `"full"`.
- Explicit `group="series"` selects grouped mode. Each group has one mean
  profile on at least three evenly spaced metric axes. Use `group_colors`
  for profiles and `metric_ring=[1.05, 1.3]` with `show_metric_labels=True`
  for a separate labelled ring. Grouped mode uses raw data for automatic limits.

## Widths, order and local styles

```python
p = (rs.radar_sunburst(rs.radar_tickets, "reply", hierarchy=["category","issue","detail"])
     + rs.order_root_manual(["Billing", "Delivery"])
     + rs.radius_root_manual({"Delivery": 100}, unit="degree")
     + rs.order_layer1_manual("Delivery", ["Delay"])
     + rs.radius_layer1_manual("Delivery", {"Delay": 2}, unit="radius")
     + rs.order_layer2_manual(["Delivery","Delay"], ["Local","Overseas"])
     + rs.radius_layer2_manual(["Delivery","Delay"], {"Local": 1.5}, unit="radius")
     + rs.sunburst_color_manual(margin="none", path1="Billing", col1="navy", margin1="outer")
     + rs.sunburst_fill_manual(path="Billing", fil="orange")
     + rs.sunburst_text_manual(path="Billing", label="Bills", face="bold", size=4))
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
than hierarchy levels. In aligned mode start at radar radius plus gap, or zero
for a pure sunburst. Use `blocks_colors`, `metric_colors`, `metric_labels`,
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
