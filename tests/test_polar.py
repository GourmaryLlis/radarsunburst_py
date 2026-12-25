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
        + rs.geom_polarbar(base_radius=0, ymax=10)
        + rs.geom_polarbar(base_radius=0.5, ymax=10)
        + rs.geom_polarlollipop(rs.aes(value=lambda d: d.v * 2), stat="p50")
    )
    marks = overlays(p)
    assert len(marks) == 9
    a = marks[marks.path.map(lambda path: path == ("A",))].set_index("layer")
    assert list(a.position) == ["inner_out", "inner_out", "outer_out"]
    np.testing.assert_allclose(a.origin.iloc[:2], [0, 0.5])
    np.testing.assert_allclose(a.r1.iloc[:2], [2 * 0.64, 0.5 + 1.5 * 0.64])
    assert a.loc[3, "value"] == pytest.approx(14)
    assert a.loc[3, "geom"] == "polarlollipop"


@pytest.mark.parametrize("geom", [rs.geom_polarbar, rs.geom_polarboxplot])
def test_inner_and_outer_together_and_defaults(rows, geom):
    p = chart(rows)
    metric = rs.aes(value="v")
    outer = overlays(p + geom(metric))
    assert set(outer.position) == {"outer_out"}
    np.testing.assert_allclose(outer.origin, 3)
    np.testing.assert_allclose(outer.height, 0.55)
    inner = overlays(p + geom(metric, base_radius=0 if geom == rs.geom_polarbar else 0.375))
    assert set(inner.position) == {"inner_out"}
    np.testing.assert_allclose(inner.origin, 0 if geom == rs.geom_polarbar else 0.375)
    np.testing.assert_allclose(inner.height + inner.origin, 1.5)
    both = overlays(p + geom(metric, base_radius=0.2) + geom(metric, base_radius=-1))
    assert both.position.value_counts().to_dict() == {"inner_out": 3, "outer_out": 6}
    np.testing.assert_allclose(both.origin, [0.2] * 3 + [3] * 6)


def test_flower_path_controls_and_overlap(rows):
    p = chart(rows) + rs.geom_flower(
        rs.aes(value="v"), levels=[1, 2], height=3, ymax=10, stat="max", allow_overlap=True
    )
    assert len(overlays(p)) == 6
    assert overlays(p).r1.max() == pytest.approx(2.4 + 3 * 0.9)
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


def test_flower_algorithm_and_path_precedence(rows):
    def last(x, path, root, metric, data):
        assert path[0] == root == data.root.iloc[0]
        assert metric == "v"
        np.testing.assert_array_equal(x, data.v)
        return x[-1]

    p = (
        rs.radar_sunburst(rows, "v", hierarchy=["root", "child"], stat=None)
        + rs.geom_flower(allow_overlap=True)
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
        + rs.geom_flower(show=False, allow_overlap=True)
        + rs.flower_manual(path1="A", show1=True, path2="C", show2=True)
        + rs.scale_flower_manual({"C": 11, "B": 4, "A": 9})
    )
    marks = overlays(p)
    assert dict(zip(marks.path, marks.value)) == {("A",): 9, ("C",): 11}
    with pytest.raises((TypeError, ValueError)):
        rs.scale_flower_manual({"C": np.inf})


@pytest.mark.parametrize("align", [False, True])
def test_signed_outer_boxes_with_different_heights(rows, align):
    p = (
        chart(rows)
        + rs.geom_polarboxplot(
            rs.aes(value=lambda d: d.v - 5), ylim=(-5, 5), height=1, align_zero=align
        )
        + rs.polarboxplot_manual(path="A", height=0.4)
    )
    marks = overlays(p)
    if align:
        np.testing.assert_allclose(marks.baseline, 3.5)
    else:
        local = marks.loc[marks.path.map(lambda path: path == ("A",))].iloc[0]
        assert local.baseline == pytest.approx(2.2)
    np.testing.assert_allclose(marks.r1, marks.baseline + marks.height * marks.upper / 10)


