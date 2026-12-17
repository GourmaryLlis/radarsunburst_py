"""Independent expected results exported from R. No R runtime needed in CI."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import radarsunburst as rs
import radarsunburst_py as alias
from examples.gallery import enrichment, school, tickets

HERE = Path(__file__).parent / "fixtures"


def fan():
    d = pd.DataFrame({"a": list("XXXYZ"), "b": ["a", None, "b", "a", "a"], "v": range(1, 6)})
    return (
        rs.radar_sunburst(d, "v", hierarchy=["a", "b"], style="fan", fandegree=235, rotation=-25)
        + rs.order_root_manual("Y")
        + rs.radius_root_manual({"X": 110})
        + rs.order_layer_manual("X", "b")
        + rs.radius_layer_manual("X", {"b": 2}, unit="radius")
    )


def groups():
    return rs.radar_sunburst(
        rs.radar_sunburst_demo,
        ["score_quality", "score_efficiency", "score_innovation"],
        group="series",
        hierarchy=["main_category", "sub_category", "leaf_category"],
    )


def defaults():
    return rs.radar_sunburst(rs.radar_school, ["A", "B"], hierarchy="subject")


def test_exports():
    exports = (HERE / "exports.txt").read_text().splitlines()
    assert len(exports) == 45
    for name in exports:
        assert callable(getattr(rs, name))
        assert getattr(rs, name) is getattr(alias, name)


@pytest.mark.parametrize("case", [tickets, enrichment, school, fan, groups, defaults])
@pytest.mark.parametrize("part", ["nodes", "points"])
def test_reference(case, part):
    expected = pd.read_csv(
        HERE / f"{case.__name__}-{part}.csv", dtype={"id": str, "root_id": str, "parent_id": str}
    )
    actual = rs.radsun_extract(case(), part)
    if part == "nodes":
        actual = actual.set_index("id").sort_index()
        expected = expected.set_index("id").sort_index()
        assert actual.index.tolist() == expected.index.tolist()
    for col in expected:
        if expected[col].dtype.kind in "iuf":
            np.testing.assert_allclose(
                actual[col], expected[col], rtol=1e-11, atol=1e-11, err_msg=col
            )
        else:
            assert actual[col].fillna("").tolist() == expected[col].fillna("").tolist(), col


@pytest.mark.parametrize("stat,value", pd.read_csv(HERE / "stats.csv").values.tolist())
def test_statistics(stat, value):
    d = pd.DataFrame(
        {"group": list("ABC") * 10, "x": np.repeat([1, 2, 2, 3, 5, 8, 13, 21, 34, 55], 3)}
    )
    summary = rs.radar_sunburst_data(d, "x", hierarchy="group", stat=stat)
    np.testing.assert_allclose(summary.radar, value, rtol=1e-11)
