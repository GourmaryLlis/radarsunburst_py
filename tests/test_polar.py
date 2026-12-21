"""Numerical and renderer checks for plots with a shared sunburst layout."""

from io import BytesIO

import numpy as np
import pandas as pd
import pytest
from matplotlib import colors as mc
from matplotlib import pyplot as plt

import radarsunburst as rs
import radarsunburst_py as alias


@pytest.fixture
def rows():
    # A and A / u each have both terminal rows and children. B ends at level 2.
    # A non-default index catches positional grouping that uses DataFrame labels.
    return pd.DataFrame(
        {
            "root": list("AAAAABBBCC"),
            "child": list("uuuu") + [None] + list("uuuvv"),
            "leaf": ["p", "p", "q", None, None, None, None, None, "t", "t"],
            "v": [2, 4, 7, 9, 10, 3, 7, 8, 1, 1],
            "key": list("yxxxyyxxyy"),
        },
        index=range(11, 21),
    )


def chart(rows, **kwargs):
    return rs.radar_sunburst(
        rows,
        hierarchy=["root", "child", "leaf"],
        stat="echofalse",
        inner_radius=1.5,
        sunburst_radii=[1.5, 2, 2.4, 3],
        **kwargs,
    )


def overlays(p):
    return rs.radsun_extract(p, "overlays")


def test_inner_radius_and_limits(rows):
    args = {"data": rows, "metrics": "v", "hierarchy": "root"}
    p = rs.radar_sunburst(**args, inner_radius=1.75, radar_gap=0.25, ylim=[0, 10])
    b = p.build()
    assert b.summary.radar_limits == (0, 10)
    np.testing.assert_allclose(np.hypot(b.points.x, b.points.y), np.array([6.4, 6, 1]) * 0.15)
    block = next(mark for mark in b.primitives if mark["role"] == "blocks")
    assert np.linalg.norm(block["xy"], axis=1).min() == pytest.approx(1.75)
    auto = rs.radar_sunburst_data(**args).radar_limits
    assert rs.radar_sunburst_data(**args, ymin=0).radar_limits == (0, auto[1])
    assert rs.radar_sunburst_data(**args, ymax=8).radar_limits == (auto[0], 8)
    assert rs.radar_sunburst_data(**args, ymin=-1, ymax=9).radar_limits == (-1, 9)

    q = rs.radar_sunburst(**args, inner_radius=2, radar_radius=0.5, ylim=[0, 10])
    pts = rs.radsun_extract(q, "points")
    np.testing.assert_allclose(np.hypot(pts.x, pts.y), np.array([6.4, 6, 1]) * 0.05)


@pytest.mark.parametrize(
    "options",
    [
        {"inner_radius": -1},
        {"inner_radius": 0},
        {"inner_radius": 1, "radar_radius": 1, "radar_gap": 0.1},
        {"inner_radius": 1, "sunburst_radii": [2, 3]},
        {"ylim": [0, 10], "radar_limits": [0, 10]},
        {"ymax": 8, "ylim": [0, 10]},
        {"ylim": [3, 2]},
        {"ymin": 2},
        {"ymax": np.inf},
    ],
)
def test_invalid_radius_or_limits(rows, options):
    with pytest.raises((ValueError, TypeError)):
        rs.radar_sunburst(rows, "v", hierarchy="root", **options).build()


@pytest.mark.parametrize("align", [False, True])
def test_terminal_rows_and_zero_alignment(rows, align):
    p = (
        chart(rows, style="fan", fandegree=210, rotation=-20)
        + rs.geom_polarbar(rs.aes(value="v"), align_zero=align, height=0.5, ylim=[0, 10])
        + rs.order_root_manual("B")
        + rs.order_layer_manual(["A", "u"], "q")
        + rs.radius_root_manual({"A": 100})
    )
    b = p.build()
    marks = overlays(b)
    assert marks["path"].is_unique and len(marks) == 6
    assert set(marks.position) == {"outer_out"}
    expected = {
        ("A",): (10, 2),
        ("A", "u"): (9, 2.4),
        ("A", "u", "p"): (3, 3),
        ("A", "u", "q"): (7, 3),
        ("B", "u"): (6, 2.4),
        ("C", "v", "t"): (1, 3),
    }
    for rec in marks.itertuples():
        value, end = expected[rec.path]
        assert rec.value == pytest.approx(value)
        assert rec.baseline == pytest.approx(3 if align else end)
        assert rec.r1 == pytest.approx(rec.baseline + value * 0.05)
    # The terminal rows in A and A / u each own 20 degrees before any children.
    parent = b.summary.nodes.loc[b.summary.nodes.label == "A"].iloc[0]
    mids = {m.path: (m.start + m.end) / 2 for m in marks.itertuples()}
    for key, offset in [(("A",), 10), (("A", "u"), 30), (("A", "u", "q"), 50)]:
        assert np.rad2deg(mids[key] - parent.start) == pytest.approx(offset)


