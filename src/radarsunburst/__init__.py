"""Counted hierarchies around aligned radar profiles."""

from pathlib import Path

import pandas as pd

from .chart import (
    Chart,
    aes,
    geom_radsun,
    ggplot,
    ggplot_build,
    labs,
    radar_sunburst,
    radsun_extract,
)
from .core import Summary, radar_sunburst_data
from .interactive import radar_sunburstly
from .polar import (
    algorithm_flower_manual,
    flower_color_manual,
    flower_fill_manual,
    flower_manual,
    flower_shape_manual,
    geom_flower,
    geom_polarbar,
    geom_polarboxplot,
    geom_polarlollipop,
    geom_polarstackbar,
    polarbar_manual,
    polarboxplot_manual,
    polarlollipop_manual,
    polarstackbar_manual,
    scale_flower_manual,
)
from .rules import (
    algorithm_radar_manual,
    order_layer1_manual,
    order_layer2_manual,
    order_layer_manual,
    order_root_manual,
    radius_layer1_manual,
    radius_layer2_manual,
    radius_layer_manual,
    radius_root_manual,
    scale_radar_manual,
    sunburst_alpha_gradient,
    sunburst_alpha_gradient2,
    sunburst_alpha_gradientn,
    sunburst_col_gradient,
    sunburst_col_gradient2,
    sunburst_col_gradientn,
    sunburst_color_gradient,
    sunburst_color_gradient2,
    sunburst_color_gradientn,
    sunburst_color_manual,
    sunburst_colour_gradient,
    sunburst_colour_gradient2,
    sunburst_colour_gradientn,
    sunburst_fil_gradient,
    sunburst_fil_gradient2,
    sunburst_fil_gradientn,
    sunburst_fill_gradient,
    sunburst_fill_gradient2,
    sunburst_fill_gradientn,
    sunburst_fill_manual,
    sunburst_font_manual,
    sunburst_label_manual,
    sunburst_size_manual,
    sunburst_text_manual,
    theme_radar_sunburst,
    theme_radsun_classic,
    theme_radsun_night,
    theme_radsun_paper,
    theme_radsun_report,
    theme_radsun_standard,
)

__version__ = "0.2.0"
_DATASETS = {
    "radar_tickets": "tickets",
    "radar_enrichment": "enrichment",
    "radar_school": "school",
    "radar_sunburst_demo": "demo_data",
}


def load_dataset(name):
    """Read a fresh copy of a packaged CSV. Both 'tickets' and 'radar_tickets' work."""
    key = _DATASETS.get(name, name)
    if key not in _DATASETS.values():
        raise ValueError(f"Unknown dataset: {name}")
    return pd.read_csv(Path(__file__).parent / "data" / (key + ".csv"), encoding="utf-8-sig")


def __getattr__(name):
    if name in _DATASETS:
        return load_dataset(name)
    raise AttributeError(name)


__all__ = [
    "Chart",
    "Summary",
    "aes",
    "algorithm_flower_manual",
    "algorithm_radar_manual",
    "flower_color_manual",
    "flower_fill_manual",
    "flower_manual",
    "flower_shape_manual",
    "geom_flower",
    "geom_polarbar",
    "geom_polarboxplot",
    "geom_polarlollipop",
    "geom_polarstackbar",
    "geom_radsun",
    "ggplot",
    "ggplot_build",
    "labs",
    "load_dataset",
    "order_layer1_manual",
    "order_layer2_manual",
    "order_layer_manual",
    "order_root_manual",
    "polarbar_manual",
    "polarboxplot_manual",
    "polarlollipop_manual",
    "polarstackbar_manual",
    "radar_enrichment",
    "radar_school",
    "radar_sunburst",
    "radar_sunburst_data",
    "radar_sunburst_demo",
    "radar_sunburstly",
    "radar_tickets",
    "radius_layer1_manual",
    "radius_layer2_manual",
    "radius_layer_manual",
    "radius_root_manual",
    "radsun_extract",
    "scale_flower_manual",
    "scale_radar_manual",
    "sunburst_alpha_gradient",
    "sunburst_alpha_gradient2",
    "sunburst_alpha_gradientn",
    "sunburst_col_gradient",
    "sunburst_col_gradient2",
    "sunburst_col_gradientn",
    "sunburst_color_gradient",
    "sunburst_color_gradient2",
    "sunburst_color_gradientn",
    "sunburst_color_manual",
    "sunburst_colour_gradient",
    "sunburst_colour_gradient2",
    "sunburst_colour_gradientn",
    "sunburst_fil_gradient",
    "sunburst_fil_gradient2",
    "sunburst_fil_gradientn",
    "sunburst_fill_gradient",
    "sunburst_fill_gradient2",
    "sunburst_fill_gradientn",
    "sunburst_fill_manual",
    "sunburst_font_manual",
    "sunburst_label_manual",
    "sunburst_size_manual",
    "sunburst_text_manual",
    "theme_radar_sunburst",
    "theme_radsun_classic",
    "theme_radsun_night",
    "theme_radsun_paper",
    "theme_radsun_report",
    "theme_radsun_standard",
]
