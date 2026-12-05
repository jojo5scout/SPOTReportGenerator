"""Burnout metrics (R20, R66): hand-made cases, wiring, legacy and prototype parity."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest
import yaml

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    MetricSet,
    Summary,
    burnout,
    compute_metrics,
    default_registry,
)
from spot_report.questionnaire import QuestionnaireSpec, load_spec, spec_from_mapping
from tests.parity import (
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    load_expected,
)

SPEC = load_spec("2026.1")
SPEC_2026_2 = load_spec("2026.2")
SPECS = [SPEC, SPEC_2026_2]
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
SPEC_FILE = (
    Path(__file__).parents[2] / "src/spot_report/questionnaire/specs/2026.1.yaml"
)
PROTOTYPE = "synthetic_2026_2_600"
SBI = SPEC.scale("SBI")
EXHAUSTION = SBI.subscale("EXHAUSTION").columns  # four items
CYNICISM = SBI.subscale("CYNICISM").columns  # five items
BOOLEAN = pd.BooleanDtype()
LEVELS = ("gym1", "gym2", "gym3", "gym4")
BURDEN = ("burdened", "nonburdened")
CROSSTAB = (
    "w",
    "m",
    "d",
    *LEVELS,
    *(f"gym{level}_{g}" for level in range(1, 5) for g in ("w", "m", "d")),
)
SUBSCALES = ("exhaustion", "cynicism")

Items = list[list[int | None]]


def base_responses(spec: QuestionnaireSpec) -> pd.DataFrame:
    """A fixture of the questionnaire version of ``spec`` (rows are replaced later)."""
    if spec.version == "2026.1":
        return read_responses(FIXTURE_DIR / "synthetic_300.xlsx", "xlsx", spec)
    return read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", spec)


def build(
    exhaustion: Items,
    cynicism: Items,
    spec: QuestionnaireSpec = SPEC,
    burdened: list[bool | None] | None = None,
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses whose SBI answers give the given *scored* items (one list per person).

    The scored values are on the 1-6 basis; the answers written are the scores minus
    the scale's ``item_offset``, so one table of numbers serves every spec. Gender and
    level default to ``W`` / ``Gym1``, ``burdened`` to ``False``. The rows are the first
    rows of a fixture; only the columns the domain reads are replaced.
    """
    count = len(exhaustion)
    responses = base_responses(spec).head(count).reset_index(drop=True)
    sbi = spec.scale("SBI")
    for columns, rows in (
        (sbi.subscale(sbi.subscales[0].name).columns, exhaustion),
        (sbi.subscale(sbi.subscales[1].name).columns, cynicism),
    ):
        for position, code in enumerate(columns):
            column = [
                None if row[position] is None else row[position] - sbi.item_offset
                for row in rows
            ]
            responses[code] = pd.Series(column, dtype=pd.Int64Dtype())
    responses["DQSEX"] = pd.Series(gender or ["W"] * count, dtype=pd.StringDtype())
    responses["DQSTUFE"] = pd.Series(level or ["Gym1"] * count, dtype=pd.StringDtype())
    features = compute_features(responses, spec)
    features["burdened"] = pd.Series(burdened or [False] * count, dtype=BOOLEAN)
    return responses, features


