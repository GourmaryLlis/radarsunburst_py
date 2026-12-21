# Changelog

## Unreleased

- Set the first sunburst boundary with `inner_radius`, including when the
  radar is hidden. Use `ylim`, `ymin` and `ymax` for radial value scales.
- Add `geom_flower`, `geom_polarbar`, `geom_polarstackbar`, `geom_polarlollipop`
  and `geom_polarboxplot` to the Matplotlib and Plotly renderers.
- Summarise rows from the chart's DataFrame, style marks by full path,
  choose independent inner and outer positions and inspect their values
  and radii with `radsun_extract(p, "overlays")`.

## 0.1.1

- Use support tickets for the first chart and remove the school image from the project page.

## 0.1.0 · First Python release

- Native calculation of counted hierarchies and radar profiles aligned to root midpoints.
- Matplotlib static output and optional interactive Plotly figures.
- Five themes, open profiles, manual path styling, gradients, legends and data extraction.
- Four datasets, four gallery examples in one module, and R 0.7.1 regression fixtures.
