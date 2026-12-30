"""The level-by-gender table: cells, the diverse column, the <5 footnote."""

from __future__ import annotations

import pytest

from spot_report.present.macro_context import DASH, MacroError, MissingLabelError
from spot_report.present.macro_tables import build_crosstab
from tests.present.macro_testkit import (
    full_crosstab,
    gender_distribution,
    make_labels,
    make_mc,
    summ,
)

ID = "symptoms.combined.burdened"


def share_mc(*, diverse: bool, d_count: int = 4, **kwargs):  # noqa: ANN003, ANN201
    metrics = {
        **gender_distribution(d_count),
        **full_crosstab(ID, diverse=diverse, small=kwargs.pop("small", None)),
    }
    return make_mc(metrics, **kwargs)


def texts(row) -> list[str]:  # noqa: ANN001
    return [cell.text for cell in row.cells]


def test_without_the_diverse_column_below_ten() -> None:
    table = build_crosstab(share_mc(diverse=False, d_count=9), ID, "share")
    assert table.headings == ("Level", "Girls", "Boys", "Total")
    assert [row.label for row in table.rows] == ["L1", "L2", "L3", "L4", "All levels"]
    assert all(len(row.cells) == 3 for row in table.rows)
    assert table.rows[-1].total
    assert not table.rows[0].total
    assert texts(table.rows[0]) == ["40\u00a0%", "40\u00a0%", "40\u00a0%"]
    assert table.rows[0].cells[0].size == "(n = 100)"
    assert not table.has_lt5


def test_with_the_diverse_column_from_ten() -> None:
    table = build_crosstab(share_mc(diverse=True, d_count=10), ID, "share")
    assert table.headings == ("Level", "Girls", "Boys", "Diverse", "Total")
    assert all(len(row.cells) == 4 for row in table.rows)


def test_diverse_column_follows_the_minimum_group_size() -> None:
    # ten diverse respondents are enough at the default, not at a minimum of 12
    default = build_crosstab(share_mc(diverse=True, d_count=10), ID, "share")
    assert "Diverse" in default.headings
    strict = build_crosstab(
        share_mc(diverse=True, d_count=10, min_group_size=12), ID, "share"
    )
    assert "Diverse" not in strict.headings


def test_a_count_of_one_to_four_is_lt5_and_adds_the_footnote() -> None:
    table = build_crosstab(
        share_mc(diverse=False, small={".gym2_m": (3, 59)}), ID, "share"
    )
    cell = table.rows[1].cells[1]
    assert (cell.kind, cell.text, cell.size) == ("lt5", "<5", "(n = 59)")
    assert table.has_lt5
    assert table.footnote == "Values below 5 are shown as <5."


def test_zero_and_a_share_that_rounds_to_zero() -> None:
    table = build_crosstab(
        share_mc(diverse=False, small={".gym1_w": (0, 86), ".gym3_m": (5, 1100)}),
        ID,
        "share",
    )
    assert table.rows[0].cells[0].text == "0\u00a0%"
    assert table.rows[0].cells[0].kind == "value"
    assert table.rows[2].cells[1].text == "<1\u00a0%"
    assert not table.has_lt5


def test_a_group_below_ten_is_a_dash() -> None:
    table = build_crosstab(
        share_mc(diverse=False, small={".gym4_m": (2, 9)}), ID, "share"
    )
    cell = table.rows[3].cells[1]
    assert (cell.kind, cell.text, cell.size) == ("dash", DASH, "")
    assert not table.has_lt5  # a hidden cell shows no marker


def test_the_table_resets_the_table_state() -> None:
    mc = share_mc(diverse=False, small={".gym2_m": (3, 59)})
    table = build_crosstab(mc, ID, "share")
    assert table.has_lt5
    assert not mc.table.has_lt5  # the table printed its own footnote


def test_mean_kind() -> None:
    score = "resilience.res.total"
    metrics = {**gender_distribution(3)}
    for suffix in ("", ".w", ".m"):
        metrics[f"{score}{suffix}"] = summ(576, 25.64)
    for level in ("gym1", "gym2", "gym3", "gym4"):
        metrics[f"{score}.{level}"] = summ(144, 25.0)
        metrics[f"{score}.{level}_w"] = summ(70, 24.5)
        metrics[f"{score}.{level}_m"] = summ(9, 26.0)  # below 10
    table = build_crosstab(make_mc(metrics), score, "mean")
    assert table.rows[0].cells[0].text == "24.5"
    assert table.rows[0].cells[0].size == "(n = 70)"
    assert table.rows[0].cells[1].kind == "dash"
    assert table.rows[-1].cells[-1].text == "25.6"
    assert not table.has_lt5


def test_errors_name_ids_and_kinds() -> None:
    mc = share_mc(diverse=False)
    with pytest.raises(MacroError, match="kind"):
        build_crosstab(mc, ID, "median")
    with pytest.raises(MacroError, match=r"symptoms\.combined\.burdened\.gym1_w"):
        build_crosstab(make_mc(gender_distribution(3)), ID, "share")
    missing = make_mc({**full_crosstab(ID, diverse=False)})
    with pytest.raises(MacroError, match=r"demography\.gender\.distribution"):
        build_crosstab(missing, ID, "share")


def test_missing_label_is_named() -> None:
    other = {k: v for k, v in make_labels().other.items() if k != "CROSSTAB"}
    mc = share_mc(diverse=False, labels=make_labels(other=other))
    with pytest.raises(MissingLabelError, match="CROSSTAB"):
        build_crosstab(mc, ID, "share")
