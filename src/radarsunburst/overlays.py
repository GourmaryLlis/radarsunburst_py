"""Summarise the chart's rows, then draw layers on the final hierarchy layout."""

from __future__ import annotations

from collections import defaultdict
from inspect import signature
from math import isclose
from numbers import Integral

import numpy as np
import pandas as pd

from .core import _identifiers, number, statistic, value_limits
from .rules import palette
from .scene import arc, xy


def _index(data, hierarchy):
    """Keep terminal and inclusive row lists separate for internal nodes."""
    inside, ending = defaultdict(list), defaultdict(list)
    columns = [_identifiers(data[name]) for name in hierarchy]
    for i, labels in enumerate(zip(*columns)):
        path = tuple(name for name in labels if name)
        ending[path].append(i)
        for level in range(1, len(path) + 1):
            prefix = path[:level]
            inside[prefix].append(i)
    return inside, ending


def _column(data, spec, key):
    if isinstance(spec, str):
        if spec not in data:
            raise ValueError(f"Missing column {spec!r} for {key}")
        return data[spec]
    try:
        x = spec(data) if callable(spec) else spec
    except Exception as e:
        raise ValueError(f"Cannot evaluate {key}: {e}") from e
    if np.ndim(x) != 1 or len(x) != len(data):
        raise ValueError(f"{key} needs one value per input row")
    return pd.Series(x, name=key)


def _inputs(kind, data, s, mapping):
    metric = mapping.get("polar_value")
    if metric is None and s.metrics and s.metrics[0] in data:
        metric = s.metrics[0]
    if metric is None:
        if kind == "polarboxplot":
            raise ValueError("geom_polarboxplot needs aes(value=...) or a numeric metric")
        values = np.ones(len(data))
    else:
        series = _column(data, metric, "polar_value")
        if series.dtype.kind not in "iuf":
            raise ValueError(f"geom_{kind} needs a numeric polar_value per row")
        values = series.to_numpy(dtype=float, na_value=np.nan)
        bad = np.flatnonzero(~np.isfinite(values))
        if bad.size:
            raise ValueError(f"Non-finite polar_value at rows {(bad[:8] + 1).tolist()}")
    stacks = None
    if kind == "polarstackbar":
        if "polar_stack" not in mapping:
            raise ValueError("geom_polarstackbar requires aes(stack=...) or polar_stack")
        stacks = _identifiers(_column(data, mapping["polar_stack"], "polar_stack"))
        if "" in stacks:
            raise ValueError("Missing or blank stack identifiers")
    return metric, values, stacks


def _positions(kind, opts, max_level):
    if kind == "polarstackbar":
        return ["inner_out"], {1}
    if kind == "polarlollipop":
        return ["outer_out"], {1}
    if kind != "flower":
        return [key for key in ("inner_out", "outer_out") if opts[key]], {1}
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
    return [opts["origin"]], set(levels)


def _reduce(stat, values, data, idx, path, metric):
    key, fun = statistic(stat)
    extra = {}
    if key == "custom":
        try:
            params = list(signature(fun).parameters)[1:]
        except (ValueError, TypeError):
            params = []
        context = {
            "path": path,
            "root": path[0],
            "metric": metric if isinstance(metric, str) else "count" if metric is None else "value",
        }
        if "data" in params:
            context["data"] = data.iloc[idx].copy()
        extra = {k: v for k, v in context.items() if k in params}
    try:
        with np.errstate(all="ignore"):
            result = fun(values[idx], **extra)
        return number(result, "stat result")
    except Exception as e:
        raise ValueError(f"Statistic failed for path {path!r}: {e}") from e