def compute(
    exhaustion: Items,
    cynicism: Items,
    spec: QuestionnaireSpec = SPEC,
    burdened: list[bool | None] | None = None,
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> MetricSet:
    responses, features = build(exhaustion, cynicism, spec, burdened, gender, level)
    return burnout.compute(responses, features, spec)


def summary(metrics: MetricSet, metric_id: str) -> Summary:
    metric = metrics[metric_id]
    assert isinstance(metric, Summary)
    return metric


def means(
    metrics: MetricSet, ids: list[str]
) -> dict[str, tuple[int, int, float | None]]:
    """``(n, n_missing, mean)`` per id."""
    return {
        i: (
            summary(metrics, i).n,
            summary(metrics, i).n_missing,
            summary(metrics, i).mean,
        )
        for i in ids
    }


# Four respondents. The scored items are on the 1-6 basis; with the offset of spec
# 2026.1 the answers are 0-5, one less. The sums:
#   exhaustion 14 4 24 13   cynicism 10 5 30 20   totals 24 9 54 33
EXHAUSTION_ROWS: Items = [[2, 3, 4, 5], [1, 1, 1, 1], [6, 6, 6, 6], [3, 3, 3, 4]]
CYNICISM_ROWS: Items = [
    [2, 2, 2, 2, 2],
    [1, 1, 1, 1, 1],
    [6, 6, 6, 6, 6],
    [4, 4, 4, 4, 4],
]

# Eight respondents with constant answers per subscale (every exhaustion item of person
# i scores EX[i], every cynicism item CY[i]), so the sums are 4 * EX and 5 * CY:
#   person    0   1   2   3   4   5   6   7
#   gender    W   M   W   M   D   W  NA   M
#   level   Gym1 Gym1 Gym2 Gym2 Gym1 Gym3 Gym1 NA
#   burdened  T   F   T  NA   T   F   T   T
#   EX        1   2   3   4   5   6   3   4     exhaustion 4 8 12 16 20 24 12 16
#   CY        2   2   3   3   4   4   5   6     cynicism  10 10 15 15 20 20 25 30
#   total                                       14 18 27 31 40 44 37 46
EX = [1, 2, 3, 4, 5, 6, 3, 4]
CY = [2, 2, 3, 3, 4, 4, 5, 6]
GENDER = ["W", "M", "W", "M", "D", "W", None, "M"]
LEVEL = ["Gym1", "Gym1", "Gym2", "Gym2", "Gym1", "Gym3", "Gym1", None]
BURDENED = [True, False, True, None, True, False, True, True]


def groups(
    exhaustion: list[int | None] = EX,  # type: ignore[assignment]
) -> MetricSet:
    return compute(
        [[v] * 4 for v in exhaustion],
        [[v] * 5 for v in CY],
        burdened=BURDENED,
        gender=GENDER,
        level=LEVEL,
    )


# --- hand-made cases: whole school ---------------------------------------------


def test_exhaustion_summary() -> None:
    metric = summary(compute(EXHAUSTION_ROWS, CYNICISM_ROWS), "burnout.sbi.exhaustion")
    assert (metric.n, metric.n_missing) == (4, 0)
    assert metric.mean == pytest.approx(13.75)
    assert metric.sd == pytest.approx(math.sqrt(200.75 / 3))  # ddof=1
    assert metric.median == 13.5
    assert (metric.q1, metric.q3) == (10.75, 16.5)  # linear interpolation
    assert (metric.min, metric.max) == (4.0, 24.0)


def test_cynicism_summary() -> None:
    metric = summary(compute(EXHAUSTION_ROWS, CYNICISM_ROWS), "burnout.sbi.cynicism")
    assert (metric.n, metric.n_missing) == (4, 0)
    assert metric.mean == pytest.approx(16.25)
    assert metric.sd == pytest.approx(math.sqrt(368.75 / 3))
    assert metric.median == 15.0
    assert (metric.min, metric.max) == (5.0, 30.0)


def test_total_sums_all_nine_items() -> None:
    metric = summary(compute(EXHAUSTION_ROWS, CYNICISM_ROWS), "burnout.sbi.total")
    assert (metric.n, metric.n_missing) == (4, 0)
    assert metric.mean == 30.0  # (24 + 9 + 54 + 33) / 4
    assert metric.sd == pytest.approx(math.sqrt(354))  # sum of squares 1062 / 3
    assert metric.median == 28.5
    assert (metric.min, metric.max) == (9.0, 54.0)


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.version)
def test_both_specs_give_the_same_numbers_on_the_1_to_6_basis(
    spec: QuestionnaireSpec,
) -> None:
    """2026.1 (answers 0-5, offset 1) and 2026.2 (answers 1-6) agree (Q7)."""
    metrics = compute(EXHAUSTION_ROWS, CYNICISM_ROWS, spec)
    assert summary(metrics, "burnout.sbi.exhaustion").mean == pytest.approx(13.75)
    assert summary(metrics, "burnout.sbi.total").mean == 30.0
    assert summary(metrics, "burnout.sbi.item1").mean == 3.0  # (2 + 1 + 6 + 3) / 4


