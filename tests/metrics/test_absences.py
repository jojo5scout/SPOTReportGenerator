"""Absence metrics (R16, R64): hand-made cases, spec gaps, fixtures, parity.

The hand-made table (spec 2026.2) covers an empty ``FEHLTAGQ0`` (with and without an
answer to ``FEHLTAGQ1``), a "yes" without a bucket, a "no" in the group
``burdened_not_diagnosed`` (the D12 exception of ``absences.days.6plus``) and ``NA`` in
``burdened``, ``DIAGQ0``, ``DQSEX`` and ``DQSTUFE``.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import pytest
import yaml

from spot_report.features import burden_group, compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Distribution,
    MetricSet,
    Proportion,
    absences,
    compute_metrics,
    default_registry,
)
from spot_report.metrics.absences import DAYS_ID, REPORTED_ID, SIX_PLUS_ID
from spot_report.questionnaire import QuestionnaireSpec, load_spec, spec_from_mapping
from tests.parity import assert_parity, expected_datasets, load_expected

SPEC_1 = load_spec("2026.1")
SPEC_2 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
PROTOTYPE = "synthetic_2026_2_600"
STRING = pd.StringDtype(na_value=pd.NA)
BOOLEAN = pd.BooleanDtype()
NA = None
CATEGORIES_1 = ("FE01", "FE05", "FE10", "FE20")
CATEGORIES_2 = ("FE01", "FE03", "FE06", "FE11", "FE20")

# --- the hand-made table (spec 2026.2) -----------------------------------------------
#
#  #  DQSEX DQSTUFE DIAGQ0 burdened FEHLTAGQ0 FEHLTAGQ1 burden_group
#  0  W     Gym1    Ja     True     FEJA      FE20      b_diagnosed
#  1  M     Gym1    Nein   True     FEJA      FE03      b_not_diag.
#  2  W     Gym2    NOANS  True     FEJA      FE06      b_not_diag.
#  3  M     Gym2    Nein   True     FENE      -         b_not_diag.
#  4  D     Gym1    Ja     False    FEJA      FE01      nonburdened
#  5  W     Gym3    Ja     NA       FEJA      FE11      NA
#  6  W     Gym1    Nein   False    FENE      -         nonburdened
#  7  M     Gym3    Ja     True     FENE      -         b_diagnosed
#  8  W     -       Nein   True     -         -         b_not_diag.
#  9  -     Gym2    Ja     False    FEJA      -         nonburdened
# 10  M     Gym4    -      True     FEJA      FE06      NA
# 11  W     Gym4    Ja     True     -         FE11      b_diagnosed

GENDER = ["W", "M", "W", "M", "D", "W", "W", "M", "W", NA, "M", "W"]
LEVEL = ["Gym1", "Gym1", "Gym2", "Gym2", "Gym1", "Gym3"]
LEVEL += ["Gym1", "Gym3", NA, "Gym2", "Gym4", "Gym4"]
DIAGNOSIS = ["Ja", "Nein", "NOANS", "Nein", "Ja", "Ja"]
DIAGNOSIS += ["Nein", "Ja", "Nein", "Ja", NA, "Ja"]
BURDENED = [True, True, True, True, False, NA, False, True, True, False, True, True]
ANY = ["FEJA", "FEJA", "FEJA", "FENE", "FEJA", "FEJA"]
ANY += ["FENE", "FENE", NA, "FEJA", "FEJA", NA]
DAYS = ["FE20", "FE03", "FE06", NA, "FE01", "FE11"]
DAYS += [NA, NA, NA, NA, "FE06", "FE11"]


#: The same table with the buckets of spec 2026.1 (``FE01 FE05 FE10 FE20``).
DAYS_1 = ["FE20", "FE10", "FE05", NA, "FE01", "FE01"]
DAYS_1 += [NA, NA, NA, NA, "FE20", "FE05"]


def _strings(values: Sequence[str | None]) -> pd.Series:
    return pd.Series(list(values), dtype=STRING)


def table(
    spec: QuestionnaireSpec = SPEC_2,
    *,
    gender: Sequence[str | None] = GENDER,
    level: Sequence[str | None] = LEVEL,
    diagnosis: Sequence[str | None] = DIAGNOSIS,
    burdened: Sequence[bool | None] = BURDENED,
    any_absence: Sequence[str | None] = ANY,
    days: Sequence[str | None] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses with the columns the absence domain reads, and matching features."""
    if days is None:
        days = DAYS_1 if "FE05" in spec.question("FEHLTAGQ1").codes else DAYS
    responses = pd.DataFrame(
        {
            "DQSEX": _strings(gender),
            "DQSTUFE": _strings(level),
            "DIAGQ0": _strings(diagnosis),
            "FEHLTAGQ0": _strings(any_absence),
            "FEHLTAGQ1": _strings(days),
        }
    )
    burdened_flag = pd.Series(list(burdened), dtype=BOOLEAN)
    diagnosed = pd.Series(
        [NA if v is None else v == "Ja" for v in diagnosis], dtype=BOOLEAN
    )
    features = pd.DataFrame(
        {
            "burdened": burdened_flag,
            "diagnosis": diagnosed,
            "burden_group": burden_group(burdened_flag, diagnosed),
        }
    )
    return responses, features