def test_independent_positions_and_local_mapping(rows):
    p = (
        rs.ggplot(rows, rs.aes(hierarchy="root", polar_value="v"))
        + rs.geom_radsun(stat="NA", inner_radius=2)
        + rs.geom_polarbar(inner_in=True, inner_out=True, outer_out=False, ymax=10)
        + rs.geom_polarlollipop(rs.aes(value=lambda d: d.v * 2), stat="p50")
    )
    marks = overlays(p)
    assert len(marks) == 9
    a = marks[marks.path.map(lambda path: path == ("A",))].set_index("position")
    assert a.loc["inner_in", "r1"] == pytest.approx(2 - 2 * 0.64)
    assert a.loc["inner_out", "r1"] == pytest.approx(2 * 0.64)
    assert a.loc["outer_out", "value"] == pytest.approx(14)
    assert a.loc["outer_out", "geom"] == "polarlollipop"


def test_flower_path_controls_and_overlap(rows):
    p = chart(rows) + rs.geom_flower(
        rs.aes(value="v"), levels=[1, 2], height=3, ymax=10, stat="max"
    )
    assert len(overlays(p)) == 6
    assert overlays(p).r1.max() <= 1.5
    q = p + rs.flower_manual(
        path1="A",
        show1=False,
        path2=["A", "u"],
        fill2="navy",
        value2=5,
        tip2=0.4,
        curvature2=0.8,
        bend2=0.7,
        alpha2=0.3,
        col2="red",
        linewidth2=0.8,
    )
    marks = overlays(q)
    assert len(marks) == 5
    scores = dict(zip(marks.path, marks.value))
    assert ("A",) not in scores and scores["A", "u"] == 5
    assert scores["B", "u"] == 8
    local = marks.loc[marks.path.map(lambda path: path == ("A", "u"))].iloc[0]
    assert local["fill"] == "#000080" and local.color == "#ff0000"
    assert (local.alpha, local.linewidth, local.curvature, local.bend) == (0.3, 0.8, 0.8, 0.7)
    tip = local.start + (local.end - local.start) * 0.4
    np.testing.assert_allclose([local.x, local.y], np.array([np.sin(tip), np.cos(tip)]) * local.r1)
    shape = next(
        mark for mark in q.build().primitives if mark["role"] == "flower" and mark["id"] == local.id
    )
    assert np.linalg.norm(shape["xy"] - [local.x, local.y], axis=1).min() < 1e-10
    assert len(overlays(p)) == 6
    touching = chart(rows) + rs.geom_flower(
        rs.aes(value="v"), height=3, ymax=10, stat="max", allow_overlap=True
    )
    assert overlays(touching).r1.max() == pytest.approx(3)


def test_flower_algorithm_and_path_precedence(rows):
    def last(x, path, root, metric, data):
        assert path[0] == root == data.root.iloc[0]
        assert metric == "v"
        np.testing.assert_array_equal(x, data.v)
        return x[-1]

    p = (
        rs.radar_sunburst(rows, "v", hierarchy=["root", "child"], stat=None)
        + rs.geom_flower(levels="all")
        + rs.algorithm_flower_manual(last)
        + rs.flower_shape_manual(curvature=0.4, path1="A", stat1="first")
        + rs.flower_fill_manual(path="B", fil="red")
        + rs.flower_color_manual(path="C", col="blue")
    )
    marks = overlays(p)
    scores = dict(zip(marks.path, marks.value))
    assert scores[("A",)] == 2
    assert scores["A", "u"] == 9
    assert scores[("B",)] == 8


def test_flower_manual_root_scores_and_selective_display(rows):
    p = (
        chart(rows)
        + rs.geom_flower(show=False)
        + rs.flower_manual(path1="A", show1=True, path2="C", show2=True)
        + rs.scale_flower_manual({"C": 11, "B": 4, "A": 9})
    )
    marks = overlays(p)
    assert dict(zip(marks.path, marks.value)) == {("A",): 9, ("C",): 11}
    with pytest.raises((TypeError, ValueError)):
        rs.scale_flower_manual({"C": np.inf})


