"""Backend-independent statistics and clockwise sector geometry."""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from inspect import signature
from numbers import Real

import numpy as np
import pandas as pd


def number(x, name):
    if isinstance(x, bool) or not isinstance(x, Real) or not math.isfinite(x):
        raise ValueError(f"{name} must be a finite number")
    return float(x)


def value_limits(auto, ylim=None, ymin=None, ymax=None, *, radar_limits=None):
    """Resolve optional paired or one-sided data bounds without clipping observations."""
    if radar_limits is not None and any(v is not None for v in (ylim, ymin, ymax)):
        raise ValueError("Supply radar_limits, ylim or ymin/ymax separately")
    if ylim is not None and (ymin is not None or ymax is not None):
        raise ValueError("Use either ylim or ymin/ymax")
    name = "radar_limits" if radar_limits is not None else "ylim"
    pair = radar_limits if radar_limits is not None else ylim
    if pair is not None:
        try:
            low, high = pair
        except (TypeError, ValueError) as e:
            raise ValueError(f"{name} must contain two numbers") from e
        lo, hi = number(low, name), number(high, name)
    else:
        lo = number(ymin, "ymin") if ymin is not None else auto[0]
        hi = number(ymax, "ymax") if ymax is not None else auto[1]
    if not 0 < hi - lo < math.inf:
        raise ValueError(f"{name} must have increasing finite bounds (ymin < ymax)")
    return lo, hi


def names(x, name="path"):
    try:
        items = (x,) if isinstance(x, str) else () if x is None else tuple(x)
    except TypeError as e:
        raise ValueError(f"{name} needs a string or sequence of strings") from e
    if not items or not all(isinstance(s, str) and s.strip() for s in items):
        raise ValueError(f"{name} needs nonempty strings")
    if name != "path" and len(set(items)) != len(items):
        raise ValueError(f"duplicate {name}")
    return items


def ordered(items, order, partial=False):
    items = list(dict.fromkeys(items))
    if order is None:
        return items
    order = names(order, "order")
    supplied = set(order)
    if supplied - set(items) or (not partial and supplied != set(items)):
        raise ValueError(f"Order {order} incompatible with {items}")
    return [*order, *(s for s in items if s not in supplied)]


def path_id(path):
    return ".".join(s.encode("utf-8").hex() for s in path)


def _identifiers(s):
    def clean(x):
        if not pd.api.types.is_scalar(x):
            raise ValueError(f"Invalid identifier in {s.name}")
        if pd.isna(x):
            return ""
        if isinstance(x, (bool, np.bool_)):
            return str(x).upper()
        if isinstance(x, Real):
            if not math.isfinite(x):
                raise ValueError(f"Infinite identifier in {s.name}")
            if float(x).is_integer():
                return str(int(x))
        elif not isinstance(x, str):
            raise TypeError(f"Invalid identifier in {s.name}")
        return str(x).strip()

    return [clean(x) for x in s]


def _sd(x):
    return np.std(x, ddof=1) if len(x) > 1 else np.nan


def mode(x):
    return Counter(x).most_common(1)[0][0]