def _box(x, opts):
    lower, middle, upper = np.quantile(x, [0.25, 0.5, 0.75])
    gap = (upper - lower) * opts["coef"]
    mask = (x < lower - gap) | (x > upper + gap)
    inliers = x[~mask]
    whisker_min = min(lower, inliers.min()) if len(inliers) else lower
    whisker_max = max(upper, inliers.max()) if len(inliers) else upper
    outliers = tuple(x[mask]) if opts["outliers"] else ()
    return {
        "value": middle,
        "lower": lower,
        "middle": middle,
        "upper": upper,
        "whisker_min": whisker_min,
        "whisker_max": whisker_max,
        "outliers": outliers,
        "extremes": (whisker_min, whisker_max, *outliers),
    }


def _summaries(kind, data, idx, path, opts, inputs, colors):
    metric, values, stacks = inputs
    if kind == "polarboxplot":
        yield _box(values[idx], opts)
        return
    stat = opts["stat"]
    if stat is None:
        stat = "n" if metric is None else "sum" if stacks else "mean"
    if stacks:
        groups = defaultdict(list)
        for i in idx:
            groups[stacks[i]].append(i)
        end = 0.0
        for category in colors:
            if category not in groups:
                continue
            value = _reduce(stat, values, data, groups[category], path, metric)
            base = end
            end += value
            yield {"value": value, "stack": category, "extremes": (base, end)}
    else:
        value = opts["value"]
        if value is None:
            value = _reduce(stat, values, data, idx, path, metric)
        yield {"value": value, "extremes": (value,)}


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
        return radii[max_level if opts["align_zero"] else node.level], height or 0.55
    base = opts["base_radius"]
    available = radii[0] - base
    if height is not None and height > available and not isclose(height, available, rel_tol=1e-8):
        raise ValueError("Inner height must fit between base_radius and inner_radius")
    return base, height or available


def _marks(b, data, radii, index, layer):
    kind, mapping, defaults, paths = layer
    s = b.summary
    inside, ending = index
    if paths.keys() - inside.keys():
        raise ValueError(
            f"Unknown {kind} path: {paths.keys() - inside.keys()}. Supply the complete path"
        )
    max_level = int(s.nodes.level.max())
    positions, levels = _positions(kind, defaults, max_level)
    if "inner_out" in positions:
        if defaults["base_radius"] is None:
            defaults = {**defaults, "base_radius": 0 if kind == "polarbar" else radii[0] / 4}
        if defaults["base_radius"] >= radii[0]:
            raise ValueError("base_radius must be smaller than a positive inner_radius")
    inputs = _inputs(kind, data, s, mapping)
    if inputs[2]:
        keys = list(dict.fromkeys(inputs[2]))
        fills = defaults["stack_fills"]
        if isinstance(fills, str) and len(keys) > 1:
            raise ValueError("Supply one stack_fills colour for every group or use fill")
        colors = palette(fills, keys, b.style["series"], keep_alpha=True)
    else:
        colors = palette(b.style.get("blocks_colors"), s.root_order, b.style["blocks"])
    for pos in positions:
        exposed = pos == "outer_out" or (pos == "rim" and not defaults["allow_overlap"])
        for node in s.nodes.itertuples(index=False):
            path = node.path
            if pos != "outer_out" and node.level not in levels:
                continue
            if exposed and path not in ending:
                continue
            rows = ending[path] if exposed else inside[path]
            opts = {**defaults, **paths.get(path, {})}
            if not opts["show"]:
                continue
            origin, height = _placement(node, pos, opts, radii, max_level)
            if not np.isfinite(float(origin) + float(height)):
                raise ValueError("Radial extent overflows. Reduce height or inner_radius")
            span = (node.end - node.start) * len(rows) / node.count
            pad = (1 - opts["width"]) * span / 2
            start, end = node.start + pad, node.start + span - pad
            for result in _summaries(kind, data, rows, path, opts, inputs, colors):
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
                    start=start,
                    end=end,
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
        add(xy(mid, r1), marker=rec["fill"], size=opts["size"])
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


def add_overlays(b, data, radii, layers):
    index = _index(data, b.summary.hierarchy)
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
        records.extend(marks)
    b.summary.overlays = pd.DataFrame(records)
    return outer
