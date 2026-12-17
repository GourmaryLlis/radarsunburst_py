from io import BytesIO
from itertools import product

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import radarsunburst as rs
from examples.gallery import enrichment, fan, school, tickets
from radarsunburst.rules import margin_edges


def chart(**options):
    return rs.radar_sunburst(
        rs.radar_school, "A", hierarchy=["subject", "topic", "item"], **options
    )


@pytest.mark.parametrize(
    "theme,style",
    list(
        product(
            ["classic", "standard", "paper", "night", "report"], ["circle", "semicircle", "fan"]
        )
    ),
)
def test_renderers(theme, style):
    p = chart(
        style=style, polar_grid="full", rotation=-34, theme=getattr(rs, "theme_radsun_" + theme)()
    )
    b = p.build()
    assert ("area" in b.roles) == (style == "circle" and theme != "report")
    assert set(b.guides) == {"series", "fill"}
    for i, (lo, hi) in enumerate(b.bounds):
        assert lo <= -1 and hi >= 1
        for primitive in b.primitives:
            assert np.all((primitive["xy"][:, i] >= lo) & (primitive["xy"][:, i] <= hi))
    buf = BytesIO()
    p.save(buf, format="png", dpi=35)
    assert buf.getvalue().startswith(b"\x89PNG")
    assert len(p.to_plotly().data) > len(b.summary.nodes)


@pytest.mark.parametrize("case,count", [(tickets, 17), (enrichment, 42), (school, 27)])
def test_gallery(case, count):
    p = case()
    b = rs.ggplot_build(p)
    assert len(b.summary.nodes) == count
    assert sum(i["role"] == "labels" for i in b.primitives) == count
    if case != school:
        alpha = {i["alpha"] for i in b.primitives if i["role"] == "blocks"}
        assert min(alpha) == 0.1 and max(alpha) == 1
        assert len(alpha) > 10 and "alpha" in b.guides
    idx = rs.radsun_extract(b, "layers").set_index("role").loc["points", "index"]
    pd.testing.assert_frame_equal(b.data[idx], rs.radsun_extract(b, "points"))
    fig = rs.radar_sunburstly(p, text=lambda tip: "<value> " + tip)
    blocks = [t for t in fig.data if t.hoveron == "fills"]
    assert len(blocks) == count and blocks[0].text.startswith("&lt;value&gt;")
    assert len([t for t in fig.data if t.showlegend]) == sum(len(v) for _, v in b.guides.values())


def test_overrides():
    d = pd.DataFrame({"g": ["X", "X", "Y", "Z"], "v": [1, 3, 7, 9], "w": [1, 2, 1, 1]})
    blank = rs.radar_sunburst(d, "v", hierarchy="g", stat=None)
    assert not len(blank.build().points)
    manual = rs.scale_radar_manual({"Z": 8, "X": 1, "Y": 4})
    assert (blank + manual).build().points.value.tolist() == [1, 4, 8]

    def weighted(x, root, data, metric):
        assert metric == "v" and data.g.iloc[0] == root
        return np.average(x, weights=data.w)

    alg = rs.algorithm_radar_manual(weighted)
    assert (blank + manual + alg).build().points.value.tolist() == pytest.approx([7 / 3, 7, 9])
    pure = rs.radar_sunburst(d, hierarchy="g", stat="echofalse") + manual + alg
    assert set(pure.build().roles) == {"blocks", "labels"}
    assert np.min(np.linalg.norm(pure.build().primitives[0]["xy"], axis=1)) == 0
    table = pd.DataFrame({"g": list("XYZ"), "q": [4, 5, 6], "p": [2, 2, 3]})
    assert (
        rs.radar_sunburst(d, hierarchy="g") + rs.scale_radar_manual(table)
    ).build().summary.metrics == ["q", "p"]


@pytest.mark.parametrize("ch", ["alpha", "fill", "fil", "colour", "color", "col"])
@pytest.mark.parametrize("kind", ["", "2", "n"])
def test_scales(ch, kind):
    key = "sunburst_" + ch
    p = chart(**{key: "B"})
    factory = getattr(rs, key + "_gradient" + kind)
    stops = [0.1, 0.5, 1] if ch == "alpha" else ["red", "white", "blue"]
    scale = factory(stops) if kind == "n" else factory(midpoint=60) if kind == "2" else factory()
    b = (p + scale).build()
    guide = {"fill": "fill", "alpha": "alpha", "colour": "sunburst_colour"}[scale.key]
    assert guide in b.guides and len(b.guides[guide][1]) == 3


def test_styles():
    p = (
        chart(sunburst_fil="subject", sunburst_col="A", sunburst_alpha="B")
        + rs.sunburst_color_manual(
            margin="none",
            path1="Art",
            col1="red",
            margin1=9,
            path2="Sport",
            colour2="green",
            margin2="outer",
        )
        + rs.sunburst_fill_manual(path="Art", fil="blue")
        + rs.sunburst_font_manual(path="Art", label="Q", fontface="bold.italic", size=3, angle=10)
    )
    b = p.build()
    assert set(b.guides) == {"series", "fill", "sunburst_colour", "alpha"}
    assert sum(i["role"] == "borders" for i in b.primitives) == 3
    assert any(v.get("face") == "bold.italic" and v["label"] == "Q" for v in b.primitives)
    assert len({margin_edges(i, 1) for i in range(17)}) == 16
    assert margin_edges(5, 2) == ("inner",)
    assert not chart(legend="none").build().guides


