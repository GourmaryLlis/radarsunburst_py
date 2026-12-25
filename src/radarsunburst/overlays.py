"""Draw polar layers on the final hierarchy layout in both renderers."""

from __future__ import annotations

from math import isclose
from numbers import Integral

import numpy as np
import pandas as pd

from .core import number, value_limits
from .polar_data import layer_rows, measurements, path_rows, styles, summaries
from .rules import palette
from .scene import arc, xy


def _levels(opts, max_level):
    selected = opts["levels"]
    if isinstance(selected, str) and selected == "all":
        levels = list(range(1, max_level + 1))
    elif isinstance(selected, Integral):
        levels = [selected]
    else:
        try:
            levels = list(selected)
        except TypeError as e:
            raise ValueError("Use positive integer levels or 'all'") from e
    if (
        not levels
        or any(
            not isinstance(i, Integral) or isinstance(i, bool) or not 1 <= i <= max_level
            for i in levels
        )
        or len(set(levels)) != len(levels)
    ):
        raise ValueError(f"Use distinct observed levels from 1 to {max_level} or 'all'")
    return set(levels)


def _limits(kind, marks, opts):
    observed = [v for mark in marks for v in mark["extremes"]]
    if not np.isfinite(observed).all():
        raise ValueError("Non-finite polar values. Check cumulative sums and statistic inputs")
    ymin, ymax = opts["ymin"], opts["ymax"]
    lo, hi = min([0, *observed]), max([0, *observed])
    if hi == lo:
        hi = 1
    if ymin is not None and ymax is None and (not observed or number(ymin, "ymin") == hi):
        hi = max(hi, number(ymin, "ymin") + 1)
    if ymax is not None and ymin is None and (not observed or number(ymax, "ymax") == lo):
        lo = min(lo, number(ymax, "ymax") - 1)
    lo, hi = value_limits((lo, hi), opts["ylim"], ymin, ymax)
    if kind in ("polarbar", "polarstackbar", "polarlollipop") and lo < 0:
        raise ValueError(f"geom_{kind} needs a nonnegative lower limit for outward marks")
    if kind == "polarstackbar" and lo != 0:
        raise ValueError("Stack limits must start at zero")
    if observed and (min(observed) < lo or max(observed) > hi):
        raise ValueError("ylim or ymin/ymax must contain all plotted values and stack endpoints")
    return lo, hi


def _placement(node, pos, opts, radii, max_level):
    height = opts["height"]
    if pos == "rim":
        return radii[node.level], height or 0.9
    if pos == "outer_out":
        base = radii[max_level if opts["align_zero"] else node.level]
        return base + (-opts["base_radius"] - 1), height or 0.55
    base = opts["base_radius"]
    available = radii[0] - base
    if height is not None and height > available and not isclose(height, available, rel_tol=1e-8):
        raise ValueError("Inner height must fit between base_radius and inner_radius")
    return base, height or available


def _marks(b, data, radii, index, layer):
    kind, _, defaults, paths = layer
    s = b.summary
    if missing := paths.keys() - index[0].keys():
        raise ValueError(f"Unknown {kind} path: {missing}. Supply the complete path")
    max_level = int(s.nodes.level.max())
    if kind == "flower":
        pos, levels = "rim", _levels(defaults, max_level)
        exposed = not defaults["allow_overlap"]
    elif defaults["base_radius"] is not None and defaults["base_radius"] <= -1:
        pos, levels, exposed = "outer_out", range(1, max_level + 1), True
    else:
        pos, levels, exposed = "inner_out", {1}, False
        if defaults["base_radius"] is None:
            defaults["base_radius"] = radii[0] / 4
        if defaults["base_radius"] >= radii[0]:
            raise ValueError("base_radius must be smaller than a positive inner_radius")

    data, groups = layer_rows(layer, data, s.hierarchy, index, exposed)
    inputs = measurements(layer, data, s.metrics)
    if kind == "polarstackbar":
        keys = list(inputs.wide or dict.fromkeys(inputs.stacks))
        fills = defaults["stack_fills"]
        if isinstance(fills, str) and len(keys) > 1:
            raise ValueError("Supply one stack_fills colour for every group or use fill")
        colors = palette(fills, keys, b.style["series"], keep_alpha=True)
    else:
        colors = palette(b.style.get("blocks_colors"), s.root_order, b.style["blocks"])

    nodes = [
        node
        for node in s.nodes.itertuples(index=False)
        if node.level in levels and node.path in groups
    ]
    options = styles(layer, data, {node.path: groups[node.path] for node in nodes})
    for node in nodes:
        path = node.path
        rows, opts = groups[path], options[path]
        if not opts["show"]:
            continue
        origin, height = _placement(node, pos, opts, radii, max_level)
        if not np.isfinite(float(origin) + float(height)):
            raise ValueError("Radial extent overflows. Reduce height or inner_radius")
        # Angular ownership comes solely from the base chart, even with repeated df rows.
        span = (node.end - node.start) * len(index[exposed][path]) / node.count
        pad = (1 - opts["width"]) * span / 2
        for result in summaries(kind, data, rows, path, opts, inputs, colors):
            if kind in ("polarbar", "polarstackbar", "polarlollipop") and result["value"] < 0:
                raise ValueError(f"geom_{kind} requires a nonnegative value at path {path!r}")
            stack = result.pop("stack", None)
            fill = opts["fill"] or colors[stack if stack is not None else node.root]
            yield dict(
                geom=kind,
                position=pos,
                level=node.level,
                id=node.id,
                path=path,
                raw_start=node.start,
                raw_end=node.start + span,
                start=node.start + pad,
                end=node.start + span - pad,
                stack=stack,
                origin=origin,
                height=height,
                fill=fill,
                n=len(rows),
                options=opts,
                **result,
            )