def test_petals_use_exposed_arcs_and_matching_rows(rows):
    p = chart(rows, style="fan", fandegree=210, rotation=-20)
    b = (p + rs.geom_flower()).build()
    marks = overlays(b).sort_values("path")
    assert set(marks.position) == {"rim"}
    assert marks.path.tolist() == [
        ("A",),
        ("A", "u"),
        ("A", "u", "p"),
        ("A", "u", "q"),
        ("B", "u"),
        ("C", "v", "t"),
    ]
    np.testing.assert_allclose(marks.origin, [2, 2.4, 3, 3, 2.4, 3])
    np.testing.assert_allclose(marks.value, [1, 1, 2, 1, 3, 2])
    np.testing.assert_allclose(marks.r0, marks.origin)
    np.testing.assert_allclose(marks.height, 0.9)
    nodes = {node.path: node for node in b.summary.nodes.itertuples()}
    for rec in marks.itertuples():
        node = nodes[rec.path]
        assert rec.start == pytest.approx(node.start)
        assert rec.end - rec.start == pytest.approx((node.end - node.start) * rec.n / node.count)

    exposed = overlays(p + rs.geom_flower(rs.aes(value="v"), levels=1))
    assert exposed.path.tolist() == [("A",)]
    assert exposed.value.iloc[0] == 10
    full = overlays(p + rs.geom_flower(levels=1, allow_overlap=True)).sort_values("path")
    np.testing.assert_allclose(full.value, [5, 3, 2])
    np.testing.assert_allclose(full.r0, 2)
    np.testing.assert_allclose(full.end, [nodes[path].end for path in full.path])


@pytest.mark.parametrize(
    "bend,curvature,tip,width", [(0, 1, 0, 1), (0.55, 0.65, 0.5, 1), (1, 0.5, 1, 0.6)]
)
def test_petal_base_follows_sector_arc(rows, bend, curvature, tip, width):
    p = chart(rows, rotation=43) + rs.geom_flower(
        levels=1, allow_overlap=True, bend=bend, curvature=curvature, tip=tip, width=width
    )
    b = p.build()
    rec = overlays(b).iloc[0]
    shape = next(m for m in b.primitives if m["role"] == "flower" and m["id"] == rec.id)
    points = shape["xy"]
    radius = np.linalg.norm(points, axis=1)
    angles = np.unwrap(np.arctan2(points[:, 0], points[:, 1]))
    angles += rec.start - angles[0]
    span = rec.end - rec.start
    node = b.summary.nodes[b.summary.nodes.id == rec.id].iloc[0]
    assert span == pytest.approx((node.end - node.start) * width)
    np.testing.assert_allclose(points[0], points[-1], atol=1e-14)
    np.testing.assert_allclose(points[64], [rec.x, rec.y])
    assert radius[64] == pytest.approx(rec.r1)
    assert np.all(np.diff(radius[:65]) > 0) and np.all(np.diff(radius[64:129]) < 0)
    np.testing.assert_allclose(radius[128:], rec.r0)
    np.testing.assert_allclose(
        angles[128:], np.linspace(rec.end, rec.start, max(24, int(np.ceil(span * 60)))), atol=1e-14
    )
    # Evaluate the cubic at t=1/4 on the left side, t=1/2 on the right.
    assert angles[16] == pytest.approx(rec.start + span * tip * (0.25 - 0.09375 * curvature))
    assert radius[96] == pytest.approx(rec.r0 + (rec.r1 - rec.r0) * (0.25 + 0.5 * bend))


def test_petals_use_signed_values_from_the_lower_limit(rows):
    marks = overlays(
        chart(rows) + rs.geom_flower(rs.aes(value=lambda d: d.v - 5), ylim=(-5, 5), height=1)
    )
    np.testing.assert_allclose(marks.r0, marks.origin)
    np.testing.assert_allclose(marks.r1, marks.origin + (marks.value + 5) / 10)


def test_stacked_values_and_counts(rows):
    base = chart(rows)
    p = base + rs.geom_polarstackbar(
        rs.aes(stack="key", value="v"),
        stat="sum",
        stack_fills={"x": "pink", "y": "teal"},
        base_radius=0.4,
        height=1,
        ylim=[0, 40],
    )
    marks = overlays(p)
    assert set(marks.position) == {"inner_out"}
    np.testing.assert_allclose(marks.origin, 0.4)
    both = marks[marks.path.map(lambda path: path == ("B",))].sort_values("r0")
    assert dict(zip(both["stack"], both.value)) == {"y": 3, "x": 15}
    assert both.r0.iloc[1] == pytest.approx(both.r1.iloc[0])
    assert both.r1.iloc[1] == pytest.approx(0.85)
    counts = overlays(base + rs.geom_polarstackbar(rs.aes(polar_stack="key")))
    assert counts.value.sum() == len(rows)
    assert not counts.zero_line.any()
    np.testing.assert_allclose(counts.base_radius, 0.375)
    np.testing.assert_allclose(counts.origin, 0.375)
    assert counts.r1.max() == pytest.approx(1.5)