def test_each_subscale_is_read_from_its_own_items() -> None:
    # Only the exhaustion items change; the cynicism summary stays the same.
    other = [[6, 6, 6, 6]] * 4
    first = compute(EXHAUSTION_ROWS, CYNICISM_ROWS)
    second = compute(other, CYNICISM_ROWS)
    assert summary(second, "burnout.sbi.exhaustion").mean == 24.0
    assert summary(second, "burnout.sbi.cynicism") == summary(
        first, "burnout.sbi.cynicism"
    )
    assert summary(second, "burnout.sbi.total").mean == 24.0 + 16.25


def test_an_empty_item_makes_that_sum_missing_not_partial() -> None:
    # Respondent 3 left one exhaustion item empty (D12): no exhaustion sum and no
    # total, but the cynicism sum exists. The answered items are not summed alone.
    exhaustion: Items = [*EXHAUSTION_ROWS[:3], [3, None, 3, 4]]
    metrics = compute(exhaustion, CYNICISM_ROWS)
    exhaustion_summary = summary(metrics, "burnout.sbi.exhaustion")
    assert (exhaustion_summary.n, exhaustion_summary.n_missing) == (3, 1)
    assert exhaustion_summary.mean == 14.0  # (14 + 4 + 24) / 3
    cynicism_summary = summary(metrics, "burnout.sbi.cynicism")
    assert (cynicism_summary.n, cynicism_summary.n_missing) == (4, 0)
    assert cynicism_summary.mean == 16.25
    total = summary(metrics, "burnout.sbi.total")
    assert (total.n, total.n_missing) == (3, 1)
    assert total.mean == 29.0  # (24 + 9 + 54) / 3


def test_empty_answers_are_not_zero() -> None:
    cynicism: Items = [[None, 2, 2, 2, 2], *CYNICISM_ROWS[1:]]
    metrics = compute(EXHAUSTION_ROWS, cynicism)
    cynicism_summary = summary(metrics, "burnout.sbi.cynicism")
    assert (cynicism_summary.n, cynicism_summary.n_missing) == (3, 1)
    assert cynicism_summary.mean == 55 / 3  # (5 + 30 + 20) / 3, not four values


def test_single_value_has_no_sd() -> None:
    """The previous program showed 0.00; here the SD is undefined (``None``)."""
    metrics = compute([[2, 3, 4, 5]], [[2, 2, 2, 2, 2]])
    for metric_id, mean in (
        ("burnout.sbi.exhaustion", 14.0),
        ("burnout.sbi.cynicism", 10.0),
        ("burnout.sbi.total", 24.0),
    ):
        metric = summary(metrics, metric_id)
        assert (metric.n, metric.mean, metric.sd) == (1, mean, None)
        assert metric.median == mean


def test_nobody_has_a_sum() -> None:
    metrics = compute([[None] * 4] * 2, [[None] * 5] * 2, burdened=[True, False])
    assert set(metrics) == {d.id for d in burnout.definitions(SPEC)}
    # Both respondents are W, Gym1; one is burdened, one is not. A group counts its own
    # members as missing, the other groups are empty.
    one = {"burdened", "nonburdened"}
    two = {"gym1", "w", "gym1_w"}
    for metric_id in metrics:
        suffix = metric_id.split(".", 3)[3] if metric_id.count(".") == 3 else None
        missing = 2 if suffix is None or suffix in two else int(suffix in one)
        if ".item" in metric_id:
            missing = 2
        assert summary(metrics, metric_id) == Summary(
            0, missing, None, None, None, None, None, None, None
        )


def test_no_respondents() -> None:
    metrics = compute([], [])
    assert all(summary(metrics, metric_id).n == 0 for metric_id in metrics)


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute([[2, 2, 2, 2], [6, 6, 6, 6]], [[1] * 5, [6] * 5])
    assert summary(metrics, "burnout.sbi.total").n == 2


