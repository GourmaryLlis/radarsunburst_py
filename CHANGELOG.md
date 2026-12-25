# Changelog

## Unreleased

- Set the first sunburst boundary with `inner_radius`, including when the
  radar is hidden. Use `ylim`, `ymin` and `ymax` for radial value scales.
- Add `geom_flower`, `geom_polarbar`, `geom_polarstackbar`, `geom_polarlollipop`
  and `geom_polarboxplot` to the Matplotlib and Plotly renderers.
- Anchor petals along their sectors' outer arcs. Each petal tapers to a
  single tip. Choose exposed paths or allow overlap with child sectors.
- Draw bars from the centre, an inner circle or the outside. Stacks require
  an inner circle, boxes support an inner circle or the outside, and
  lollipops use the outside. Set `base_radius` to zero, a positive inner
  radius, or -1 and below for outer marks. This replaces the development
  switches `inner_out` and `outer_out`. Style the optional zero line.
- Match a layer's `df` to chart paths or summarise the chart's own rows.
  Map style columns with independent `style_stat` reducers. Set styles by
  list or full path and customise lollipop stems and dots independently.
- Numeric stacks now default to the mean per segment. Use `stat="sum"`
  for totals. Map wide stacks with `aes(metrics=...)` and pass precomputed
  boxplot whiskers and quartiles with `stat="identity"`.
- Inspect values and radii with `radsun_extract(p, "overlays")`. See
  `examples/visits.py` for a CSV-based radar and eight polar layouts.

## 0.1.1

- Use support tickets for the first chart and remove the school image from the project page.

## 0.1.0 · First Python release

- Native calculation of counted hierarchies and radar profiles aligned to root midpoints.
- Matplotlib static output and optional interactive Plotly figures.
- Five themes, open profiles, manual path styling, gradients, legends and data extraction.
- Four datasets, four gallery examples in one module, and R 0.7.1 regression fixtures.