@pytest.mark.parametrize("geom", [rs.geom_polarbar, rs.geom_polarlollipop, rs.geom_polarstackbar])
def test_bars_and_stems_must_grow_outward(rows, geom):
    extra = {"stack": "key"} if geom == rs.geom_polarstackbar else {}
    mapping = rs.aes(value="v", **extra)
    p = chart(rows)
    with pytest.raises(ValueError, match="nonnegative"):
        (p + geom(rs.aes(value=lambda d: -d.v, **extra))).build()
    with pytest.raises(ValueError, match="nonnegative"):
        (p + geom(mapping, ymin=-1)).build()
    if extra:
        with pytest.raises(ValueError, match="zero"):
            (p + geom(mapping, ymin=1)).build()
    else:
        marks = overlays(p + geom(mapping, ylim=[1, 10]))
        np.testing.assert_allclose(marks.baseline, marks.origin)
        assert (marks.r1 >= marks.r0).all()


def test_boxplot_uses_raw_samples_and_whiskers(rows):
    d = rows.copy()
    d["v"] = [1, 2, 3, 4, 99, 2, 2, 2, 3, 3]
    p = chart(d) + rs.geom_polarboxplot(rs.aes(value="v"), base_radius=0.6)
    marks = overlays(p).sort_values("path")
    columns = ["whisker_min", "lower", "middle", "upper", "whisker_max"]
    np.testing.assert_allclose(
        marks[columns].to_numpy(dtype=float), [[1, 2, 3, 4, 4], [2] * 5, [3] * 5]
    )
    assert marks.ymax.max() == 99
    hidden = chart(d) + rs.geom_polarboxplot(rs.aes(value="v"), base_radius=0.5, outliers=False)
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
    mark = next(trace for trace in reversed(p.to_plotly().data) if trace.fillcolor is not None)
    assert plotly_alpha(mark.fillcolor) == pytest.approx(face, rel=1e-5)
    assert plotly_alpha(mark.line.color) == pytest.approx(edge, rel=1e-5)


def test_lollipop_stem_and_marker_alpha(rows):
    p = chart(rows.iloc[:1], legend="none") + rs.geom_polarlollipop(
        fill="#12345680", color="#abcdef40", alpha=0.5
    )
    fig = p.draw()
    try:
        lines = fig.axes[0].lines
        idx = max(i for i, line in enumerate(lines) if line.get_marker() != "None")
        stem, dot = lines[idx - 1], lines[idx]
        assert mc.to_rgba(stem.get_color(), stem.get_alpha())[3] == pytest.approx(32 / 255)
        assert mc.to_rgba(dot.get_markerfacecolor(), dot.get_alpha())[3] == pytest.approx(64 / 255)
        assert mc.to_rgba(dot.get_markeredgecolor(), dot.get_alpha())[3] == pytest.approx(32 / 255)
    finally:
        plt.close(fig)
    traces = p.to_plotly().data
    idx = max(i for i, trace in enumerate(traces) if trace.mode == "markers")
    stem, dot = traces[idx - 1], traces[idx]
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


@pytest.mark.parametrize(
    "kind, options",
    [
        ("flower", {"origin": "center"}),
        ("flower", {"base_radius": 0.1}),
        ("polarbar", {"inner_in": False}),
        ("polarbar", {"inner_out": False, "outer_out": False}),
        ("polarbar", {"base_radius": 0.3, "inner_out": False}),
        ("polarbar", {"base_radius": -0.1}),
        ("polarboxplot", {"base_radius": 0}),
        ("polarboxplot", {"inner_in": True}),
        ("polarboxplot", {"inner_out": False, "outer_out": False}),
        ("polarboxplot", {"base_radius": 0.1, "inner_out": False}),
        ("polarstackbar", {"base_radius": 0}),
        ("polarstackbar", {"inner_out": True}),
        ("polarstackbar", {"outer_out": True}),
        ("polarstackbar", {"inner_in": False}),
        ("polarstackbar", {"align_zero": True}),
        ("polarlollipop", {"inner_out": True}),
        ("polarlollipop", {"outer_out": False}),
        ("polarlollipop", {"inner_in": True}),
        ("polarlollipop", {"base_radius": 0.5}),
    ],
)
def test_unsupported_placements_are_rejected(kind, options):
    with pytest.raises((TypeError, ValueError)):
        getattr(rs, f"geom_{kind}")(**options)
    with pytest.raises(ValueError):
        getattr(rs, f"{kind}_manual")(path="A", **options)