def compute(spec: QuestionnaireSpec = SPEC_2, **kwargs: object) -> MetricSet:
    responses, features = table(spec, **kwargs)  # type: ignore[arg-type]
    return absences.compute(responses, features, spec)


def proportion(metrics: MetricSet, metric_id: str) -> tuple[int, int, int]:
    metric = metrics[metric_id]
    assert isinstance(metric, Proportion), metric_id
    return metric.k, metric.n, metric.n_missing


def distribution(
    metrics: MetricSet, metric_id: str, categories: tuple[str, ...] = CATEGORIES_2
) -> tuple[tuple[int, ...], int]:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution), metric_id
    assert metric.categories == categories
    return metric.counts, metric.n_missing


# --- any absence ---------------------------------------------------------------------


def test_reported_of_everyone_leaves_out_the_empty_answer() -> None:
    # 7 yes of the 10 who answered (rows 8 and 11 are empty and not counted as "no").
    assert proportion(compute(), REPORTED_ID) == (7, 10, 2)


@pytest.mark.parametrize(
    ("suffix", "expected"),
    [
        ("w", (3, 4, 2)),
        ("m", (2, 4, 0)),
        ("d", (1, 1, 0)),
        ("gym1", (3, 4, 0)),
        ("gym2", (2, 3, 0)),
        ("gym3", (1, 2, 0)),
        ("gym4", (1, 1, 1)),
        ("gym1_w", (1, 2, 0)),
        ("gym1_m", (1, 1, 0)),
        ("gym1_d", (1, 1, 0)),
        ("gym2_w", (1, 1, 0)),
        ("gym2_m", (0, 1, 0)),
        ("gym2_d", (0, 0, 0)),
        ("gym3_w", (1, 1, 0)),
        ("gym3_m", (0, 1, 0)),
        ("gym3_d", (0, 0, 0)),
        ("gym4_w", (0, 0, 1)),
        ("gym4_m", (1, 1, 0)),
        ("gym4_d", (0, 0, 0)),
        ("burdened", (4, 6, 2)),
        ("nonburdened", (2, 3, 0)),
        ("burdened_diagnosed", (1, 2, 1)),
        ("burdened_not_diagnosed", (2, 3, 1)),
    ],
)
def test_reported_in_a_subgroup(suffix: str, expected: tuple[int, int, int]) -> None:
    assert proportion(compute(), f"{REPORTED_ID}.{suffix}") == expected


