"""Join layer observations to chart paths and compute their values and styles."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from inspect import signature
from numbers import Real

import numpy as np
import pandas as pd

from .chart import _BOX_FIELDS
from .core import _identifiers, names, number, statistic
from .polar import _PAINT, _validate


def path_rows(data, hierarchy):
    """Keep terminal and inclusive row lists separate for internal nodes."""
    inside, ending = defaultdict(list), defaultdict(list)
    columns = [_identifiers(data[name]) for name in hierarchy]
    for i, labels in enumerate(zip(*columns)):
        path = tuple(name for name in labels if name)
        if not labels[0]:
            raise ValueError(f"Missing layer root at row {i + 1}")
        if path != labels[: len(path)]:
            raise ValueError(f"Layer hierarchy skips a level at row {i + 1}")
        ending[path].append(i)
        for level in range(1, len(path) + 1):
            inside[path[:level]].append(i)
    return inside, ending


def layer_rows(layer, data, hierarchy, index, exposed):
    """Use the chart's paths to validate keys without changing any sector counts."""
    df = layer.options["df"]
    if df is None:
        return data, index[exposed]
    if "hierarchy" in layer.mapping:
        fields = names(layer.mapping["hierarchy"], "layer hierarchy")
    else:
        fields = [k for k in hierarchy if k in df]
        if not fields or fields != hierarchy[: len(fields)]:
            raise ValueError(
                "df needs consecutive hierarchy columns from the root or aes(hierarchy=...)"
            )
    if len(fields) > len(hierarchy) or any(k not in df for k in fields):
        raise ValueError(f"Check layer hierarchy depth and column names: {fields!r}")
    rows = path_rows(df, fields)
    for path in rows[1]:
        if path not in index[0]:
            raise ValueError(f"Unknown layer path {path!r} in df")
        if exposed and path not in index[1]:
            raise ValueError(f"No exposed terminal arc for path {path!r} in df")
    return df, rows[exposed]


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


def _numeric(series, key):
    if series.dtype.kind not in "iuf":
        raise ValueError(f"{key} needs a numeric value per row")
    values = series.to_numpy(dtype=float, na_value=np.nan)
    bad = np.flatnonzero(~np.isfinite(values))
    if bad.size:
        raise ValueError(f"Non-finite {key} at rows {(bad[:8] + 1).tolist()}")
    return values


def _reduce(stat, values, data, idx, path, metric):
    if stat == "identity":
        if len(idx) != 1:
            raise ValueError(
                f"stat='identity' needs one row per path or segment, got {len(idx)} at {path!r}"
            )
        return values[idx[0]]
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
        if not pd.api.types.is_scalar(result) or pd.isna(result):
            raise ValueError("expected one non-missing value")
        return result
    except Exception as e:
        raise ValueError(f"Statistic failed for {metric!r} at path {path!r}: {e}") from e


@dataclass
class Measurements:
    metric: object = None
    values: np.ndarray | None = None
    stacks: list | None = None
    wide: dict | None = None
    five: np.ndarray | None = None


def measurements(layer, data, metrics):
    kind, mapping, opts, _ = layer
    if kind == "polarboxplot" and opts["stat"] == "identity":
        five = np.column_stack([_numeric(_column(data, mapping[k], k), k) for k in _BOX_FIELDS])
        if (five[:, 1:] < five[:, :-1]).any():
            raise ValueError("Boxplot requires ymin <= lower <= middle <= upper <= ymax")
        return Measurements(five=five)
    if kind == "polarstackbar" and "metrics" in mapping:
        keys = names(mapping["metrics"], "stack metrics")
        return Measurements(wide={k: _numeric(_column(data, k, k), k) for k in keys})
    metric = mapping.get("polar_value")
    if (
        kind != "polarstackbar"
        and metric is None
        and opts["df"] is None
        and metrics
        and metrics[0] in data
    ):
        metric = metrics[0]
    if metric is None:
        if kind == "polarboxplot":
            raise ValueError("geom_polarboxplot needs aes(value=...) or a numeric metric")
        values = np.ones(len(data))
    else:
        values = _numeric(_column(data, metric, "polar_value"), "polar_value")
    stacks = None
    if kind == "polarstackbar":
        if "polar_stack" not in mapping:
            raise ValueError("geom_polarstackbar requires aes(stack=...) or aes(metrics=...)")
        stacks = _identifiers(_column(data, mapping["polar_stack"], "polar_stack"))
        if "" in stacks:
            raise ValueError("Missing or blank stack identifiers")
    return Measurements(metric, values, stacks)