@pytest.mark.parametrize("align", [False, True])
def test_signed_outer_bars_with_different_heights(rows, align):
    p = (
        chart(rows)
        + rs.geom_polarbar(
            rs.aes(value=lambda d: d.v - 5), ylim=(-5, 5), height=1, align_zero=align
        )
        + rs.polarbar_manual(path="A", height=0.4)
    )
    marks = overlays(p)
    if align:
        np.testing.assert_allclose(marks.baseline, 3.5)
    else:
        local = marks.loc[marks.path.map(lambda path: path == ("A",))].iloc[0]
        assert local.baseline == pytest.approx(2.2)
    np.testing.assert_allclose(marks.r1, marks.baseline + marks.height * marks.value / 10)


@pytest.mark.parametrize("overlap,expected", [(True, [2, 2, 2]), (False, [3, 2.4, 3])])
def test_rim_petals_clear_descendants(rows, overlap, expected):
    p = chart(rows) + rs.geom_flower(origin="rim", allow_overlap=overlap)
    marks = overlays(p).sort_values("path")
    np.testing.assert_allclose(marks.baseline, expected)
    np.testing.assert_allclose(marks.value, [5, 3, 2])


def test_stacked_values_and_counts(rows):
    base = chart(rows)
    p = base + rs.geom_polarstackbar(
        rs.aes(stack="key", value="v"),
        stack_fills={"x": "pink", "y": "teal"},
        height=1,
        ylim=[0, 20],
    )
    marks = overlays(p)
    both = marks[marks.path.map(lambda path: path == ("B", "u"))].sort_values("r0")
    assert dict(zip(both["stack"], both.value)) == {"y": 3, "x": 15}
    assert both.r0.iloc[1] == pytest.approx(both.r1.iloc[0])
    assert both.r1.iloc[1] == pytest.approx(3.9)
    counts = overlays(base + rs.geom_polarstackbar(rs.aes(polar_stack="key")))
    assert counts.value.sum() == len(rows)


def test_diverging_stacks_use_both_cumulative_extremes():
    d = pd.DataFrame({"g": list("AAABC"), "part": list("xyzxz"), "v": [-2, -3, 6, 0, 9]})
    p = rs.radar_sunburst(d, "v", hierarchy="g", stat="NA", inner_radius=1)
    mapping = rs.aes(stack="part")
    marks = overlays(p + rs.geom_polarstackbar(mapping, height=1.4))
    np.testing.assert_allclose(marks.ymin, -5)
    np.testing.assert_allclose(marks.ymax, 9)
    np.testing.assert_allclose(marks.baseline, 2.05)
    assert marks.r1.min() == pytest.approx(1.55)
    assert marks.r1.max() == pytest.approx(2.95)
    with pytest.raises(ValueError):
        (p + rs.geom_polarstackbar(mapping, ylim=[-4, 9])).build()


def test_boxplot_uses_raw_samples_and_whiskers(rows):
    d = rows.copy()
    d["v"] = [1, 2, 3, 4, 99, 2, 2, 2, 3, 3]
    p = chart(d) + rs.geom_polarboxplot(rs.aes(value="v"), inner_in=True, outer_out=False)
    marks = overlays(p).sort_values("path")
    columns = ["whisker_min", "lower", "middle", "upper", "whisker_max"]
    np.testing.assert_allclose(
        marks[columns].to_numpy(dtype=float), [[1, 2, 3, 4, 4], [2] * 5, [3] * 5]
    )
    assert marks.ymax.max() == 99
    hidden = chart(d) + rs.geom_polarboxplot(
        rs.aes(value="v"), inner_in=True, outer_out=False, outliers=False
    )
    assert overlays(hidden).ymax.max() == 4
    local = p + rs.polarboxplot_manual(path="A", outliers=False)
    assert overlays(local).ymax.max() == 4


@pytest.mark.parametrize(
    "name",
    ["flower", "polarbar", "polarstackbar", "polarlollipop", "polarboxplot"],
)
def test_overlay_renderers_and_aliases(rows, name):
    geom = getattr(rs, f"geom_{name}")
    manual = getattr(rs, f"{name}_manual")
    assert geom is getattr(alias, f"geom_{name}")
    assert manual is getattr(alias, f"{name}_manual")
    mapping = rs.aes(value="v", stack="key") if name == "polarstackbar" else rs.aes(value="v")
    p = (
        chart(rows, style="fan", fandegree=185, rotation=49)
        + geom(mapping)
        + manual(path="A", colour="navy", alpha=0.6)
        + rs.theme_radsun_night()
    )
    b = p.build()
    pd.testing.assert_frame_equal(overlays(b), overlays(p))
    for item in b.primitives:
        for i, (low, high) in enumerate(b.bounds):
            assert np.all((low <= item["xy"][:, i]) & (item["xy"][:, i] <= high))
    buf = BytesIO()
    p.save(buf, format="png", dpi=35)
    assert buf.getvalue().startswith(b"\x89PNG")
    traces = p.to_plotly().data
    assert any(
        trace.hoverinfo == "text" and isinstance(trace.text, str) and name in trace.text
        for trace in traces
    )