def test_deep_paths():
    d = pd.DataFrame(
        {
            "a": ["A/B", "A", "B"],
            "b": ["C", "B/C", "C"],
            "c": ["x"] * 3,
            "d": ["y"] * 3,
            "e": ["z"] * 3,
            "v": [1, 2, 3],
        }
    )
    path = ["A/B", "C", "x", "y"]
    b = (
        rs.radar_sunburst(d, "v", hierarchy=list("abcde"))
        + rs.order_layer_manual(path, "z")
        + rs.radius_layer_manual(path, {"z": 2}, unit="radius")
    ).build()
    assert b.summary.nodes.id.nunique() == 15


@pytest.mark.parametrize(
    "options",
    [
        {"stat": "bad"},
        {"radius": "bad"},
        {"orientation": "bad"},
        {"rotation": float("inf")},
        {"fandegree": 0},
        {"fandegree": 360},
        {"fandegree": 180, "fan_angle": 100},
        {"ticks": [1, 1]},
        {"radar_limits": [0, 5]},
        {"radar_radius": -1},
        {"sunburst_radii": [0, 1]},
        {"sunburst_alpha": "subject"},
        {"sunburst_color": "A", "sunburst_col": "B"},
        {"ticks": [-100]},
        {"margin": 17},
        {"fill_alpha": 1.1},
        {"no_such_setting": 0},
    ],
)
def test_bad_options(options):
    with pytest.raises((ValueError, TypeError)):
        chart(**options).build()


@pytest.mark.parametrize(
    "stat", ["sd", "var", "se", "harmonic_mean", "geometric_mean", lambda x: x]
)
def test_bad_results(stat):
    with pytest.raises(ValueError, match="Statistic failed"):
        rs.radar_sunburst_data(
            pd.DataFrame({"g": list("ABC"), "v": [-1, 2, 3]}), "v", hierarchy="g", stat=stat
        )


def test_input_errors():
    with pytest.raises(TypeError, match="DataFrame"):
        rs.radar_sunburst_data({"column": []})
    for col, value in [
        ("A", np.nan),
        ("A", np.inf),
        ("A", "oops"),
        ("topic", None),
        ("subject", " "),
    ]:
        d = rs.radar_school.astype({"A": "object" if isinstance(value, str) else "float"})
        d.loc[0, col] = value
        with pytest.raises(ValueError):
            rs.radar_sunburst_data(d, "A", hierarchy=["subject", "topic", "item"])
    for rule in [
        rs.order_root_manual("missing"),
        rs.radius_root_manual({"Art": 360}),
        rs.order_layer_manual("Service", "x"),
        rs.sunburst_fill_manual(path="bad", fill="black"),
    ]:
        with pytest.raises(ValueError):
            (chart() + rule).build()
    with pytest.raises(ValueError):
        rs.sunburst_alpha_gradientn([0, 2])
    with pytest.raises(ValueError):
        rs.sunburst_fill_gradientn(["blue", "white", "red"], values=[0, 1, 1])


@settings(max_examples=65, deadline=None)
@given(
    st.lists(
        st.tuples(st.sampled_from(["A", "B", "C"]), st.sampled_from(["u", "v", None])), max_size=50
    ),
    st.floats(1, 359),
    st.integers(-720, 720),
    st.sampled_from(["uniform", "count"]),
)
def test_conservation(rows, span, rotation, mode):
    d = pd.DataFrame(rows + [(k, "v") for k in "ABC"], columns=["parent", "child"])
    d["v"] = range(len(d))
    s = rs.radar_sunburst_data(
        d,
        "v",
        hierarchy=["parent", "child"],
        style="fan",
        radius=mode,
        fandegree=span,
        rotation=rotation,
    )
    roots = s.nodes[s.nodes.level == 1]
    assert roots.degrees.sum() == pytest.approx(span)
    assert roots["count"].sum() == len(d)
    assert s.nodes.id.is_unique
    for root in roots.itertuples():
        kids = s.nodes[s.nodes.parent_id == root.id]
        assert s.angles[root.label] == pytest.approx((root.start + root.end) / 2)
        assert kids.start.min() >= root.start - 1e-12
        assert kids.end.max() <= root.end + 1e-12
        assert kids.degrees.sum() == pytest.approx(root.degrees * kids["count"].sum() / root.count)
        assert s.radar.loc["v", root.label] == pytest.approx(d[d.parent == root.label].v.mean())


@pytest.mark.parametrize("case", [tickets, enrichment, school, fan])
def test_gallery_orientation(case):
    b = case().build()
    labels = [i for i in b.primitives if i["role"] == "labels"]
    assert len(labels) == {tickets: 17, school: 27, enrichment: 42, fan: 13}[case]
    for label in labels:
        if case is enrichment:
            assert label["angle"] == 0
            continue
        x, y = label["xy"][0]
        angle = np.deg2rad(label["angle"])
        assert abs(x * np.cos(angle) + y * np.sin(angle)) < 1e-10
        assert y * np.cos(angle) - x * np.sin(angle) > 0
    angles = [a.textangle for a in rs.radar_sunburstly(b).layout.annotations if a.xref != "paper"]
    assert len(angles) >= len(labels)
    for angle, label in zip(angles[-len(labels) :], labels):
        assert (angle + label["angle"] + 180) % 360 - 180 == pytest.approx(0, abs=1e-8)