@pytest.mark.parametrize("manual", [rs.polarbar_manual, rs.polarlollipop_manual])
def test_manual_value_cannot_reverse_direction(manual):
    with pytest.raises(ValueError, match="nonnegative"):
        manual(path="A", value=-0.1)


@pytest.mark.parametrize("kind", ["polarbar", "polarstackbar", "polarboxplot"])
def test_inner_marks_must_fit(rows, kind):
    mapping = rs.aes(value="v", stack="key") if kind == "polarstackbar" else rs.aes(value="v")
    geom = getattr(rs, f"geom_{kind}")
    manual = getattr(rs, f"{kind}_manual")
    p = chart(rows)
    with pytest.raises(ValueError, match="base_radius"):
        (p + geom(mapping, base_radius=1.5, show=False)).build()
    with pytest.raises(ValueError, match="height"):
        (p + geom(mapping, base_radius=0.75) + manual(path="A", height=0.8)).build()
    full = overlays(p + geom(mapping, base_radius=1.1, height=0.4))
    np.testing.assert_allclose(full.height + full.origin, 1.5)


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


@pytest.mark.parametrize(
    "kind", ["flower", "polarbar", "polarstackbar", "polarboxplot", "polarlollipop"]
)
def test_layer_dataframe_matches_paths_and_keeps_angles(rows, kind):
    other = rows.iloc[[5, 6, 2, 2, 2, 2]].rename(
        columns={"root": "team", "child": "task", "leaf": "detail", "v": "spent"}
    )
    other["spent"] = [2, 10, 1, 5, 2, 4]
    p = rs.ggplot(
        rows, rs.aes(hierarchy=["root", "child", "leaf"], metrics="v", polar_value="v")
    ) + rs.geom_radsun(inner_radius=2)
    geom = getattr(rs, f"geom_{kind}")
    extra = {"stack": "key"} if kind == "polarstackbar" else {}
    p2 = p + geom(rs.aes(hierarchy=["team", "task", "detail"], value="spent", **extra), df=other)
    orig = p.build().summary
    marks = overlays(p2)
    pd.testing.assert_frame_equal(p2.build().summary.nodes, orig.nodes)
    pd.testing.assert_frame_equal(p2.build().summary.radar, orig.radar)
    for mark in marks.itertuples():
        node = orig.nodes[orig.nodes.id == mark.id].iloc[0]
        assert mark.raw_start == pytest.approx(node.start)
        assert mark.raw_end == pytest.approx(node.end)
    if kind == "polarstackbar":
        assert list(marks.value) == [3, 2, 10]
    else:
        assert list(marks.value) == [3, 6]
        assert marks.n.tolist() == [4, 2]


def test_dataframe_automatic_prefixes_and_no_inherited_metrics(rows):
    p = rs.ggplot(
        rows, rs.aes(hierarchy=["root", "child", "leaf"], metrics="v", polar_value="v")
    ) + rs.geom_radsun(inner_radius=2)
    df = rows.iloc[[8, 8, 1]][["root", "v"]]
    inner = overlays(p + rs.geom_polarbar(df=df, base_radius=0))
    assert list(inner.value) == [1, 2]
    selected = overlays(p + rs.geom_flower(rs.aes(value="v"), df=df, allow_overlap=True))
    assert selected.path.tolist() == [("A",), ("C",)]
    assert selected.value.tolist() == [4, 1]
    with pytest.raises(ValueError, match="terminal"):
        (p + rs.geom_polarbar(df=df)).build()
    with pytest.raises(ValueError, match="terminal"):
        (p + rs.geom_flower(df=df)).build()
    with pytest.raises(ValueError, match="needs aes"):
        (p + rs.geom_polarboxplot(df=rows)).build()


