"""Resilience metrics (R21, R67): hand-made cases, wiring, legacy and prototype."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    MetricSet,
    Summary,
    compute_metrics,
    default_registry,
    resilience,
)
from spot_report.questionnaire import QuestionnaireSpec, load_spec
from tests.parity import (
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    load_expected,
)

SPEC = load_spec("2026.1")
SPEC_V3 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
RES = SPEC.scale("RES")
RES_V3 = SPEC_V3.scale("RES")

TOTAL = "resilience.res.total"
BURDENED = "resilience.res.total.burdened"
NONBURDENED = "resilience.res.total.nonburdened"


def spread(total: int | None, columns: tuple[str, ...], top: int) -> list[int | None]:
    """Item answers (at most ``top`` each) that add up to ``total``; empty for None."""
    if total is None:
        return [None] * len(columns)
    answers = []
    for _ in columns:
        answers.append(min(top, total))
        total -= answers[-1]
    assert total == 0
    return answers


def base_responses(spec: QuestionnaireSpec) -> pd.DataFrame:
    """Rows of the synthetic fixture of ``spec``."""
    if spec.version == SPEC.version:
        return read_responses(FIXTURE_DIR / "synthetic_300.xlsx", "xlsx", spec)
    return read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", spec)


def build(
    res: list[int | None],
    phq9: list[int | None] | None = None,
    gad7: list[int | None] | None = None,
    spec: QuestionnaireSpec = SPEC,
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses whose RES, PHQ-9 and GAD-7 sums are the given ones (one per person).

    The rows are the first rows of a fixture; only these items are replaced. A ``None``
    leaves all items of that scale empty. Symptom sums default to 0. ``gender`` and
    ``level`` replace ``DQSEX`` / ``DQSTUFE`` (``None`` entries are empty answers).
    """
    phq9 = phq9 if phq9 is not None else [0] * len(res)
    gad7 = gad7 if gad7 is not None else [0] * len(res)
    responses = base_responses(spec).head(len(res)).reset_index(drop=True)
    for sums, columns, top in (
        (res, spec.scale("RES").columns, 4),
        (phq9, spec.scale("PHQ9").columns, 3),
        (gad7, spec.scale("GAD7").columns, 3),
    ):
        rows = [spread(total, columns, top) for total in sums]
        for position, code in enumerate(columns):
            column = [row[position] for row in rows]
            responses[code] = pd.Series(column, dtype=pd.Int64Dtype())
    for code, answers in (("DQSEX", gender), ("DQSTUFE", level)):
        if answers is not None:
            responses[code] = pd.Series(answers, dtype=pd.StringDtype())
    return responses, compute_features(responses, spec)