def test_undeterminable_membership_is_neither_member_nor_missing() -> None:
    metrics = compute()
    # Row 9 has no DQSEX and answered FEHLTAGQ0: in no gender or level x gender cell;
    # row 5 has burdened NA, row 10 has no DIAGQ0 (burden group NA).
    gender_n = sum(proportion(metrics, f"{REPORTED_ID}.{g}")[1] for g in "wmd")
    assert gender_n == 9
    burden_n = sum(
        proportion(metrics, f"{REPORTED_ID}.{s}")[1]
        for s in ("burdened_diagnosed", "burdened_not_diagnosed", "nonburdened")
    )
    assert burden_n == 2 + 3 + 3  # rows 5 and 10 are in neither burden group


def test_all_empty_answers_give_n_missing() -> None:
    metrics = compute(any_absence=[NA] * 12)
    assert proportion(metrics, REPORTED_ID) == (0, 0, 12)
    assert proportion(metrics, f"{REPORTED_ID}.w") == (0, 0, 6)


# --- bucket distribution -------------------------------------------------------------


def test_days_distribution_of_everyone() -> None:
    metrics = compute()
    # Rows 0, 1, 2, 4, 5, 10, 11 answered FEHLTAGQ1 (row 11 without a FEHLTAGQ0).
    assert distribution(metrics, DAYS_ID) == ((1, 1, 2, 2, 1), 5)
    assert metrics[DAYS_ID].n == 7  # type: ignore[union-attr]


def test_days_distribution_burdened() -> None:
    metrics = compute()
    # Burdened rows 0, 1, 2, 3, 7, 8, 10, 11; answered 0, 1, 2, 10, 11.
    assert distribution(metrics, f"{DAYS_ID}.burdened") == ((0, 1, 2, 1, 1), 3)


def test_days_distribution_nonburdened() -> None:
    metrics = compute()
    # Nonburdened rows 4, 6, 9; only row 4 answered.
    assert distribution(metrics, f"{DAYS_ID}.nonburdened") == ((1, 0, 0, 0, 0), 2)


def test_days_distribution_has_no_other_subgroups() -> None:
    ids = {d.id for d in absences.definitions(SPEC_2) if d.id.startswith(DAYS_ID)}
    assert ids == {DAYS_ID, f"{DAYS_ID}.burdened", f"{DAYS_ID}.nonburdened"}


# --- 6 days or more ------------------------------------------------------------------


def test_six_plus_counts_a_no_as_fewer_than_six_days() -> None:
    metrics = compute()
    # Burdened, not diagnosed: rows 1 (FE03), 2 (FE06), 3 (FENE, no bucket), 8 (empty
    # FEHLTAGQ0). Row 3 is in n although FEHLTAGQ1 is empty; row 8 is missing.
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (1, 3, 1)


def test_six_plus_ignores_a_bucket_without_an_answer_to_the_first_question() -> None:
    days = list(DAYS)
    days[8] = "FE20"  # row 8: FEHLTAGQ0 empty but a bucket in the group
    metrics = compute(days=days)
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (1, 3, 1)


def test_six_plus_yes_without_a_bucket_is_in_the_denominator() -> None:
    any_absence = list(ANY)
    any_absence[3] = "FEJA"  # row 3: yes, but no bucket
    metrics = compute(any_absence=any_absence)
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (1, 3, 1)


def test_six_plus_codes_come_from_the_spec() -> None:
    raw = yaml.safe_load(
        (
            Path(__file__).parents[2]
            / "src/spot_report/questionnaire/specs/2026.2.yaml"
        ).read_text(encoding="utf-8")
    )
    raw["single_choice"]["FEHLTAGQ1"]["groups"]["6plus"] = ["FE20"]
    other = spec_from_mapping(raw)
    metrics = compute(other)
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (0, 3, 1)


# --- spec versions -------------------------------------------------------------------


def test_spec_2026_1_has_no_six_plus_id() -> None:
    ids = {d.id for d in absences.definitions(SPEC_1)}
    assert not any(i.startswith(SIX_PLUS_ID) for i in ids)
    assert len(ids) == 27
    assert (
        absences.definitions(SPEC_2)[-1].id == f"{SIX_PLUS_ID}.burdened_not_diagnosed"
    )