def plotly_alpha(color):
    if color.startswith("rgba("):
        return float(color.rsplit(",", 1)[1].rstrip(")"))
    return mc.to_rgba(color)[3]


@pytest.mark.parametrize(
    "geom, options, face, edge",
    [
        (rs.geom_flower, {"fill": "transparent", "color": "#ff000080"}, 0, 64 / 255),
        (rs.geom_polarbar, {"fill": "#00800080", "color": "none"}, 64 / 255, 0),
        (
            rs.geom_polarstackbar,
            {"mapping": rs.aes(stack="key"), "stack_fills": {"y": "#12345680"}},
            64 / 255,
            0.5,
        ),
    ],
)
def test_polar_face_and_outline_alpha(rows, geom, options, face, edge):
    p = chart(rows.iloc[:1], legend="none") + geom(alpha=0.5, **options)
    fig = p.draw()
    try:
        patch = fig.axes[0].patches[-1]
        assert patch.get_facecolor()[3] == pytest.approx(face)
        assert patch.get_edgecolor()[3] == pytest.approx(edge)
    finally:
        plt.close(fig)
    mark = p.to_plotly().data[-1]
    assert plotly_alpha(mark.fillcolor) == pytest.approx(face, rel=1e-5)
    assert plotly_alpha(mark.line.color) == pytest.approx(edge, rel=1e-5)


def test_lollipop_stem_and_marker_alpha(rows):
    p = chart(rows.iloc[:1], legend="none") + rs.geom_polarlollipop(
        fill="#12345680", color="#abcdef40", alpha=0.5
    )
    fig = p.draw()
    try:
        stem, dot = fig.axes[0].lines[-2:]
        assert mc.to_rgba(stem.get_color(), stem.get_alpha())[3] == pytest.approx(32 / 255)
        assert mc.to_rgba(dot.get_markerfacecolor(), dot.get_alpha())[3] == pytest.approx(64 / 255)
        assert mc.to_rgba(dot.get_markeredgecolor(), dot.get_alpha())[3] == pytest.approx(32 / 255)
    finally:
        plt.close(fig)
    stem, dot = p.to_plotly().data[-2:]
    opacity = 1 if dot.marker.opacity is None else dot.marker.opacity
    assert plotly_alpha(stem.line.color) == pytest.approx(32 / 255, rel=1e-5)
    assert plotly_alpha(dot.marker.color) * opacity == pytest.approx(64 / 255, rel=1e-5)
    assert plotly_alpha(dot.marker.line.color) * opacity == pytest.approx(32 / 255, rel=1e-5)


@pytest.mark.parametrize(
    "rule",
    [
        lambda: rs.geom_flower(levels=[0]),
        lambda: rs.geom_flower(curvature=np.nan),
        lambda: rs.geom_flower(bend=2),
        lambda: rs.geom_polarbar(rs.aes(value="leaf")),
        lambda: rs.geom_polarbar(rs.aes(value="missing")),
        lambda: rs.geom_polarbar(rs.aes(value="v"), ymax=4),
        lambda: rs.geom_polarlollipop(rs.aes(value="v"), stat=lambda x: np.inf),
        lambda: rs.geom_polarstackbar(rs.aes(value="v")),
        lambda: rs.geom_polarboxplot(),
        lambda: rs.flower_manual(path="A", show=False),
    ],
)
def test_invalid_overlays(rows, rule):
    with pytest.raises((ValueError, TypeError)):
        (chart(rows) + rule()).build()


def test_invalid_manual_rules(rows):
    p = chart(rows) + rs.geom_flower()
    with pytest.raises(ValueError, match="path"):
        (p + rs.flower_manual(path="missing", show=False)).build()
    with pytest.raises(ValueError, match="path"):
        rs.flower_manual(path1="A", fill2="red")
    with pytest.raises(ValueError, match="alpha"):
        rs.flower_manual(path="B", alpha=1.1)
    with pytest.raises(ValueError, match="duplicate"):
        rs.flower_manual(path="A", color="blue", col="red")
