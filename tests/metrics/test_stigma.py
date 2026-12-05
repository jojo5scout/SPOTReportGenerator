"""Stigma metrics (R19, R65): hand-made cases, wiring, legacy and prototype parity."""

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
    stigma,
)
from spot_report.metrics.stigma import (
    BURDENED_SUBGROUP,
    CROSSTAB_POSITIONS,
    item_id,
    item_suffixes,
)
from spot_report.questionnaire import QuestionnaireSpec, load_spec
from tests.parity import (
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    load_expected,
)

SPEC = load_spec("2026.1")
SPEC_2026_2 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
ITEMS = SPEC.scale("STIG").columns
BOOLEAN = pd.BooleanDtype()
PROTOTYPE = "synthetic_2026_2_600"
CROSSTAB = (
    "w",
    "m",
    "d",
    "gym1",
    "gym2",
    "gym3",
    "gym4",
    *(f"gym{level}_{g}" for level in range(1, 5) for g in ("w", "m", "d")),
)


def build(
    columns: dict[str, list[int | None]],
    burdened: list[bool | None],
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses with the given stigma items and a feature table with ``burdened``.

    Items not given are filled with 5, gender and level with ``W`` and ``Gym1``. The
    rows are the first rows of a fixture; only the columns the domain reads are
    replaced.
    """
    count = len(burdened)
    base = read_responses(FIXTURE_DIR / "synthetic_300.xlsx", "xlsx", SPEC)
    responses = base.head(count).reset_index(drop=True)
    for code in ITEMS:
        values = columns.get(code, [5] * count)
        responses[code] = pd.Series(values, dtype=pd.Int64Dtype())
    responses["DQSEX"] = pd.Series(gender or ["W"] * count, dtype=pd.StringDtype())
    responses["DQSTUFE"] = pd.Series(level or ["Gym1"] * count, dtype=pd.StringDtype())
    features = compute_features(responses, SPEC)
    features["burdened"] = pd.Series(burdened, dtype=BOOLEAN)
    return responses, features


def compute(
    columns: dict[str, list[int | None]],
    burdened: list[bool | None],
    gender: list[str | None] | None = None,
    level: list[str | None] | None = None,
) -> MetricSet:
    responses, features = build(columns, burdened, gender, level)
    return stigma.compute(responses, features, SPEC)


def summary(metrics: MetricSet, metric_id: str) -> Summary:
    metric = metrics[metric_id]
    assert isinstance(metric, Summary)
    return metric


# Eight respondents. Item 1 (reversed, 11 - answer) takes the answers 1 2 3 4 5 6 7 9,
# so its scores are 10 9 8 7 6 5 4 2. Item 5 (not reversed) takes 1 to 8. Burdened are
# rows 0, 2, 4, 6 and 7 (scores 10 8 6 4 2); row 3 is undeterminable (NA), rows 1 and
# 5 are not burdened (scores 9 and 5).
Q1 = [1, 2, 3, 4, 5, 6, 7, 9]
Q5 = [1, 2, 3, 4, 5, 6, 7, 8]
BURDENED = [True, False, True, None, True, False, True, True]
GENDER = ["W", "M", "W", "W", "D", "M", None, "W"]
LEVEL = ["Gym1", "Gym1", "Gym2", "Gym2", "Gym1", "Gym3", "Gym1", None]


# --- hand-made cases ---------------------------------------------------------------


def test_summary_of_all_respondents_uses_the_reversed_scores() -> None:
    metric = summary(compute({ITEMS[0]: Q1}, BURDENED), item_id(1))
    assert (metric.n, metric.n_missing) == (8, 0)
    assert metric.mean == pytest.approx(6.375)  # 51 / 8 (4.625 unreversed)
    assert metric.sd == pytest.approx(math.sqrt(7.125))  # ddof=1, sum of squares 49.875
    assert metric.median == 6.5
    assert (metric.q1, metric.q3) == (4.75, 8.25)  # linear interpolation
    assert (metric.min, metric.max) == (2.0, 10.0)


def test_summary_of_the_burdened_subgroup() -> None:
    metric = summary(compute({ITEMS[0]: Q1}, BURDENED), item_id(1, BURDENED_SUBGROUP))
    # Scores 10 8 6 4 2: undeterminable and unburdened respondents are not in the group.
    assert (metric.n, metric.n_missing) == (5, 0)
    assert metric.mean == 6.0
    assert metric.sd == pytest.approx(math.sqrt(10))  # (16 + 4 + 0 + 4 + 16) / 4
    assert (metric.q1, metric.median, metric.q3) == (4.0, 6.0, 8.0)


def test_summary_of_the_nonburdened_subgroup() -> None:
    metric = summary(compute({ITEMS[0]: Q1}, BURDENED), item_id(1, "nonburdened"))
    # Scores 9 and 5 (rows 1 and 5); the undeterminable row 3 is not in the group and
    # not missing.
    assert (metric.n, metric.n_missing) == (2, 0)
    assert metric.mean == 7.0
    assert metric.sd == pytest.approx(math.sqrt(8))
    assert (metric.q1, metric.median, metric.q3) == (6.0, 7.0, 8.0)


def test_nonburdened_exists_for_every_item() -> None:
    metrics = compute({}, BURDENED)
    for position in range(1, len(ITEMS) + 1):
        assert summary(metrics, item_id(position, "nonburdened")).n == 2


def test_only_items_one_and_three_are_reversed() -> None:
    columns = {code: [position] * 3 for position, code in enumerate(ITEMS, start=1)}
    metrics = compute(columns, [True, False, None])
    # 11 - answer for items 1 and 3 (the spec's reverse list), the answer otherwise.
    for position, score in zip(range(1, 6), (10, 2, 8, 4, 5), strict=True):
        assert summary(metrics, item_id(position)).mean == score
        assert summary(metrics, item_id(position, BURDENED_SUBGROUP)).mean == score
        assert summary(metrics, item_id(position, BURDENED_SUBGROUP)).n == 1


def test_reversal_follows_the_spec_not_the_position() -> None:
    assert SPEC.scale("STIG").reverse == (ITEMS[0], ITEMS[2])
    assert (SPEC.scale("STIG").min_value, SPEC.scale("STIG").max_value) == (1, 10)


def test_gender_subgroups() -> None:
    metrics = compute({ITEMS[0]: Q1, ITEMS[4]: Q5}, BURDENED, GENDER, LEVEL)
    # Item 1 scores 10 9 8 7 6 5 4 2; item 5 scores 1 to 8. Row 6 has no gender.
    women = summary(metrics, item_id(1, "w"))  # rows 0, 2, 3, 7: 10 8 7 2
    assert (women.n, women.n_missing, women.mean) == (4, 0, 6.75)
    assert women.median == 7.5
    men = summary(metrics, item_id(1, "m"))  # rows 1, 5: 9 5
    assert (men.n, men.mean, men.sd) == (2, 7.0, pytest.approx(math.sqrt(8)))
    diverse = summary(metrics, item_id(1, "d"))  # row 4: 6
    assert (diverse.n, diverse.mean, diverse.sd) == (1, 6.0, None)
    assert summary(metrics, item_id(5, "w")).mean == 4.0  # 1 3 4 8, not reversed
    assert summary(metrics, item_id(5, "m")).mean == 4.0  # 2 6
    assert summary(metrics, item_id(5, "d")).mean == 5.0


def test_level_subgroups() -> None:
    metrics = compute({ITEMS[0]: Q1}, BURDENED, GENDER, LEVEL)
    gym1 = summary(metrics, item_id(1, "gym1"))  # rows 0, 1, 4, 6: 10 9 6 4
    assert (gym1.n, gym1.mean) == (4, 7.25)
    gym2 = summary(metrics, item_id(1, "gym2"))  # rows 2, 3: 8 7
    assert (gym2.n, gym2.mean) == (2, 7.5)
    assert summary(metrics, item_id(1, "gym3")).mean == 5.0  # row 5
    # Nobody is in Gym4; row 7 has no level and is in no level group.
    assert summary(metrics, item_id(1, "gym4")) == Summary(
        0, 0, None, None, None, None, None, None, None
    )


def test_level_by_gender_subgroups_use_three_valued_membership() -> None:
    metrics = compute({ITEMS[0]: Q1}, BURDENED, GENDER, LEVEL)
    assert summary(metrics, item_id(1, "gym1_w")).mean == 10.0  # row 0 only
    assert summary(metrics, item_id(1, "gym1_m")).mean == 9.0  # row 1
    assert summary(metrics, item_id(1, "gym1_d")).mean == 6.0  # row 4
    assert summary(metrics, item_id(1, "gym2_w")).mean == 7.5  # rows 2, 3
    assert summary(metrics, item_id(1, "gym3_m")).mean == 5.0  # row 5
    assert summary(metrics, item_id(1, "gym2_m")).n == 0
    # Row 6 (Gym1, no gender) and row 7 (W, no level) are in no combined cell and are
    # not counted as missing.
    cells = [
        summary(metrics, item_id(1, f"gym{n}_{g}"))
        for n in range(1, 5)
        for g in ("w", "m", "d")
    ]
    assert sum(cell.n for cell in cells) == 6
    assert all(cell.n_missing == 0 for cell in cells)


def test_crosstab_subgroups_exist_only_for_items_one_and_five() -> None:
    metrics = compute({}, BURDENED, GENDER, LEVEL)
    assert CROSSTAB_POSITIONS == (1, 5)
    for position in range(1, 6):
        has = item_id(position, "gym1_w") in metrics
        assert has is (position in CROSSTAB_POSITIONS)
        assert item_id(position, "nonburdened") in metrics


def test_empty_answers_are_missing_not_zero() -> None:
    # Row 1 (not burdened) and row 2 (burdened) left item 2 empty (D12).
    columns = {ITEMS[1]: [4, None, None, 6]}
    metrics = compute(columns, [True, False, True, True])
    everyone = summary(metrics, item_id(2))
    assert (everyone.n, everyone.n_missing, everyone.mean) == (2, 2, 5.0)
    burdened = summary(metrics, item_id(2, BURDENED_SUBGROUP))
    assert (burdened.n, burdened.n_missing, burdened.mean) == (2, 1, 5.0)
    nonburdened = summary(metrics, item_id(2, "nonburdened"))
    assert (nonburdened.n, nonburdened.n_missing, nonburdened.mean) == (0, 1, None)


def test_empty_answers_in_a_crosstab_group_are_missing() -> None:
    # Row 1 (woman) left item 1 empty; row 2 has no gender and is not counted anywhere.
    columns = {ITEMS[0]: [4, None, 3, 6]}
    metrics = compute(
        columns, [True] * 4, gender=["W", "W", None, "W"], level=["Gym1"] * 4
    )
    women = summary(metrics, item_id(1, "w"))  # scores 7 and 5
    assert (women.n, women.n_missing, women.mean) == (2, 1, 6.0)
    assert summary(metrics, item_id(1, "m")).n_missing == 0
    everyone = summary(metrics, item_id(1))
    assert (everyone.n, everyone.n_missing) == (3, 1)


def test_single_value_has_no_sd() -> None:
    """The previous program printed "nan"; here the SD is undefined (``None``)."""
    metrics = compute({ITEMS[0]: [3, 7]}, [True, False])
    burdened = summary(metrics, item_id(1, BURDENED_SUBGROUP))
    assert (burdened.n, burdened.mean, burdened.sd) == (1, 8.0, None)
    assert burdened.median == 8.0


def test_empty_subgroup_is_computed_with_n_zero() -> None:
    metrics = compute({}, [False, None, False])
    burdened = summary(metrics, item_id(3, BURDENED_SUBGROUP))
    assert burdened == Summary(0, 0, None, None, None, None, None, None, None)
    assert summary(metrics, item_id(3)).n == 3


def test_nobody_answered_an_item() -> None:
    metrics = compute({ITEMS[4]: [None, None]}, [True, True])
    assert summary(metrics, item_id(5)).n_missing == 2
    assert summary(metrics, item_id(5)).mean is None


def test_no_respondents() -> None:
    metrics = compute({}, [])
    assert summary(metrics, item_id(1)).n == 0
    assert summary(metrics, item_id(1, BURDENED_SUBGROUP)).n == 0
    assert summary(metrics, item_id(1, "gym1_w")).n == 0


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute({ITEMS[0]: [8]}, [True])
    assert summary(metrics, item_id(1, BURDENED_SUBGROUP)).mean == 3.0


# --- registry wiring -----------------------------------------------------------------


def expected_ids() -> set[str]:
    ids = {f"stigma.stig.item{n}" for n in range(1, 6)}
    ids |= {
        f"{metric_id}.{suffix}"
        for metric_id in list(ids)
        for suffix in ("burdened", "nonburdened")
    }
    ids |= {f"stigma.stig.item{n}.{suffix}" for n in (1, 5) for suffix in CROSSTAB}
    return ids


@pytest.mark.parametrize("spec", [SPEC, SPEC_2026_2], ids=lambda s: s.version)
def test_definitions_match_computed_ids_and_kinds(spec: QuestionnaireSpec) -> None:
    metrics = compute({}, [True, False])
    ids = {d.id for d in stigma.definitions(spec)}
    assert ids == set(metrics)
    default_registry(spec).check(MetricSet({i: metrics[i] for i in ids}))
    assert all(d.domain == "stigma" for d in stigma.definitions(spec))
    assert all(d.kind == "summary" for d in stigma.definitions(spec))
    assert all(d.since == "2026.1" for d in stigma.definitions(spec))
    assert all(d.comparable_since is None for d in stigma.definitions(spec))


@pytest.mark.parametrize("spec", [SPEC, SPEC_2026_2], ids=lambda s: s.version)
def test_expected_ids(spec: QuestionnaireSpec) -> None:
    assert {d.id for d in stigma.definitions(spec)} == expected_ids()
    assert len(expected_ids()) == 5 * 3 + 2 * len(CROSSTAB)


@pytest.mark.parametrize("fixture", ["synthetic_300.xlsx", "synthetic_2026_2_600.csv"])
def test_definitions_equal_the_computed_ids_on_the_fixtures(fixture: str) -> None:
    version = "2026.2" if "2026_2" in fixture else "2026.1"
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / fixture, fixture.rsplit(".")[1], spec)
    metrics = compute_metrics(responses, compute_features(responses, spec), spec)
    computed = {i for i in metrics if i.startswith("stigma.")}
    assert computed == {d.id for d in stigma.definitions(spec)}


def test_definition_items_are_the_spec_columns_in_order() -> None:
    by_id = {d.id: d for d in stigma.definitions(SPEC)}
    for position, code in enumerate(ITEMS, start=1):
        assert by_id[item_id(position)].items == (code,)
        SPEC.question(code)
        for suffix in item_suffixes(SPEC, position):
            items = by_id[item_id(position, suffix)].items
            assert items[0] == code
            assert len(items) > 1  # the columns membership depends on
    assert by_id[item_id(1, "w")].items == (ITEMS[0], "DQSEX")
    assert by_id[item_id(5, "gym2_m")].items == (ITEMS[4], "DQSTUFE", "DQSEX")


# --- legacy parity ------------------------------------------------------------------


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)
    features = compute_features(responses, SPEC)
    metrics = compute_metrics(responses, features, SPEC)
    expected = load_expected(dataset)
    checked: set[str] = set()

    def check(key: str, new: float | None) -> None:
        assert_parity(dataset, key, new)
        checked.add(key)

    for position in range(1, len(ITEMS) + 1):
        legacy = f"Q{position}"
        everyone = summary(metrics, item_id(position))
        check(f"stigma.all.stats.mean.{legacy}", everyone.mean)
        check(f"stigma.all.stats.sd.{legacy}", everyone.sd)
        for group, metric in (
            ("all", everyone),
            ("burdened", summary(metrics, item_id(position, BURDENED_SUBGROUP))),
        ):
            prefix = f"stigma.{group}.chart.box.{legacy}"
            check(f"{prefix}.n", metric.n)
            check(f"{prefix}.median", metric.median)
            check(f"{prefix}.q1", metric.q1)
            check(f"{prefix}.q3", metric.q3)

    # The legacy whisker keys (`*.whislo`, `*.whishi`) are no longer compared: the
    # whisker helper was removed (roadmap R81).
    assert checked == {
        key
        for key in expected.under("stigma")
        if not key.endswith((".whislo", ".whishi"))
    }


# --- prototype parity (R58 baseline, questionnaire 2026.2) ----------------------------


def test_prototype_baseline_is_registered() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)


def test_prototype_parity() -> None:
    """Every stigma number of the prototype that has an id in ADR 0005 A.1 matches.

    The prototype also computes the crosstab for item 4, which A.1 does not list; those
    keys are not compared. Items 1 and 3 are reversed by the prototype as well, so no
    deviation is recorded.
    """
    responses = read_responses(
        FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_2026_2
    )
    features = compute_features(responses, SPEC_2026_2)
    metrics = compute_metrics(responses, features, SPEC_2026_2)
    expected = load_expected(PROTOTYPE)
    keys = set(expected.under("stigma"))
    skipped = {
        key
        for key in keys
        if key.startswith(f"{item_id(4)}.")
        and key.split(".")[3]
        not in ("burdened", "nonburdened", "mean", "n", "sd", "median")
    }
    assert len(skipped) == 28  # the item 4 crosstab: mean and n of 14 groups
    checked: set[str] = set()
    for key in sorted(keys - skipped):
        metric_id, measure = key.rsplit(".", 1)
        metric = summary(metrics, metric_id)
        value = metric.n if measure == "n" else getattr(metric, measure)
        assert_parity(PROTOTYPE, key, value)
        checked.add(key)
    assert checked == keys - skipped
    # The crosstab of items 1 and 5 is compared in full (no diverse cells in the
    # prototype).
    for position in CROSSTAB_POSITIONS:
        assert sum(k.startswith(f"{item_id(position)}.gym") for k in checked) == 24
        assert f"{item_id(position, 'w')}.mean" in checked