def test_spec_2026_1_buckets_and_subgroups() -> None:
    metrics = compute(SPEC_1)
    assert distribution(metrics, DAYS_ID, CATEGORIES_1) == ((2, 2, 1, 2), 5)
    assert distribution(metrics, f"{DAYS_ID}.burdened", CATEGORIES_1) == (
        (0, 2, 1, 2),
        3,
    )
    assert distribution(metrics, f"{DAYS_ID}.nonburdened", CATEGORIES_1) == (
        (1, 0, 0, 0),
        2,
    )
    assert proportion(metrics, f"{REPORTED_ID}.burdened_not_diagnosed") == (2, 3, 1)


def test_every_id_is_comparable_since_2026_2() -> None:
    for spec in (SPEC_1, SPEC_2):
        for definition in absences.definitions(spec):
            assert definition.domain == "absences"
            assert definition.comparable_since == "2026.2"
            assert definition.comparable_from == "2026.2"
            assert definition.since == "2026.1"


def test_expected_ids_for_2026_2() -> None:
    ids = {d.id: d.kind for d in absences.definitions(SPEC_2)}
    suffixes = [
        *"wmd",
        *(f"gym{n}" for n in range(1, 5)),
        *(f"gym{n}_{g}" for n in range(1, 5) for g in "wmd"),
        "burdened",
        "nonburdened",
        "burdened_diagnosed",
        "burdened_not_diagnosed",
    ]
    expected = {REPORTED_ID: "proportion", DAYS_ID: "distribution"}
    expected |= {f"{REPORTED_ID}.{s}": "proportion" for s in suffixes}
    expected |= {f"{DAYS_ID}.{s}": "distribution" for s in ("burdened", "nonburdened")}
    expected[f"{SIX_PLUS_ID}.burdened_not_diagnosed"] = "proportion"
    assert ids == expected


def test_definition_items_are_spec_columns() -> None:
    for spec in (SPEC_1, SPEC_2):
        for definition in absences.definitions(spec):
            for item in definition.items:
                assert item in spec.known_columns or spec.question(item)


def test_definitions_match_computed_ids_and_kinds() -> None:
    for spec in (SPEC_1, SPEC_2):
        metrics = compute(spec)
        assert {d.id for d in absences.definitions(spec)} == set(metrics)
        default_registry(spec).check(metrics)


# --- generic cases -------------------------------------------------------------------


def test_yes_code_and_buckets_come_from_the_spec() -> None:
    raw = yaml.safe_load(
        (
            Path(__file__).parents[2]
            / "src/spot_report/questionnaire/specs/2026.1.yaml"
        ).read_text(encoding="utf-8")
    )
    raw["single_choice"]["FEHLTAGQ0"]["yes_code"] = "FENE"
    raw["single_choice"]["FEHLTAGQ1"]["codes"] = ["FE20", "FE10", "FE05", "FE01"]
    other = spec_from_mapping(raw)
    metrics = compute(other)
    assert proportion(metrics, REPORTED_ID) == (3, 10, 2)
    assert distribution(metrics, DAYS_ID, ("FE20", "FE10", "FE05", "FE01")) == (
        (2, 1, 2, 2),
        5,
    )


def test_no_respondents() -> None:
    metrics = compute(
        gender=[], level=[], diagnosis=[], burdened=[], any_absence=[], days=[]
    )
    assert proportion(metrics, REPORTED_ID) == (0, 0, 0)
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (0, 0, 0)
    assert metrics[DAYS_ID].n == 0  # type: ignore[union-attr]


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute(
        gender=["D"],
        level=["Gym1"],
        diagnosis=["Ja"],
        burdened=[True],
        any_absence=["FEJA"],
        days=["FE20"],
    )
    assert proportion(metrics, f"{REPORTED_ID}.gym1_d") == (1, 1, 0)
    assert distribution(metrics, f"{DAYS_ID}.burdened") == ((0, 0, 0, 0, 1), 0)
    assert proportion(metrics, f"{SIX_PLUS_ID}.burdened_not_diagnosed") == (0, 0, 0)