@pytest.mark.parametrize(
    "columns,error",
    [
        ({"child": ["x"]}, "hierarchy"),
        ({"root": ["A"], "leaf": ["p"]}, "hierarchy"),
        ({"root": ["A"], "child": [None], "leaf": ["p"]}, "skips"),
        ({"root": [None]}, "Missing"),
        ({"root": ["C"], "child": ["u"]}, "Unknown"),
        ({"root": ["C"]}, "terminal"),
    ],
)
def test_bad_dataframe_paths(rows, columns, error):
    with pytest.raises(ValueError, match=error):
        (chart(rows) + rs.geom_polarbar(df=pd.DataFrame(columns))).build()


@pytest.mark.parametrize("geom", [rs.geom_flower, rs.geom_polarbar, rs.geom_polarlollipop])
def test_identity_and_manual_values(rows, geom):
    p = chart(rows)
    with pytest.raises(ValueError, match="identity"):
        (p + geom(rs.aes(value="v"), stat="identity")).build()
    df = rows.iloc[[2, 5]]
    marks = overlays(p + geom(rs.aes(value="v"), df=df, stat="identity"))
    assert marks.value.tolist() == [7, 3]
    assert overlays(p + geom(df=df, value=9)).value.tolist() == [9, 9]
    assert overlays(p + geom(df=df, value=[3, 7])).value.tolist() == [3, 7]
    assert overlays(p + geom(rs.aes(value="v"), df=df, value={"B/u": 8})).value.tolist() == [7, 8]


def test_wide_and_long_stacks(rows):
    p = rs.ggplot(rows, rs.aes(metrics="v", hierarchy="root")) + rs.geom_radsun(inner_radius=2)
    counts = overlays(p + rs.geom_polarstackbar(rs.aes(stack="key")))
    assert counts.value.sum() == len(rows)
    grouped = overlays(p + rs.geom_polarstackbar(rs.aes(value="v", stack="key")))
    assert grouped.loc[(grouped.path == ("B",)) & (grouped["stack"] == "x"), "value"].item() == 7.5
    df = pd.DataFrame({"root": ["B", "B", "C"], "q1": [1, 3, 7], "q2": [3, 7, 9]})
    wide = rs.aes(metrics=["q1", "q2"])
    stack = overlays(p + rs.geom_polarstackbar(wide, df=df, width=[0.6, 0.8]))
    assert stack["stack"].tolist() == ["q1", "q2"] * 2
    assert stack.value.tolist() == [2, 5, 7, 9]
    assert stack["from"].tolist() == [0, 2, 0, 7]
    assert stack["width"].tolist() == [0.6, 0.6, 0.8, 0.8]
    with pytest.raises(ValueError, match="identity"):
        (p + rs.geom_polarstackbar(wide, df=df, stat="identity")).build()
    one = overlays(p + rs.geom_polarstackbar(wide, df=df.iloc[1:], stat="identity"))
    assert one.value.tolist() == [3, 7, 7, 9]
    with pytest.raises(ValueError, match="metrics"):
        rs.geom_polarstackbar(rs.aes(metrics=["q1"], stack="key"))


def test_precomputed_boxplots_require_five_ordered_numbers(rows):
    df = rows.iloc[[2, 5]].copy()
    fields = ["min", "q1", "q2", "q3", "max"]
    df[fields] = [[-3, -1, 0, 1, 3], [0, 1, 2, 3, 4]]
    five = rs.aes(ymin="min", lower="q1", middle="q2", upper="q3", ymax="max")
    p = chart(rows)
    computed = overlays(p + rs.geom_polarboxplot(five, df=df, stat="identity", ymin=-5, ymax=5))
    assert list(computed.whisker_min) == [-3, 0]
    assert list(computed.whisker_max) == [3, 4]
    assert list(computed.value) == [0, 2]
    assert list(computed.ymin) == [-5, -5]
    assert computed.outliers.tolist() == [(), ()]
    with pytest.raises(ValueError, match="identity"):
        rs.geom_polarboxplot(five)
    with pytest.raises(ValueError, match="identity"):
        rs.geom_polarboxplot(rs.aes(value="v"), stat="identity")
    with pytest.raises(ValueError, match="identity"):
        (p + rs.geom_polarboxplot(five, df=pd.concat([df, df]), stat="identity")).build()
    with pytest.raises(ValueError, match="lower"):
        (p + rs.geom_polarboxplot(five, df=df.assign(q1=100), stat="identity")).build()