def _box(x, opts):
    lower, middle, upper = np.quantile(x, [0.25, 0.5, 0.75])
    gap = (upper - lower) * opts["coef"]
    mask = (x < lower - gap) | (x > upper + gap)
    inliers = x[~mask]
    whisker_min = min(lower, inliers.min()) if len(inliers) else lower
    whisker_max = max(upper, inliers.max()) if len(inliers) else upper
    outliers = tuple(x[mask]) if opts["outliers"] else ()
    return (whisker_min, lower, middle, upper, whisker_max), outliers


def summaries(kind, data, idx, path, opts, inputs, colors):
    if kind == "polarboxplot":
        if inputs.five is None:
            five, outliers = _box(inputs.values[idx], opts)
        else:
            if len(idx) != 1:
                raise ValueError(f"Boxplot stat='identity' needs one row per path at {path!r}")
            five, outliers = inputs.five[idx[0]], ()
        low, lower, middle, upper, high = five
        yield {
            "value": middle,
            "lower": lower,
            "middle": middle,
            "upper": upper,
            "whisker_min": low,
            "whisker_max": high,
            "outliers": outliers,
            "extremes": (low, high, *outliers),
        }
        return

    def aggregate(metric, values, rows):
        stat = opts["stat"]
        if stat is None:
            stat = "n" if metric is None else "mean"
        return number(_reduce(stat, values, data, rows, path, metric), "stat result")

    if kind != "polarstackbar":
        value = opts["value"]
        if value is None:
            value = aggregate(inputs.metric, inputs.values, idx)
        yield {"value": value, "extremes": (value,)}
        return
    groups = defaultdict(list)
    if inputs.stacks is not None:
        for i in idx:
            groups[inputs.stacks[i]].append(i)
    end = 0.0
    for category in colors:
        if inputs.wide is not None:
            value = aggregate(category, inputs.wide[category], idx)
        elif category in groups:
            value = aggregate(inputs.metric, inputs.values, groups[category])
        else:
            continue
        base = end
        end += value
        yield {"value": value, "stack": category, "extremes": (base, end)}


def _per_path(key, values, paths):
    if not isinstance(values, Mapping):
        if len(values) != len(paths):
            raise ValueError(f"{key} needs {len(paths)} items in displayed path order")
        return dict(zip(paths, values))
    result = {}
    for arg, v in values.items():
        path = names(arg.split("/") if isinstance(arg, str) else arg)
        if path not in paths or path in result:
            raise ValueError(f"Unknown or duplicate {key} path {path!r}")
        result[path] = v
    return result


def _gradient(values):
    lo, hi = min(values), max(values)
    start, end = np.array([216, 234, 243]), np.array([23, 71, 107])
    for value in values:
        fraction = (value - lo) / (hi - lo) if hi > lo else 0.5
        rgb = np.rint(start + fraction * (end - start)).astype(int)
        yield "#{:02x}{:02x}{:02x}".format(*rgb)


def styles(layer, data, paths):
    """Resolve mapped columns, positional and keyed values before path overrides."""
    kind, mapping, defaults, overrides = layer
    result = {path: {} for path in paths}
    for key, spec in mapping.items():
        if key in {"hierarchy", "metrics", "polar_value", "polar_stack", *_BOX_FIELDS}:
            continue
        series = _column(data, spec, key)
        numeric = series.dtype.kind in "iuf"
        stat = defaults["style_stat"].get(key, "mean" if numeric else "mode")
        if series.isna().any():
            raise ValueError(f"Missing values in {key}")
        values = _numeric(series, key) if numeric else series.to_numpy(dtype=object)
        reduced = [_reduce(stat, values, data, rows, path, key) for path, rows in paths.items()]
        if (
            key in _PAINT
            and reduced
            and all(isinstance(v, Real) and not isinstance(v, bool) for v in reduced)
        ):
            reduced = _gradient([number(v, key) for v in reduced])
        for path, value in zip(paths, reduced):
            if isinstance(value, np.generic):
                value = value.item()
            if key == "linetype" and isinstance(value, float) and value.is_integer():
                value = int(value)
            result[path][key] = value
    for key, values in defaults["_manual"].items():
        for path, value in _per_path(key, values, paths).items():
            if value is None:
                raise ValueError(f"Missing {key} for path {path!r}")
            result[path][key] = value
    for path, style in result.items():
        style.update(overrides.get(path, {}))
        _validate(kind, style)
        result[path] = {**defaults, **style}
    return result