# --- the synthetic fixtures ----------------------------------------------------------


def _fixture(name: str, spec: QuestionnaireSpec) -> tuple[pd.DataFrame, MetricSet]:
    responses = read_responses(FIXTURE_DIR / name, "csv", spec)
    features = compute_features(responses, spec)
    return responses, absences.compute(responses, features, spec)


@pytest.mark.parametrize(
    ("spec", "fixture"),
    [(SPEC_1, "synthetic_300.csv"), (SPEC_2, "synthetic_2026_2_600.csv")],
)
def test_definitions_equal_computed_ids(spec: QuestionnaireSpec, fixture: str) -> None:
    _, metrics = _fixture(fixture, spec)
    definitions = absences.definitions(spec)
    assert len({d.id for d in definitions}) == len(definitions)
    assert set(metrics) == {d.id for d in definitions}
    for definition in definitions:
        assert metrics[definition.id].kind == definition.kind


# --- legacy parity ------------------------------------------------------------------


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC_1)
    metrics = compute_metrics(responses, compute_features(responses, SPEC_1), SPEC_1)
    expected = load_expected(dataset)
    checked: set[str] = set()

    def check(key: str, new: float | None) -> None:
        assert_parity(dataset, key, new)
        checked.add(key)

    top = metrics[REPORTED_ID]
    assert isinstance(top, Proportion)
    check("absences.top.n", top.k)
    check("absences.top.pct", top.share)

    metric = metrics[DAYS_ID]
    assert isinstance(metric, Distribution)
    assert metric.shares is not None
    for code, count, share in zip(
        metric.categories, metric.counts, metric.shares, strict=True
    ):
        check(f"absences.bucket.count.{code}", count)
        check(f"absences.bucket.pct.{code}", share)

    assert checked == set(expected.under("absences"))


# --- prototype baseline (R58) --------------------------------------------------------

#: Ids without a prototype key: the prototype leaves out the "diverse" cells, the
#: two diagnosis groups, ``absences.days.6plus.burdened_not_diagnosed`` (it has the
#: key for the burdened group instead).
NOT_IN_PROTOTYPE = {
    "absences.absence.reported.d",
    "absences.absence.reported.gym1_d",
    "absences.absence.reported.gym2_d",
    "absences.absence.reported.gym3_d",
    "absences.absence.reported.gym4_d",
    "absences.absence.reported.burdened_diagnosed",
    "absences.absence.reported.burdened_not_diagnosed",
    "absences.days.6plus.burdened_not_diagnosed",
}


def _prototype_values(metric_id: str, metric: object) -> dict[str, float | int | None]:
    if isinstance(metric, Proportion):
        return {
            f"{metric_id}.k": metric.k,
            f"{metric_id}.n": metric.n,
            f"{metric_id}.pct": metric.share,
        }
    assert isinstance(metric, Distribution)
    values: dict[str, float | int | None] = {f"{metric_id}.n": metric.n}
    shares = metric.shares or (None,) * len(metric.categories)
    for category, count, share in zip(
        metric.categories, metric.counts, shares, strict=True
    ):
        values[f"{metric_id}.count.{category}"] = count
        values[f"{metric_id}.pct.{category}"] = share
    return values


def test_prototype_parity() -> None:
    _, metrics = _fixture("synthetic_2026_2_600.csv", SPEC_2)
    expected = load_expected(PROTOTYPE)
    compared: set[str] = set()
    for metric_id, metric in metrics.items():
        for key, value in _prototype_values(metric_id, metric).items():
            if key in expected:
                assert_parity(PROTOTYPE, key, value)
                compared.add(metric_id)
    assert set(metrics) - compared == NOT_IN_PROTOTYPE