@pytest.mark.parametrize(
    "opts,count",
    [
        ({}, 1),
        ({"align_zero": False}, 0),
        ({"zero_align": True}, 1),
        ({"align_zero": False, "base_radius": -1.25}, 5),
        ({"align_zero": False, "zero_line": True}, 5),
        ({"base_radius": -2, "zero_line": False}, 0),
        ({"base_radius": 0.4}, 0),
        ({"base_radius": 0.4, "zero_line": True}, 1),
        ({"ymin": 1}, 0),
    ],
)
def test_zero_line_defaults_and_arc_spans(rows, opts, count):
    b = (
        chart(rows, style="fan", fandegree=220) + rs.geom_polarbar(rs.aes(value="v"), **opts)
    ).build()
    zeros = [p for p in b.primitives if p["role"] == "zero_line"]
    assert len(zeros) == count
    if zeros:
        roles = [p["role"] for p in b.primitives]
        assert roles.index("zero_line") > max(
            i for i, role in enumerate(roles) if role == "polarbar"
        )
    marks = overlays(b)
    assert marks.zero_line.eq(bool(count)).all()
    for i, line in enumerate(zeros):
        assert (line["colour"], line["linewidth"], line["linetype"], line["alpha"]) == (
            "#b3b3b3",
            0.4,
            "dashed",
            1,
        )
        first, last = [(0, 0), (1, 1), (2, 3), (4, 4), (5, 5)][i]
        np.testing.assert_allclose(np.linalg.norm(line["xy"], axis=1), marks.baseline.iloc[first])
        arc = np.unwrap(np.arctan2(line["xy"][:, 0], line["xy"][:, 1]))
        span = (
            np.deg2rad(220)
            if count == 1
            else marks.raw_end.iloc[last] - marks.raw_start.iloc[first]
        )
        assert arc[-1] - arc[0] == pytest.approx(span)


@pytest.mark.parametrize("geom", [rs.geom_polarbar, rs.geom_polarboxplot, rs.geom_polarlollipop])
def test_negative_radius_lifts_from_local_ends(rows, geom):
    p = chart(rows) + geom(
        rs.aes(value="v"),
        base_radius=-1.3,
        align_zero=False,
        zero_color="navy",
        zero_alpha=0.2,
        zero_linetype="dotted",
        zero_linewidth=0.8,
    )
    b = p.build()
    m = overlays(b)
    np.testing.assert_allclose(m.origin, [2.3, 2.7, 3.3, 3.3, 2.7, 3.3])
    zero = next(v for v in b.primitives if v["role"] == "zero_line")
    assert m.zero_linewidth.eq(0.8).all() and m.zero_color.eq("#000080").all()
    assert (zero["colour"], zero["linewidth"], zero["linetype"], zero["alpha"]) == (
        "#000080",
        0.8,
        "dotted",
        0.2,
    )
    with pytest.raises(ValueError, match="between"):
        geom(base_radius=-0.99)
    with pytest.raises(TypeError, match="duplicate"):
        geom(align_zero=True, zero_align=False)