def compute(
    res: list[int | None],
    phq9: list[int | None] | None = None,
    gad7: list[int | None] | None = None,
    spec: QuestionnaireSpec = SPEC,
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> MetricSet:
    responses, features = build(res, phq9, gad7, spec, gender, level)
    return resilience.compute(responses, features, spec)


def summary(metrics: MetricSet, metric_id: str) -> Summary:
    metric = metrics[metric_id]
    assert isinstance(metric, Summary)
    return metric


# Six respondents. Burdened (rows 0-2): PHQ-9 12, GAD-7 11, PHQ-9 10 (GAD-7 missing).
# Not burdened (row 3): both scores below 10. Undeterminable (rows 4-5): only GAD-7
# present and below 10 (row 4), neither score (row 5). RES sums 20 30 10 25 35 40.
RES_SUMS: list[int | None] = [20, 30, 10, 25, 35, 40]
PHQ_SUMS: list[int | None] = [12, 3, 10, 4, None, None]
GAD_SUMS: list[int | None] = [0, 11, None, 6, 2, None]


# --- hand-made cases ---------------------------------------------------------------


def test_total_summary() -> None:
    metric = summary(compute(RES_SUMS, PHQ_SUMS, GAD_SUMS), TOTAL)
    assert (metric.n, metric.n_missing) == (6, 0)
    assert metric.mean == 26.666666666666668  # 160 / 6
    assert metric.sd == pytest.approx(math.sqrt(583.3333333333334 / 5))  # ddof=1
    assert metric.median == 27.5
    assert (metric.q1, metric.q3) == (21.25, 33.75)  # linear interpolation
    assert (metric.min, metric.max) == (10.0, 40.0)


def test_burdened_is_any_cutoff_even_with_a_missing_score() -> None:
    metric = summary(compute(RES_SUMS, PHQ_SUMS, GAD_SUMS), BURDENED)
    assert (metric.n, metric.n_missing) == (3, 0)
    assert metric.mean == 20.0  # rows 0, 1, 2: 20, 30, 10
    assert metric.sd == 10.0


def test_nonburdened_needs_both_scores_below_the_cutoffs() -> None:
    # Row 3: both scores below the cut-offs. Row 4: only GAD-7 present and below its
    # cut-off; the missing PHQ-9 could be 10 or more, so the row is in no group (the
    # previous program counted it as non-burdened, ADR 0004). Row 5 has no score.
    metrics = compute(RES_SUMS, PHQ_SUMS, GAD_SUMS)
    metric = summary(metrics, NONBURDENED)
    assert (metric.n, metric.n_missing) == (1, 0)
    assert (metric.mean, metric.sd) == (25.0, None)


def test_groups_do_not_overlap_and_leave_out_respondents_without_scores() -> None:
    metrics = compute(RES_SUMS, PHQ_SUMS, GAD_SUMS)
    assert (
        summary(metrics, BURDENED).n + summary(metrics, NONBURDENED).n
        == summary(metrics, TOTAL).n - 2
    )


def test_a_cutoff_exactly_at_ten_is_burdened() -> None:
    metrics = compute([5, 6], [10, 9], [0, 9])
    assert summary(metrics, BURDENED).mean == 5.0
    assert summary(metrics, NONBURDENED).mean == 6.0


def test_an_empty_item_makes_the_sum_missing_not_partial() -> None:
    # Respondent 1 left one RES item empty (D12): no sum, counted as missing in every
    # group they belong to. The answered items are not summed alone.
    responses, features = build([20, 30, 10, 25], [12, 12, 0, 0], [0] * 4)
    responses.loc[1, RES.columns[3]] = pd.NA
    features = compute_features(responses, SPEC)
    metrics = resilience.compute(responses, features, SPEC)
    total = summary(metrics, TOTAL)
    assert (total.n, total.n_missing) == (3, 1)
    assert total.mean == 55 / 3  # not (20 + 30 + 10 + 25) / 4
    burdened = summary(metrics, BURDENED)
    assert (burdened.n, burdened.n_missing, burdened.mean) == (1, 1, 20.0)
    nonburdened = summary(metrics, NONBURDENED)
    assert (nonburdened.n, nonburdened.n_missing, nonburdened.mean) == (2, 0, 17.5)


def test_single_value_has_no_sd() -> None:
    """The previous program showed 0.00; here the SD is undefined (``None``)."""
    metrics = compute([22], [11], [0])
    metric = summary(metrics, BURDENED)
    assert (metric.n, metric.mean, metric.sd, metric.median) == (1, 22.0, None, 22.0)


def test_empty_group_has_no_statistics() -> None:
    metrics = compute([22, 18], [0, 0], [0, 0])
    assert summary(metrics, BURDENED) == Summary(
        0, 0, None, None, None, None, None, None, None
    )


def test_nobody_has_a_sum() -> None:
    metrics = compute([None, None], [12, 0], [0, 0])
    assert set(metrics) == {d.id for d in resilience.definitions(SPEC)}
    assert summary(metrics, TOTAL) == Summary(
        0, 2, None, None, None, None, None, None, None
    )
    assert summary(metrics, BURDENED).n_missing == 1


def test_no_respondents() -> None:
    metrics = compute([])
    assert all(summary(metrics, i).n == 0 for i in (TOTAL, BURDENED, NONBURDENED))


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute([10, 20], [12, 0], [0, 0])
    assert summary(metrics, BURDENED).n == 1
    assert summary(metrics, NONBURDENED).n == 1


# --- crosstab subgroups (R67) --------------------------------------------------------

# Eight respondents (RES sums, gender, level). Row 6 has no RES sum; row 5 has no gender
# and row 7 no level, so each is in no population that depends on the empty column.
CT_RES: list[int | None] = [10, 20, 30, 40, 5, 15, None, 25]
CT_GENDER: list[str | None] = ["W", "W", "M", "M", "D", None, "W", "M"]
CT_LEVEL: list[str | None] = [
    "Gym1", "Gym1", "Gym2", "Gym1", "Gym2", "Gym1", "Gym1", None,
]  # fmt: skip

# Sums of squared deviations from the mean, by hand.
SS_M = (30 - 95 / 3) ** 2 + (40 - 95 / 3) ** 2 + (25 - 95 / 3) ** 2
SS_GYM1 = sum((v - 21.25) ** 2 for v in (10, 20, 40, 15))

# suffix -> (n, n_missing, mean, sd); the SD is hand-computed (ddof=1) where n >= 2.
CROSSTAB_EXPECTED: dict[str, tuple[int, int, float | None, float | None]] = {
    "w": (2, 1, 15.0, math.sqrt(50)),  # rows 0, 1 (row 6 without a sum)
    "m": (3, 0, 95 / 3, math.sqrt(SS_M / 2)),  # rows 2, 3, 7
    "d": (1, 0, 5.0, None),  # row 4
    "gym1": (4, 1, 21.25, math.sqrt(SS_GYM1 / 3)),  # rows 0, 1, 3, 5, 6
    "gym2": (2, 0, 17.5, math.sqrt(312.5)),  # rows 2, 4
    "gym3": (0, 0, None, None),
    "gym4": (0, 0, None, None),
    "gym1_w": (2, 1, 15.0, math.sqrt(50)),  # rows 0, 1, 6
    "gym1_m": (1, 0, 40.0, None),  # row 3; row 7 has no level
    "gym1_d": (0, 0, None, None),  # row 5 has no gender
    "gym2_w": (0, 0, None, None),
    "gym2_m": (1, 0, 30.0, None),  # row 2
    "gym2_d": (1, 0, 5.0, None),  # row 4
    "gym3_w": (0, 0, None, None),
    "gym3_m": (0, 0, None, None),
    "gym3_d": (0, 0, None, None),
    "gym4_w": (0, 0, None, None),
    "gym4_m": (0, 0, None, None),
    "gym4_d": (0, 0, None, None),
}  # fmt: skip


@pytest.mark.parametrize("spec", [SPEC, SPEC_V3], ids=["2026.1", "2026.2"])
def test_crosstab_summaries(spec: QuestionnaireSpec) -> None:
    metrics = compute(CT_RES, spec=spec, gender=CT_GENDER, level=CT_LEVEL)
    assert set(CROSSTAB_EXPECTED) == set(CROSSTAB)
    for suffix, (n, n_missing, mean, sd) in CROSSTAB_EXPECTED.items():
        metric = summary(metrics, f"{TOTAL}.{suffix}")
        assert (metric.n, metric.n_missing) == (n, n_missing), suffix
        assert metric.mean == pytest.approx(mean), suffix
        assert metric.sd == pytest.approx(sd), suffix


def test_crosstab_quartiles_and_extremes() -> None:
    metric = summary(compute(CT_RES, gender=CT_GENDER, level=CT_LEVEL), f"{TOTAL}.gym1")
    # Values 10 15 20 40, linear quartiles.
    assert (metric.min, metric.q1, metric.median, metric.q3, metric.max) == (
        10.0, 13.75, 17.5, 25.0, 40.0,
    )  # fmt: skip


def test_total_counts_everyone_whatever_gender_and_level() -> None:
    metrics = compute(CT_RES, gender=CT_GENDER, level=CT_LEVEL)
    total = summary(metrics, TOTAL)
    assert (total.n, total.n_missing) == (7, 1)
    assert total.mean == 145 / 7


def test_gender_populations_leave_out_empty_gender_without_counting_it_missing() -> (
    None
):
    metrics = compute(CT_RES, gender=CT_GENDER, level=CT_LEVEL)
    counted = sum(
        summary(metrics, f"{TOTAL}.{s}").n + summary(metrics, f"{TOTAL}.{s}").n_missing
        for s in ("w", "m", "d")
    )
    assert counted == 7  # the respondent with an empty gender is in none (row 5)


def test_subgroup_with_burden_group() -> None:
    # Row 0 burdened (PHQ-9 12), rows 1-3 not; the crosstab ids do not depend on it.
    metrics = compute(
        [10, 20, 30, 40], [12, 0, 0, 0], [0] * 4, gender=["W"] * 4, level=["Gym1"] * 4
    )
    assert summary(metrics, f"{TOTAL}.gym1_w").mean == 25.0
    assert summary(metrics, BURDENED).mean == 10.0
    assert summary(metrics, NONBURDENED).mean == 30.0


def test_crosstab_ids_of_the_prototype_spec_have_the_same_codes() -> None:
    spec_ids = {d.id for d in resilience.definitions(SPEC)}
    assert {d.id for d in resilience.definitions(SPEC_V3)} == spec_ids


# --- registry wiring -----------------------------------------------------------------


CROSSTAB = [
    "w",
    "m",
    "d",
    "gym1",
    "gym2",
    "gym3",
    "gym4",
    "gym1_m",
    "gym1_w",
    "gym1_d",
    "gym2_m",
    "gym2_w",
    "gym2_d",
    "gym3_m",
    "gym3_w",
    "gym3_d",
    "gym4_m",
    "gym4_w",
    "gym4_d",
]


@pytest.mark.parametrize("spec", [SPEC, SPEC_V3], ids=["2026.1", "2026.2"])
def test_expected_ids(spec: QuestionnaireSpec) -> None:
    assert {d.id for d in resilience.definitions(spec)} == {
        "resilience.res.total",
        "resilience.res.total.burdened",
        "resilience.res.total.nonburdened",
        *(f"resilience.res.total.{suffix}" for suffix in CROSSTAB),
    }


@pytest.mark.parametrize("spec", [SPEC, SPEC_V3], ids=["2026.1", "2026.2"])
def test_definitions_match_computed_ids_and_kinds(spec: QuestionnaireSpec) -> None:
    metrics = compute(RES_SUMS, PHQ_SUMS, GAD_SUMS, spec)
    definitions = resilience.definitions(spec)
    assert {d.id for d in definitions} == set(metrics)
    default_registry(spec).check(metrics)
    assert all(d.domain == "resilience" for d in definitions)
    assert all(d.since == SPEC.version for d in definitions)  # exists since 2026.1
    assert all(d.comparable_from == SPEC.version for d in definitions)
    assert {d.kind for d in definitions} == {"summary"}


def test_definition_items_are_the_spec_columns() -> None:
    columns = {
        "DQSEX",
        "DQSTUFE",
        *SPEC.scale("PHQ9").columns,
        *SPEC.scale("GAD7").columns,
    }
    for definition in resilience.definitions(SPEC):
        assert definition.items[: len(RES.columns)] == RES.columns
        for code in definition.items:
            SPEC.question(code)
        assert set(definition.items[len(RES.columns) :]) <= columns


def test_subgroup_items() -> None:
    items = {d.id: d.items[len(RES.columns) :] for d in resilience.definitions(SPEC)}
    assert items[TOTAL] == ()
    assert items[f"{TOTAL}.w"] == ("DQSEX",)
    assert items[f"{TOTAL}.gym2"] == ("DQSTUFE",)
    assert items[f"{TOTAL}.gym2_d"] == ("DQSTUFE", "DQSEX")


# --- legacy parity ------------------------------------------------------------------


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)
    features = compute_features(responses, SPEC)
    metrics = compute_metrics(responses, features, SPEC)
    expected = load_expected(dataset)
    checked: set[str] = set()

    for group, metric_id in (
        ("all", TOTAL),
        ("burdened", BURDENED),
        ("nonburdened", NONBURDENED),
    ):
        metric = summary(metrics, metric_id)
        assert metric.n_missing == 0  # the fixtures are complete
        for key, value in (
            (f"resilience.res.{group}.n", metric.n),
            (f"resilience.res.{group}.mean", metric.mean),
            (f"resilience.res.{group}.sd", metric.sd),
        ):
            assert_parity(dataset, key, value)
            checked.add(key)

    # The legacy histogram keys (`resilience.res.hist.*`) are no longer compared: the
    # histogram metric was removed (roadmap R81).
    assert checked == {
        key
        for key in expected.under("resilience")
        if not key.startswith("resilience.res.hist.")
    }