STATS = {
    "mean": np.mean,
    "median": np.median,
    "min": np.min,
    "max": np.max,
    "sum": np.sum,
    "first": lambda x: x[0],
    "last": lambda x: x[-1],
    "mode": mode,
    "n": len,
    "n_distinct": lambda x: len(set(x)),
    "var": lambda x: np.var(x, ddof=1) if len(x) > 1 else np.nan,
    "sd": _sd,
    "se": lambda x: _sd(x) / np.sqrt(len(x)),
    "cv": lambda x: _sd(x) / abs(np.mean(x)),
    "mad": lambda x: 1.4826 * np.median(np.abs(x - np.median(x))),
    "iqr": lambda x: np.quantile(x, 0.75) - np.quantile(x, 0.25),
    "range": np.ptp,
    "rms": lambda x: np.sqrt(np.mean(x**2)),
    "trimmed_mean": lambda x: np.mean(np.sort(x)[len(x) // 10 : len(x) - len(x) // 10]),
    "geometric_mean": lambda x: np.exp(np.mean(np.log(x))),
    "harmonic_mean": lambda x: 1 / np.mean(1 / x) if np.all(x > 0) else np.nan,
    "q1": lambda x: np.quantile(x, 0.25),
    "q3": lambda x: np.quantile(x, 0.75),
}


def statistic(stat):
    if callable(stat):
        return "custom", stat
    if stat is None or stat is pd.NA:
        return "na", None
    if not isinstance(stat, str):
        raise TypeError("stat must be a string, callable or None")
    key = stat.lower()
    key = {"variance": "var", "std": "sd", "stdev": "sd", "sem": "se", "count": "n"}.get(key, key)
    if key in ("na", "echofalse"):
        return key, None
    if re.fullmatch(r"p(\d{1,2}|100)", key):
        return key, lambda x: np.quantile(x, int(key[1:]) / 100)
    if key not in STATS:
        raise ValueError(f"Unknown stat {stat!r}. For manual scores use scale_radar_manual()")
    return key, STATS[key]


def _manual(values, roots, series, field):
    if isinstance(values, pd.DataFrame):
        if field not in values or not values.columns.is_unique:
            raise ValueError(f"Manual table needs {field}")
        values = values.set_index(pd.Index(_identifiers(values[field]))).drop(columns=[field])
        if not values.index.is_unique:
            raise ValueError("Duplicate manual root")
        if series:
            if set(series) - set(values):
                raise ValueError("Missing manual metric")
            values = values[series]
        values = values.to_dict()
    if not isinstance(values, Mapping) or not values:
        raise ValueError("Supply manual scores keyed by root")
    if not isinstance(next(iter(values.values())), Mapping):
        if len(series) > 1:
            raise ValueError("Supply manual scores per metric")
        values = {series[0] if series else "value": values}
    ordered(values, series or list(values))
    for row in values.values():
        if not isinstance(row, Mapping):
            raise TypeError("Expected a mapping per series")
        ordered(row, roots)
    return pd.DataFrame(
        [[number(values[k][r], "manual score") for r in roots] for k in (series or values)],
        index=series or list(values),
        columns=roots,
    )


def _scores(data, metrics, series, roots, rows, method, fun):
    context = set()
    if method == "algorithm":
        try:
            context = set(list(signature(fun).parameters)[1:])
        except (ValueError, TypeError):
            pass
    arrays = {}
    for col in metrics:
        s = data[col]
        if s.dtype.kind not in "iuf":
            raise ValueError(f"Metric {col!r} must be numeric")
        v = s.to_numpy(dtype=float, na_value=np.nan)
        bad = np.flatnonzero(~np.isfinite(v))
        if bad.size:
            raise ValueError(f"Non-finite {col!r} at rows {(bad[:8] + 1).tolist()}")
        arrays[col] = v
    result = []
    for col in series:
        values = []
        for root in roots:
            ix = rows[root]
            args = {"metric": col, "root": root}
            if "data" in context:
                args["data"] = data.iloc[ix].copy()
            try:
                with np.errstate(all="ignore"):
                    value = fun(arrays[col][ix], **{k: v for k, v in args.items() if k in context})
                values.append(number(value, "stat result"))
            except Exception as e:
                raise ValueError(f"Statistic failed for {root!r}, metric {col!r}: {e}") from e
        result.append(values)
    return pd.DataFrame(result, index=series, columns=roots)


def _widths(weights, span, rule):
    values, unit = rule or ({}, "count")
    if set(values) - weights.keys():
        raise ValueError(f"Unknown width key in {values}")
    if unit == "radius":
        weights = {k: values.get(k, 1) for k in weights}
    if unit != "degree":
        scale = max(weights.values())
        weights = {k: v / scale for k, v in weights.items()}
        total = sum(weights.values())
        return [span * v / total for v in weights.values()]
    remainder = span - math.radians(sum(values.values()))
    missing = sum(w for k, w in weights.items() if k not in values)
    if (missing and remainder <= 0) or (not missing and abs(remainder) > span * 1e-10):
        raise ValueError(f"Degree widths must fit {math.degrees(span):g} degrees")
    return [
        math.radians(values[k]) if k in values else remainder * w / missing
        for k, w in weights.items()
    ]


def _channels(data, mapping):
    channels = {}
    for key, spec in mapping.items():
        if isinstance(spec, str):
            if spec not in data:
                raise ValueError(f"Missing column {spec!r} for {key}")
            v = data[spec]
        else:
            v = spec(data) if callable(spec) else spec
        if pd.api.types.is_scalar(v):
            v = [v] * len(data)
        if len(v) != len(data):
            raise ValueError(f"{key} needs one value per row")
        s = pd.Series(v)
        numeric = s.dtype.kind in "iuf"
        if key == "sunburst_alpha" and not numeric:
            raise ValueError("sunburst_alpha must be numeric")
        if numeric:
            arr = s.to_numpy(dtype=float, na_value=np.nan)
            if np.isinf(arr).any():
                raise ValueError(f"Infinite values in {key}")
        else:
            arr = s.to_numpy(dtype=object)
        channels[key] = (arr, numeric)
    return channels


def _layout(columns, roots, radius, style, span, offset, orders, widths, branch, channels):
    # Every active row has one parent. Rows ending early reserve an unpainted interval.
    total = len(columns[0])
    parents = {(): (list(range(total)), 0, span)}
    root_counts = Counter(columns[0])
    result = []
    used = set()
    for depth, column in enumerate(columns, 1):
        next_level = {}
        for path, (rows, a, b) in parents.items():
            children = {}
            for i in rows:
                if column[i]:
                    children.setdefault(column[i], []).append(i)
            if not children:
                continue
            pid = path_id(path)
            used.add(pid)
            keys = roots if not path else ordered(children, branch.get(pid))
            keys = ordered(keys, orders.get(pid), partial=True)
            weights = {k: 1 if not path and radius == "uniform" else len(children[k]) for k in keys}
            if path:
                a += (b - a) * (len(rows) - sum(weights.values())) / len(rows)
            sizes = _widths(weights, b - a, widths.get(pid))
            if not path:
                a = -(sizes[0] if style == "circle" else span) / 2
                b = a + span
            for j, (key, size) in enumerate(zip(keys, sizes)):
                end = b if j == len(keys) - 1 else a + size
                if size <= 0 or end + offset <= a + offset:
                    raise ValueError("Sector too narrow for floating point precision")
                child = path + (key,)
                ix = children[key]
                root = child[0]
                n = len(ix)
                node = {
                    "path": child,
                    "id": path_id(child),
                    "parent_id": pid or None,
                    "root_id": path_id((root,)),
                    "level": depth,
                    "label": key,
                    "root": root,
                    "count": n,
                    "parent_count": len(rows),
                    "root_count": root_counts[root],
                    "total_count": total,
                    "parent_proportion": n / len(rows),
                    "global_proportion": n / total,
                    "root_proportion": n / root_counts[root],
                    "start": a + offset,
                    "end": end + offset,
                    "midpoint": (a + end) / 2 + offset,
                    "degrees": math.degrees(end - a),
                }
                for channel, (arr, numeric) in channels.items():
                    v = arr[ix]
                    v = v[pd.notna(v)]
                    node[channel] = (np.mean(v) if numeric else mode(v)) if len(v) else np.nan
                result.append(node)
                next_level[child] = (ix, a, end)
                a = end
        parents = next_level
        if not parents:
            break
    if (set(branch) | set(orders) | set(widths)) - used:
        raise ValueError("Unknown or terminal parent path")
    return pd.DataFrame(result).sort_values(["start", "level"], ignore_index=True)


@dataclass
class Summary:
    radar: pd.DataFrame
    nodes: pd.DataFrame
    radar_limits: tuple
    style: str
    radius: str
    span: float
    rotation: float
    layout: str
    stat: str
    angles: pd.Series
    metrics: list
    hierarchy: list
    group_order: list
    root_order: list
    n: int
    inner_radius: float | None = None
    sunburst_radii: tuple | None = None
    overlays: pd.DataFrame = field(default_factory=pd.DataFrame)

    def __getitem__(self, key):
        return getattr(self, key)


def radar_sunburst_data(
    data,
    metrics=None,
    group=None,
    hierarchy=None,
    radar_limits=None,
    group_order=None,
    root_order=None,
    branch_order=None,
    stat="mean",
    radius="count",
    style="circle",
    fan_angle=None,
    fandegree=None,
    rotation=0,
    *,
    ylim=None,
    ymin=None,
    ymax=None,
    _orders=None,
    _widths=None,
    _override=None,
    _channels_map=None,
):
    """Return scores, angles in clockwise radians and a table of counted paths.

    Set the numeric radar domain with ylim=(low, high), radar_limits=(low, high)
    or one or both of ymin and ymax. An omitted end keeps its automatic bound.
    All values used by the radar must fall inside the domain.
    """
    if not isinstance(data, pd.DataFrame):
        raise TypeError("data must be a pandas DataFrame")
    if data.empty:
        raise ValueError("data must not be empty")
    names(data.columns, "column names")
    hierarchy = list(names(hierarchy, "hierarchy"))
    metrics = [] if metrics is None else list(names(metrics, "metrics"))
    if style not in ("circle", "semicircle", "fan") or radius not in ("count", "uniform"):
        raise ValueError("Use circle, semicircle or fan with count or uniform")
    if fan_angle is not None and (
        fandegree is not None or not 0 < number(fan_angle, "fan_angle") <= 180
    ):
        raise ValueError("Use fan_angle up to 180 or fandegree alone")
    degree = number(fandegree if fandegree is not None else (fan_angle or 120), "fandegree")
    if not 0 < degree < 360:
        raise ValueError("fandegree must be between 0 and 360")
    span = math.radians({"circle": 360, "semicircle": 180, "fan": degree}[style])
    rotation = number(rotation, "rotation") % 360
    offset = math.radians(rotation)
    method, fun = statistic(stat)
    if group is not None:
        if not isinstance(group, str) or len(metrics) < 3 or method != "mean" or _override:
            raise ValueError("group mode needs a group column, at least three metrics and mean")
    elif set(metrics) & set(hierarchy):
        raise ValueError("metrics and hierarchy must be separate")
    if _override and method != "echofalse":
        method, fun = _override
    compute = method not in ("na", "echofalse", "manual")
    if compute and not metrics:
        raise ValueError("Supply metrics or stat='NA' / 'echofalse'")
    for col in hierarchy + ([group] if group is not None else []) + (metrics if compute else []):
        if col not in data:
            raise ValueError(f"Missing column {col!r}")
    columns = [_identifiers(data[k]) for k in hierarchy]
    rows = {}
    for i, root in enumerate(columns[0]):
        if not root:
            raise ValueError(f"Missing root at row {i + 1}")
        rows.setdefault(root, []).append(i)
    for left, right in itertools.pairwise(columns):
        for i, (a, b) in enumerate(zip(left, right)):
            if not a and b:
                raise ValueError(f"Hierarchy skips a level at row {i + 1}")
    orders = _orders or {}
    roots = ordered(ordered(rows, root_order), orders.get(""), True)
    if branch_order is not None and (not isinstance(branch_order, Mapping) or "" in branch_order):
        raise ValueError("branch_order must map parent IDs to sibling orders")
    nodes = _layout(
        columns,
        roots,
        radius,
        style,
        span,
        offset,
        orders,
        _widths or {},
        branch_order or {},
        _channels(data, _channels_map or {}),
    )
    if group is None:
        series = ordered(metrics, group_order)
        angles = nodes.loc[nodes.level == 1, "midpoint"].to_numpy()
        if method in ("na", "echofalse"):
            radar = pd.DataFrame(columns=roots, dtype=float)
        else:
            if len(roots) < (3 if style == "circle" else 2):
                raise ValueError("Need three roots for a circle or two for an open profile")
            if method == "manual":
                radar = _manual(fun, roots, series, hierarchy[0])
                if not metrics:
                    metrics = series = list(radar.index)
            else:
                radar = _scores(data, metrics, series, roots, rows, method, fun)
        values = radar.to_numpy()
    else:
        groups = _identifiers(data[group])
        if "" in groups:
            raise ValueError("Missing or blank group identifier")
        series = ordered(groups, group_order)
        by_group = {k: [] for k in series}
        for i, g in enumerate(groups):
            by_group[g].append(i)
        radar = _scores(data, metrics, metrics, series, by_group, method, fun).T
        values = data[metrics].to_numpy(dtype=float)
        step = span / len(metrics)
        angles = (
            offset
            + step * np.arange(len(metrics))
            + (0 if style == "circle" else (step - span) / 2)
        )
    if values.size:
        lo, hi = float(values.min()), float(values.max())
        pad = (hi - lo) * 0.05 if hi != lo else max(1, abs(lo) * 0.05)
        auto = (lo - pad, hi + pad)
    else:
        auto = (
            0 if ymax is None else min(0, number(ymax, "ymax") - 1),
            1 if ymin is None else max(1, number(ymin, "ymin") + 1),
        )
    lo, hi = value_limits(auto, ylim, ymin, ymax, radar_limits=radar_limits)
    if values.size and (values.min() < lo or values.max() > hi):
        raise ValueError("radar_limits (ylim, ymin/ymax) must contain all plotted scores")
    return Summary(
        radar,
        nodes,
        (lo, hi),
        style,
        radius,
        span,
        rotation,
        "root" if group is None else "group",
        method,
        pd.Series(angles, index=radar.columns),
        metrics,
        hierarchy,
        series,
        roots,
        len(data),
    )