# --- hand-made cases: items ---------------------------------------------------------


def test_item_position_follows_the_spec_column_order() -> None:
    """Item N is the N-th column of the scale, not the N-th item of a subscale."""
    responses, features = build([[1] * 4], [[1] * 5])
    for position, code in enumerate(SBI.columns):
        responses[code] = pd.Series([position], dtype=pd.Int64Dtype())  # answers 0 to 8
    # Answers above 5 are no real answers, but the item scores only add the offset.
    metrics = burnout.compute(responses, features, SPEC)
    for position in range(1, 10):
        metric = summary(metrics, f"burnout.sbi.item{position}")
        assert (metric.n, metric.n_missing) == (1, 0)
        assert metric.mean == position  # answer position - 1, plus the offset 1


def test_item_summary_uses_the_scored_basis() -> None:
    metrics = groups()
    # Item 1 is the first exhaustion item: scores EX = 1 2 3 4 5 6 3 4.
    item1 = summary(metrics, "burnout.sbi.item1")
    assert (item1.n, item1.n_missing) == (8, 0)
    assert item1.mean == 3.5  # 28 / 8
    assert item1.sd == pytest.approx(math.sqrt(18 / 7))  # squares 18, ddof=1
    assert item1.median == 3.5
    assert (item1.q1, item1.q3) == (2.75, 4.25)  # linear interpolation
    assert (item1.min, item1.max) == (1.0, 6.0)
    # Item 2 is the first cynicism item: scores CY = 2 2 3 3 4 4 5 6.
    item2 = summary(metrics, "burnout.sbi.item2")
    assert item2.mean == 3.625  # 29 / 8
    assert (item2.min, item2.max) == (2.0, 6.0)


def test_item_summary_counts_empty_answers_as_missing() -> None:
    exhaustion: Items = [[None, 1, 1, 1], [3, 1, 1, 1], [4, 1, 1, 1]]
    metrics = compute(exhaustion, [[1] * 5] * 3)
    item1 = summary(metrics, "burnout.sbi.item1")
    assert (item1.n, item1.n_missing, item1.mean) == (2, 1, 3.5)
    item4 = summary(metrics, "burnout.sbi.item4")
    assert (item4.n, item4.n_missing, item4.mean) == (3, 0, 1.0)


def test_items_have_no_subgroups() -> None:
    ids = {d.id for d in burnout.definitions(SPEC)}
    assert {i for i in ids if ".item" in i} == {
        f"burnout.sbi.item{n}" for n in range(1, 10)
    }


# --- hand-made cases: subgroups -----------------------------------------------------


def test_burden_groups() -> None:
    metrics = groups()
    # Burdened: persons 0 2 4 6 7 (3 is undeterminable, 1 and 5 are not burdened).
    assert means(
        metrics,
        [
            "burnout.sbi.exhaustion.burdened",
            "burnout.sbi.cynicism.burdened",
            "burnout.sbi.total.burdened",
        ],
    ) == {
        "burnout.sbi.exhaustion.burdened": (5, 0, 12.8),  # 4 12 20 12 16
        "burnout.sbi.cynicism.burdened": (5, 0, 20.0),  # 10 15 20 25 30
        "burnout.sbi.total.burdened": (5, 0, 32.8),  # 14 27 40 37 46
    }
    exhaustion = summary(metrics, "burnout.sbi.exhaustion.burdened")
    assert exhaustion.sd == pytest.approx(math.sqrt(140.8 / 4))  # sum of squares 140.8
    assert exhaustion.median == 12.0
    # Not burdened: persons 1 and 5.
    assert means(
        metrics,
        [
            "burnout.sbi.exhaustion.nonburdened",
            "burnout.sbi.cynicism.nonburdened",
            "burnout.sbi.total.nonburdened",
        ],
    ) == {
        "burnout.sbi.exhaustion.nonburdened": (2, 0, 16.0),  # 8 24
        "burnout.sbi.cynicism.nonburdened": (2, 0, 15.0),  # 10 20
        "burnout.sbi.total.nonburdened": (2, 0, 31.0),  # 18 44
    }
    total = summary(metrics, "burnout.sbi.total.nonburdened")
    assert total.sd == pytest.approx(13 * math.sqrt(2))