def test_lollipop_mapped_stats_ordered_and_keyed_styles_and_rendering(rows):
    d = rows.copy()
    d["shape"] = ["diamond"] * 5 + ["triangle"] * 3 + ["square"] * 2
    d["stroke"] = ["red", "blue", "blue", "red", "red", "teal", "teal", "red", "grey", "grey"]
    chart_map = rs.aes(hierarchy="root", metrics="v")
    local = rs.aes(length="v", size="v", point_color="stroke", point_fill="v", shape="shape")
    p = (
        rs.ggplot(d, chart_map)
        + rs.geom_radsun(stat="NA", legend="none")
        + rs.geom_polarlollipop(
            local,
            stat="max",
            style_stat={"size": "median"},
            length={"C": 8},
            shape={"B": "circle"},
            point_stroke=[0.2, 0.5, 0.6],
            point_alpha=[0.2, 0.3, 0.4],
            linewidth=0.7,
            color="green",
            alpha=0.8,
        )
        + rs.polarlollipop_manual(path="C", size=5, length=4)
    )
    m = overlays(p)
    assert list(m.value) == [10, 8, 4]
    assert m["size"].tolist() == [7, 7, 5]
    assert m["shape"].tolist() == ["diamond", "circle", "square"]
    assert m.point_color.tolist() == ["#ff0000", "#008080", "#808080"]
    assert m.point_fill.iloc[0] == "#17476b" and m.point_fill.iloc[2] == "#d8eaf3"
    assert m.point_stroke.tolist() == [0.2, 0.5, 0.6]
    fig = p.draw()
    try:
        lines = fig.axes[0].lines
        idx = max(i for i, line in enumerate(lines) if line.get_marker() != "None")
        stem, dot = lines[idx - 1], lines[idx]
        assert dot.get_marker() == "s"
        assert mc.to_rgba(dot.get_markerfacecolor())[3] == pytest.approx(0.4)
        assert mc.to_rgba(stem.get_color())[3] == pytest.approx(0.8)
    finally:
        plt.close(fig)
    markers = [trace.marker for trace in p.to_plotly().data if trace.mode == "markers"]
    assert [marker.symbol for marker in markers] == ["diamond", "circle", "square"]
    assert plotly_alpha(markers[-1].line.color) == pytest.approx(0.4)
    assert markers[-1].line.width / markers[0].line.width == pytest.approx(3)


def test_per_path_order_precedes_show_and_manual_overrides(rows):
    p = chart(rows) + rs.order_root_manual("C")
    df = rows.iloc[[5, 8, 1, 1]]
    df = df.assign(active=[True, False, True, True], lift=[0.2, 0.5, 0.3, 0.5])
    base = p + rs.geom_flower(
        rs.aes(show="active", bend="lift"), df=df, value=[9, 8, 7], curvature={"A/u/p": 0.85}
    )
    m = overlays(base + rs.flower_manual(path=["B", "u"], bend=0.8))
    assert m.path.tolist() == [("A", "u", "p"), ("B", "u")]
    assert m.value.tolist() == [8, 7]
    np.testing.assert_allclose(m.bend, [0.4, 0.8])
    np.testing.assert_allclose(m.curvature, [0.85, 0.65])
    forced = overlays(base + rs.flower_manual(show=True, value=12, bend=0.1))
    np.testing.assert_allclose(forced.value, [12, 12, 12])
    np.testing.assert_allclose(forced.bend, [0.1] * 3)
    with pytest.raises(ValueError, match="allow_overlap"):
        rs.flower_manual(path="A", allow_overlap=True)


@pytest.mark.parametrize(
    "make, reason",
    [
        (lambda: rs.geom_flower(df=[]), "df"),
        (lambda: rs.geom_flower(df=pd.DataFrame()), "df"),
        (lambda: rs.geom_flower(rs.aes(color="key")), "colour"),
        (lambda: rs.geom_flower(style_stat={"size": "mean"}), "style_stat"),
        (lambda: rs.geom_flower(rs.aes(tip="v")), "tip"),
        (lambda: rs.geom_flower(bend=[0.1]), "items"),
        (lambda: rs.geom_polarbar(alpha={"Z": 0.5}), "path"),
        (lambda: rs.geom_polarbar(zero_alpha=2), "zero_alpha"),
        (lambda: rs.geom_polarbar(zero_line="yes"), "zero_line"),
        (
            lambda: rs.geom_polarlollipop(rs.aes(size="v"), style_stat={"size": "identity"}),
            "identity",
        ),
        (lambda: rs.geom_polarlollipop(rs.aes(size="v"), style_stat={"size": "wrong"}), "stat"),
        (lambda: rs.geom_polarlollipop(shape="star"), "shape"),
        (lambda: rs.geom_polarlollipop(length=-1), "nonnegative"),
        (lambda: rs.geom_polarlollipop(point_stroke=-1), "point_stroke"),
        (lambda: rs.geom_polarstackbar(rs.aes(metrics=["v"]), base_radius=-1), "base_radius"),
        (lambda: rs.geom_polarboxplot(stat="mean"), "stat"),
    ],
)
def test_polar_layer_errors(rows, make, reason):
    with pytest.raises((ValueError, TypeError), match=reason):
        (chart(rows) + make()).build()
