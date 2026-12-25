"""Optional Plotly adapter. No browser or network calls during construction."""

from html import escape

import numpy as np

from .chart import ggplot_build
from .rules import rgba_with_opacity


def _rgba(col, opacity):
    *rgb, alpha = rgba_with_opacity(col, opacity)
    r, g, b = np.rint(np.array(rgb) * 255).astype(int)
    return f"rgba({r},{g},{b},{alpha:.6g})"


def _html(value):
    return escape(str(value)).replace("\n", "<br>")


def radar_sunburstly(p, width=None, height=None, *, text=None, **layout):
    """Return a plotly.graph_objects.Figure. Use .show() or .write_html()."""
    try:
        import plotly.graph_objects as go
    except ImportError as e:
        raise ImportError("Install radarsunburst[interactive] for Plotly support") from e
    for v in (width, height):
        if v is not None and (not isinstance(v, (int, float)) or not 0 < v < np.inf):
            raise ValueError("width and height must be positive")
    if text is not None and not callable(text):
        raise TypeError("text must be callable")
    b = ggplot_build(p)
    z = b.style
    ink = z["metric_label_colour"]
    bg = z["border_colour"] if z["preset"] in ("night", "paper") else "white"
    fig = go.Figure()

    def hover(s):
        value = text(s) if text else s
        if not isinstance(value, str):
            raise TypeError("text must return a string per tooltip")
        return _html(value)

    (x0, x1), (y0, y1) = b.bounds
    targetw = width or 1060
    targeth = height or max(510, min(1180, round((y1 - y0) / (x1 - x0) * targetw * 0.77 + 125)))
    scale = min(1, (targetw - 245) / 810, (targeth - 140) / (810 * (y1 - y0) / (x1 - x0)))
    scale = max(0.4, scale)
    annotations = []
    for item in b.primitives:
        pts = item["xy"]
        role = item["role"]
        col = item.get("colour", ink)
        if "label" in item and role != "points":
            face = item.get("face", "plain")
            label = _html(item["label"])
            if "bold" in face:
                label = "<b>" + label + "</b>"
            if "italic" in face:
                label = "<i>" + label + "</i>"
            annotations.append(
                {
                    "x": pts[0, 0],
                    "y": pts[0, 1],
                    "text": label,
                    "showarrow": False,
                    "font": {
                        "color": col,
                        "size": max(6, item["size"] * 3.5 * scale),
                        "family": item.get("family") or z["label_family"] or "Arial",
                    },
                    "textangle": -item.get("angle", 0),
                    "opacity": item.get("alpha", 1),
                    "captureevents": False,
                    "xanchor": "left"
                    if item.get("hjust") in (0, "left")
                    else "right"
                    if item.get("hjust") in (1, "right")
                    else "center",
                    "yanchor": "top"
                    if item.get("vjust") in (1, "top")
                    else "bottom"
                    if item.get("vjust") in (0, "bottom")
                    else "middle",
                }
            )
            continue
        dash = {
            "dotdash": "dashdot",
            "twodash": "longdashdot",
            "dotted": "dot",
            "dashed": "dash",
        }.get(item.get("linetype"), item.get("linetype", "solid"))
        line = {
            "color": col,
            "width": item.get("linewidth", 0) * 3.1 * scale,
            "dash": "solid" if dash == "blank" else dash,
            "simplify": False,
        }
        kw = {
            "x": pts[:, 0].tolist(),
            "y": pts[:, 1].tolist(),
            "mode": "lines",
            "line": line,
            "showlegend": False,
            "hoverinfo": "skip",
        }
        if role == "blocks" or ("overlay" in item and "fill" in item):
            kw["x"].append(kw["x"][0])
            kw["y"].append(kw["y"][0])
        if "series" in item:
            kw["legendgroup"] = "series:" + str(item["series"])
        if "fill" in item:
            kw.update(fill="toself", fillcolor=_rgba(item["fill"], item.get("alpha", 1)))
            if role == "blocks" or "overlay" in item:
                kw.update(hoveron="fills", hoverinfo="text", text=hover(item["tooltip"]), name="")
        if "overlay" in item:
            line["color"] = _rgba(col, item["alpha"])
            if "marker" in item:
                kw.update(
                    mode="markers",
                    text=hover(item["tooltip"]),
                    hoverinfo="text",
                    name="",
                    marker={
                        "symbol": "triangle-up"
                        if item.get("shape") == "triangle"
                        else item.get("shape", "circle"),
                        "color": _rgba(item["marker"], item["alpha"]),
                        "size": item["size"] * 3.6 * scale,
                        "line": {"color": line["color"], "width": line["width"]},
                    },
                )
        if role == "points":
            kw.update(
                mode="markers",
                name=_html(item["label"]),
                hoverinfo="text",
                text=[hover(x) for x in item["tooltip"]],
                marker={
                    "color": col,
                    "size": item["size"] * 3.6 * scale,
                    "symbol": {19: "circle", 1: "circle-open", 15: "square", 18: "diamond"}[
                        z["shape"]
                    ],
                },
                showlegend="series" in b.guides,
            )
        fig.add_trace(go.Scatter(**kw))
    # A separate key trace per mapped value keeps sector legends independent.
    for key, (title, entries) in b.guides.items():
        if key == "series":
            continue
        for label, value in entries:
            marker = {
                "symbol": "square",
                "size": 14,
                "color": ink if key == "alpha" else value,
                "opacity": float(value) if key == "alpha" else 1,
            }
            if key == "sunburst_colour":
                marker.update(symbol="square-open", line={"width": 2})
            fig.add_scatter(
                x=[None],
                y=[None],
                mode="markers",
                marker=marker,
                name=_html(label),
                hoverinfo="skip",
                legendgroup="guide:" + key,
                legendgrouptitle_text=_html(title),
                showlegend=True,
            )
    if "series" in b.guides:
        first = next(t for t in fig.data if t.showlegend and t.legendgroup.startswith("series:"))
        first.legendgrouptitle = {"text": _html(b.guides["series"][0])}
    title = _html(b.labs.get("title", ""))
    if b.labs.get("subtitle"):
        title += "<br><sup>" + _html(b.labs["subtitle"]) + "</sup>"
    if b.labs.get("caption"):
        annotations.append(
            {
                "x": 0,
                "y": -0.04,
                "xref": "paper",
                "yref": "paper",
                "xanchor": "left",
                "yanchor": "top",
                "showarrow": False,
                "align": "left",
                "text": _html(b.labs["caption"]),
                "font": {"size": 11, "color": ink},
            }
        )
    axes = {"visible": False, "constrain": "domain"}
    fig.update_layout(
        width=targetw,
        height=targeth,
        paper_bgcolor=bg,
        plot_bgcolor=bg,
        title={"text": title, "x": 0.025, "font": {"size": 23 * scale}},
        font={"color": ink, "family": z["label_family"] or "Arial"},
        legend={
            "groupclick": "togglegroup",
            "tracegroupgap": 12,
            "orientation": "h" if b.legend == "bottom" else "v",
            "y": -0.18 if b.legend == "bottom" else 0.85,
        },
        annotations=annotations,
        margin={
            "t": 85 if title else 20,
            "b": 80 if b.labs.get("caption") else 30,
            "l": 22,
            "r": 30,
        },
        xaxis=dict(**axes, range=[x0, x1]),
        yaxis=dict(**axes, range=[y0, y1], scaleanchor="x", scaleratio=1),
    )
    return fig.update_layout(**layout)