def test_level_groups_of_subscales_and_total() -> None:
    metrics = groups()
    # Gym1: persons 0 1 4 6 (person 7 has no level); Gym2: persons 2 3; Gym3: person 5.
    expected = {
        "gym1": (4, 11.0, 16.25, 27.25),
        "gym2": (2, 14.0, 15.0, 29.0),
        "gym3": (1, 24.0, 20.0, 44.0),
    }
    for level, (n, exhaustion, cynicism, total) in expected.items():
        for segment, mean in (
            ("exhaustion", exhaustion),
            ("cynicism", cynicism),
            ("total", total),
        ):
            metric = summary(metrics, f"burnout.sbi.{segment}.{level}")
            assert (metric.n, metric.n_missing, metric.mean) == (n, 0, mean)
    gym3 = summary(metrics, "burnout.sbi.total.gym3")
    assert gym3.sd is None
    assert gym3.median == 44.0


def test_a_level_nobody_attends_is_computed_with_n_zero() -> None:
    metrics = groups()
    for segment in ("exhaustion", "cynicism", "total"):
        empty = summary(metrics, f"burnout.sbi.{segment}.gym4")
        assert empty == Summary(0, 0, None, None, None, None, None, None, None)


def test_gender_groups_of_the_total() -> None:
    metrics = groups()
    # W: persons 0 2 5 (14 27 44); M: persons 1 3 7 (18 31 46); D: person 4 (40);
    # person 6 has no gender and is in none of them.
    assert means(
        metrics, ["burnout.sbi.total.w", "burnout.sbi.total.m", "burnout.sbi.total.d"]
    ) == {
        "burnout.sbi.total.w": (3, 0, 85 / 3),
        "burnout.sbi.total.m": (3, 0, 95 / 3),
        "burnout.sbi.total.d": (1, 0, 40.0),
    }
    assert summary(metrics, "burnout.sbi.total.w").median == 27.0


def test_level_by_gender_groups_use_three_valued_membership() -> None:
    metrics = groups()
    # Person 6 (Gym1, no gender) and person 7 (no level, M) are undeterminable for the
    # cells they could belong to: in no cell, and not counted as missing.
    assert means(
        metrics,
        [
            "burnout.sbi.total.gym1_w",
            "burnout.sbi.total.gym1_m",
            "burnout.sbi.total.gym1_d",
            "burnout.sbi.total.gym2_w",
            "burnout.sbi.total.gym2_m",
            "burnout.sbi.total.gym2_d",
            "burnout.sbi.total.gym3_w",
            "burnout.sbi.total.gym3_m",
            "burnout.sbi.total.gym4_w",
        ],
    ) == {
        "burnout.sbi.total.gym1_w": (1, 0, 14.0),
        "burnout.sbi.total.gym1_m": (1, 0, 18.0),
        "burnout.sbi.total.gym1_d": (1, 0, 40.0),
        "burnout.sbi.total.gym2_w": (1, 0, 27.0),
        "burnout.sbi.total.gym2_m": (1, 0, 31.0),
        "burnout.sbi.total.gym2_d": (0, 0, None),
        "burnout.sbi.total.gym3_w": (1, 0, 44.0),
        "burnout.sbi.total.gym3_m": (0, 0, None),
        "burnout.sbi.total.gym4_w": (0, 0, None),
    }


def test_subscales_have_no_gender_groups() -> None:
    ids = {d.id for d in burnout.definitions(SPEC)}
    for segment in SUBSCALES:
        suffixes = {
            i.split(".", 3)[3] for i in ids if i.startswith(f"burnout.sbi.{segment}.")
        }
        assert suffixes == {*LEVELS, *BURDEN}