# --- prototype baseline (questionnaire 2026.2) -------------------------------------

PROTOTYPE = "synthetic_2026_2_600"
#: Ids without a prototype number: the prototype has no "diverse" population.
NOT_IN_PROTOTYPE = {f"{TOTAL}.{s}" for s in CROSSTAB if s.endswith("d")}


def test_prototype_parity() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_V3)
    features = compute_features(responses, SPEC_V3)
    metrics = compute_metrics(responses, features, SPEC_V3)
    expected = load_expected(PROTOTYPE)
    checked: set[str] = set()

    for metric_id in resilience_ids(metrics):
        if metric_id in NOT_IN_PROTOTYPE:
            assert not expected.under(metric_id)
            continue
        metric = summary(metrics, metric_id)
        for stat, value in (
            ("n", metric.n),
            ("mean", metric.mean),
            ("sd", metric.sd),
            ("n_missing", metric.n_missing),
        ):
            key = f"{metric_id}.{stat}"
            if key not in expected:  # the prototype shows fewer statistics per group
                continue
            assert_parity(PROTOTYPE, key, value)
            checked.add(key)

    assert checked == set(expected.under("resilience"))


def resilience_ids(metrics: MetricSet) -> list[str]:
    return [metric_id for metric_id in metrics if metric_id.startswith("resilience.")]


def test_prototype_missing_sums_are_the_english_version() -> None:
    """24 responses (English, before 2026-12-18) have no RES answers; the rest all."""
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_V3)
    metrics = compute_metrics(responses, compute_features(responses, SPEC_V3), SPEC_V3)
    total = summary(metrics, TOTAL)
    assert (total.n, total.n_missing) == (576, 24)
    assert total.n_missing == int(
        responses[list(RES_V3.columns)].isna().all(axis=1).sum()
    )