def _petal(start, end, r0, r1, opts):
    # Each side starts on its own arc endpoint and converges on a shared tip.
    # Use polar Beziers so a wide petal stays within its sector at every radius.
    t = np.linspace(0, 1, 65)
    c1, c2 = t * (1 - t) ** 2, t**2 * (1 - t)
    turn = c1 * (1 - opts["curvature"]) + c2 * (2 + opts["curvature"]) + t**3
    rise = c1 * (2 * opts["bend"]) + c2 * (1 + 2 * opts["bend"]) + t**3
    radius = r0 + (r1 - r0) * rise
    tip = start + (end - start) * opts["tip"]
    left = xy(start + (tip - start) * turn, radius)
    right = xy(end + (tip - end) * turn, radius)
    base, _ = arc(start, end, r0, r0)
    return np.vstack([left, right[-2::-1], base[-2::-1]])


def _draw(b, rec, lo, hi, layer):
    opts = rec.pop("options")
    kind = rec["geom"]
    pos = rec["position"]
    value = rec["value"]
    extent = rec["height"]

    def radius(x):
        return rec["origin"] + extent * ((x - lo) / (hi - lo))

    zero = lo if kind == "flower" else min(hi, max(lo, 0))
    a, d = rec["start"], rec["end"]
    mid = (a + d) / 2
    angle = a + (d - a) * opts["tip"] if kind == "flower" else mid
    extremes = rec.pop("extremes")
    if kind == "polarstackbar":
        low_value, high_value = extremes
    elif kind == "polarboxplot":
        low_value, high_value = rec["lower"], rec["upper"]
    else:
        low_value, high_value = zero, value
    rec["from"], rec["to"] = low_value, high_value
    r0, r1 = radius(low_value), radius(high_value)
    x, y = xy(angle, radius(value) if kind == "polarboxplot" else r1)[0]
    rec.update(layer=layer, x=x, y=y, ymin=lo, ymax=hi, r0=r0, r1=r1, baseline=radius(zero))
    for field in ("lower", "middle", "upper", "whisker_min", "whisker_max"):
        rec.setdefault(field, np.nan)
    rec.setdefault("outliers", ())
    for field in (
        "width",
        "color",
        "linewidth",
        "linetype",
        "alpha",
        "curvature",
        "tip",
        "bend",
        "size",
    ):
        rec[field] = opts.get(field, np.nan)
    for point_key, fallback in (
        ("point_fill", rec["fill"]),
        ("point_color", opts["color"]),
        ("point_alpha", opts["alpha"]),
        ("point_stroke", opts["linewidth"]),
    ):
        rec[point_key] = fallback if opts.get(point_key) is None else opts[point_key]
    rec["shape"] = opts.get("shape", "circle")
    tip = f"{kind} / {' / '.join(rec['path'])}\n{pos}"
    if rec["stack"] is not None:
        tip += f" / {rec['stack']}"
    tip += f"\nValue: {value:.5g}"
    if kind == "polarboxplot":
        tip += f"\nQ1: {rec['lower']:.5g}\nQ3: {rec['upper']:.5g}"
        tip += f"\nWhiskers: {rec['whisker_min']:.5g} to {rec['whisker_max']:.5g}"

    def add(coords, **extra):
        b.add(
            kind,
            coords,
            overlay=layer,
            id=rec["id"],
            colour=opts["color"],
            linewidth=0 if opts["linetype"] == "blank" else opts["linewidth"],
            linetype=opts["linetype"],
            alpha=opts["alpha"],
            tooltip=tip,
            **extra,
        )

    if kind == "flower":
        add(_petal(a, d, r0, r1, opts), fill=rec["fill"])
    elif kind == "polarlollipop":
        add(xy(mid, np.array([r0, r1])))
        b.add(
            kind,
            xy(mid, r1),
            overlay=layer,
            id=rec["id"],
            marker=rec["point_fill"],
            size=opts["size"],
            shape=opts["shape"],
            colour=rec["point_color"],
            alpha=rec["point_alpha"],
            linewidth=rec["point_stroke"],
            tooltip=tip,
        )
    else:
        low, high = arc(a, d, r0, r1)
        add(np.vstack([high, low[::-1]]), fill=rec["fill"])
        if kind == "polarboxplot":
            for edge, key in [(r0, "whisker_min"), (r1, "whisker_max")]:
                end = radius(rec[key])
                add(xy(mid, np.array([edge, end])))
                add(xy(np.linspace((mid + a) / 2, (mid + d) / 2, 32), end))
            add(xy(np.linspace(a, d, 64), radius(value)))
            for outlier in rec["outliers"]:
                tip = f"Outlier: {outlier:.5g}\n{' / '.join(rec['path'])}"
                add(xy(mid, radius(outlier)), marker=rec["fill"], size=opts["size"])