def test_empty_answers_in_a_group_are_missing_not_zero() -> None:
    # Person 2 (burdened, Gym2, W) left an exhaustion item empty: no exhaustion sum and
    # no total, a cynicism sum.
    exhaustion = [[v] * 4 for v in EX]
    exhaustion[2] = [3, None, 3, 3]
    metrics = compute(
        exhaustion,
        [[v] * 5 for v in CY],
        burdened=BURDENED,
        gender=GENDER,
        level=LEVEL,
    )
    whole = summary(metrics, "burnout.sbi.exhaustion")
    assert (whole.n, whole.n_missing) == (7, 1)
    burdened = summary(metrics, "burnout.sbi.exhaustion.burdened")
    assert (burdened.n, burdened.n_missing, burdened.mean) == (4, 1, 13.0)  # 4 20 12 16
    gym2 = summary(metrics, "burnout.sbi.exhaustion.gym2")
    assert (gym2.n, gym2.n_missing, gym2.mean) == (1, 1, 16.0)
    assert summary(metrics, "burnout.sbi.cynicism.gym2").n_missing == 0
    cell = summary(metrics, "burnout.sbi.total.gym2_w")
    assert (cell.n, cell.n_missing, cell.mean) == (0, 1, None)
    assert summary(metrics, "burnout.sbi.total.w").n_missing == 1
    assert summary(metrics, "burnout.sbi.total.m").n_missing == 0
    # The undeterminable respondents are not missing anywhere.
    assert summary(metrics, "burnout.sbi.total.nonburdened").n_missing == 0


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.version)
def test_subgroups_on_both_specs(spec: QuestionnaireSpec) -> None:
    metrics = compute(
        [[v] * 4 for v in EX],
        [[v] * 5 for v in CY],
        spec,
        burdened=BURDENED,
        gender=GENDER,
        level=LEVEL,
    )
    assert summary(metrics, "burnout.sbi.total.burdened").mean == 32.8
    assert summary(metrics, "burnout.sbi.cynicism.gym1").mean == 16.25
    assert summary(metrics, "burnout.sbi.total.gym1_d").mean == 40.0


# --- ids come from the spec ----------------------------------------------------------


def test_subscale_ids_are_derived_from_the_spec() -> None:
    raw = yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))
    subscales = raw["scales"]["SBI"]["subscales"]
    subscales["BETA"] = subscales.pop("CYNICISM")
    other = spec_from_mapping(raw)
    ids = [d.id for d in burnout.definitions(other)]
    assert [i for i in ids if i.count(".") == 2 and ".item" not in i] == [
        "burnout.sbi.exhaustion",
        "burnout.sbi.beta",
        "burnout.sbi.total",
    ]
    assert "burnout.sbi.beta.gym1" in ids
    assert "burnout.sbi.cynicism.gym1" not in ids
    metrics = compute(EXHAUSTION_ROWS, CYNICISM_ROWS, other)
    assert set(metrics) == set(ids)
    assert summary(metrics, "burnout.sbi.beta").mean == 16.25


# --- registry wiring -----------------------------------------------------------------


def expected_ids() -> set[str]:
    ids = {f"burnout.sbi.item{n}" for n in range(1, 10)}
    for segment in SUBSCALES:
        ids |= {f"burnout.sbi.{segment}"}
        ids |= {f"burnout.sbi.{segment}.{s}" for s in (*LEVELS, *BURDEN)}
    ids |= {"burnout.sbi.total"}
    ids |= {f"burnout.sbi.total.{s}" for s in (*CROSSTAB, *BURDEN)}
    return ids


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.version)
def test_expected_ids(spec: QuestionnaireSpec) -> None:
    assert {d.id for d in burnout.definitions(spec)} == expected_ids()
    # 9 items + 2 x (1 + 4 levels + 2 burden) + (1 + 19 crosstab + 2 burden)
    assert len(expected_ids()) == 9 + 2 * 7 + 22


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s.version)
def test_definitions_match_computed_ids_and_kinds(spec: QuestionnaireSpec) -> None:
    metrics = compute(EXHAUSTION_ROWS, CYNICISM_ROWS, spec)
    definitions = burnout.definitions(spec)
    assert {d.id for d in definitions} == set(metrics)
    default_registry(spec).check(metrics)
    assert all(d.domain == "burnout" for d in definitions)
    assert all(d.kind == "summary" for d in definitions)
    assert all(d.since == "2026.1" for d in definitions)
    assert all(d.comparable_since is None for d in definitions)