def _align_zero(marks, lo, hi):
    # A shorter mark needs less space on the negative side of zero. Move its
    # origin outward by that difference to align the zeroes across paths.
    outer = [mark for mark in marks if mark["position"] == "outer_out"]
    if not outer or lo >= 0:
        return
    height = max(mark["height"] for mark in outer)
    fraction = (min(hi, 0) - lo) / (hi - lo)
    for mark in outer:
        mark["origin"] += (height - mark["height"]) * fraction


def _zero_lines(b, marks, opts, lo, hi, layer):
    if not marks:
        return
    outer = marks[0]["position"] == "outer_out"
    aligned = outer and opts["align_zero"]
    visible = opts.get("zero_line", False)
    if visible is None:
        visible = outer and (aligned or opts["base_radius"] < -1)
    visible = bool(visible and lo <= 0 <= hi)
    for mark in marks:
        mark["align_zero"] = aligned
        mark["zero_line"] = visible
        for key in ("zero_color", "zero_linewidth", "zero_linetype", "zero_alpha", "base_radius"):
            mark[key] = opts.get(key, np.nan)
    if not visible:
        return

    def draw(start, end, radius):
        coords, _ = arc(start, end, radius, radius)
        b.add(
            "zero_line",
            coords,
            overlay=layer,
            colour=opts["zero_color"],
            linetype=opts["zero_linetype"],
            alpha=opts["zero_alpha"],
            linewidth=0 if opts["zero_linetype"] == "blank" else opts["zero_linewidth"],
        )

    by_node = {mark["id"]: mark for mark in marks}
    arcs = [(mark["raw_start"], mark["raw_end"], mark["baseline"]) for mark in by_node.values()]
    if aligned or (not outer and len({radius for _, _, radius in arcs}) == 1):
        nodes = b.summary.nodes
        draw(nodes.start.min(), nodes.end.max(), arcs[0][2])
        return

    # Join contiguous arcs at the same radius to preserve the dash pattern.
    start, end, radius = arcs[0]
    for a, b_end, r in arcs[1:]:
        if abs(a - end) > 1e-10 or abs(r - radius) > 1e-10:
            draw(start, end, radius)
            start, radius = a, r
        end = b_end
    draw(start, end, radius)


def add_overlays(b, data, radii, layers):
    index = path_rows(data, b.summary.hierarchy)
    records, outer = [], 0
    for i, layer in enumerate(layers, 1):
        marks = list(_marks(b, data, radii, index, layer))
        lo, hi = _limits(layer.kind, marks, layer.options)
        if layer.options.get("align_zero"):
            _align_zero(marks, lo, hi)
        for mark in marks:
            if mark["position"] in ("outer_out", "rim"):
                outer = max(outer, mark["origin"] + mark["height"])
            _draw(b, mark, lo, hi, i)
        # A full-width opaque bar or its outline must not obscure the reference arc.
        _zero_lines(b, marks, layer.options, lo, hi, i)
        records.extend(marks)
    b.summary.overlays = pd.DataFrame(records)
    return outer