@pytest.mark.parametrize("fixture", ["synthetic_300.xlsx", "synthetic_2026_2_600.csv"])
def test_definitions_equal_the_computed_ids_on_the_fixtures(fixture: str) -> None:
    version = "2026.2" if "2026_2" in fixture else "2026.1"
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / fixture, fixture.rsplit(".")[1], spec)
    metrics = compute_metrics(responses, compute_features(responses, spec), spec)
    computed = {i for i in metrics if i.startswith("burnout.")}
    assert computed == {d.id for d in burnout.definitions(spec)}


def test_definition_items_are_the_spec_columns() -> None:
    by_id = {d.id: d for d in burnout.definitions(SPEC)}
    assert by_id["burnout.sbi.exhaustion"].items == EXHAUSTION
    assert by_id["burnout.sbi.cynicism"].items == CYNICISM
    assert by_id["burnout.sbi.total"].items == SBI.columns
    assert by_id["burnout.sbi.exhaustion.burdened"].items[: len(EXHAUSTION)] == (
        EXHAUSTION
    )
    assert by_id["burnout.sbi.total.gym2_m"].items == (
        *SBI.columns,
        "DQSTUFE",
        "DQSEX",
    )
    for position, code in enumerate(SBI.columns, start=1):
        assert by_id[f"burnout.sbi.item{position}"].items == (code,)
    for definition in by_id.values():
        for code in definition.items[: len(SBI.columns)]:
            SPEC.question(code)


# --- legacy parity ------------------------------------------------------------------


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)
    features = compute_features(responses, SPEC)
    metrics = compute_metrics(responses, features, SPEC)
    expected = load_expected(dataset)
    checked: set[str] = set()

    for segment in ("exhaustion", "cynicism", "total"):
        metric = summary(metrics, f"burnout.sbi.{segment}")
        assert metric.n_missing == 0  # the fixtures are complete
        for statistic, value in (("mean", metric.mean), ("sd", metric.sd)):
            key = f"burnout.sbi.{statistic}.{segment}"
            assert_parity(dataset, key, value)
            checked.add(key)

    assert checked == set(expected.under("burnout"))


# --- prototype parity (R58 baseline, questionnaire 2026.2) ----------------------------


def test_prototype_baseline_is_registered() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)


def test_prototype_parity() -> None:
    """Every burnout number of the prototype that has an id in ADR 0005 A.1 matches.

    The prototype also computes the subscales by gender and by level x gender; A.1 lists
    those only for the total, so the other keys are not compared (they are no reason to
    add a metric).
    """
    responses = read_responses(
        FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_2026_2
    )
    features = compute_features(responses, SPEC_2026_2)
    metrics = compute_metrics(responses, features, SPEC_2026_2)
    expected = load_expected(PROTOTYPE)
    ids = {d.id for d in burnout.definitions(SPEC_2026_2)}
    keys = set(expected.under("burnout"))
    compared = {key for key in keys if key.rsplit(".", 1)[0] in ids}
    skipped = keys - compared
    # Subscale x gender (2 x 2 groups) and subscale x level x gender (2 x 8 cells), mean
    # and n each; the diverse cells are not in the prototype.
    assert len(skipped) == 2 * (2 + 8) * 2
    assert all(key.split(".")[2] in SUBSCALES for key in skipped)
    for key in sorted(compared):
        metric_id, measure = key.rsplit(".", 1)
        metric = summary(metrics, metric_id)
        value = metric.n if measure == "n" else getattr(metric, measure)
        assert_parity(PROTOTYPE, key, value)
    # Every id with a prototype counterpart: the whole school and the items in full,
    # the groups with mean and n.
    assert {f"{i}.n" for i in ids if ".item" in i or i.count(".") == 2} <= compared
    assert f"{burnout.item_id(9)}.sd" in compared
    assert "burnout.sbi.total.gym4_w.mean" in compared
    assert "burnout.sbi.exhaustion.nonburdened.n" in compared
