"""Symptom metrics (R17, R60): hand-made cases, wiring, legacy and prototype parity."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest
import yaml

from spot_report.features import (
    GAD7_SEVERITY_CATEGORIES,
    PHQ9_SEVERITY_CATEGORIES,
    compute_features,
)
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Distribution,
    MetricSet,
    Proportion,
    compute_metrics,
    default_registry,
    symptoms,
)
from spot_report.metrics.symptoms import (
    COMBINED_ID,
    GAD7_CUTOFF_ID,
    GAD7_SEVERITY_ID,
    IMPAIRMENT_DISTRIBUTION_ID,
    IMPAIRMENT_ELEVATED_ID,
    ITEM9_DISTRIBUTION_ID,
    ITEM9_ELEVATED_ID,
    PHQ9_CUTOFF_ID,
    PHQ9_SEVERITY_ID,
)
from spot_report.questionnaire import QuestionnaireSpec, load_spec, spec_from_mapping
from tests.parity import (
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    load_expected,
)

SPEC = load_spec("2026.1")
SPEC_V3 = load_spec("2026.2")
STRING = pd.StringDtype(na_value=pd.NA)
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
PHQ9_ITEMS = SPEC.scale("PHQ9").columns
GAD7_ITEMS = SPEC.scale("GAD7").columns


@dataclass(frozen=True)
class Person:
    """One respondent; ``None`` means the score (or the answer) is missing."""

    phq9: int | None
    item9: int
    gad7: int | None
    impairment: int | None
    gender: str | None = "W"
    level: str | None = "Gym1"
    diagnosis: str | None = "Nein"
    depression: bool = False
    anxiety: bool = False


def spread(total: int, count: int) -> list[int]:
    """Item values 0-3 with the given sum, filled from the first item."""
    items = []
    for _ in range(count):
        items.append(min(3, total))
        total -= items[-1]
    assert total == 0
    return items


def responses_for(
    people: Sequence[Person],
    spec: QuestionnaireSpec = SPEC,
    fixture: str = "synthetic_300.xlsx",
) -> pd.DataFrame:
    """Complete responses (first rows of a fixture) with the symptom columns replaced.

    A missing PHQ-9 or GAD-7 score is one empty item (the item 9 answer stays). Gender,
    level, ``DIAGQ0`` and the two ``DIAGQ1`` options come from the person.
    """
    base = read_responses(FIXTURE_DIR / fixture, fixture.rsplit(".", 1)[1], spec)
    responses = base.head(len(people)).reset_index(drop=True)
    phq9_items = spec.scale("PHQ9").columns
    gad7_items = spec.scale("GAD7").columns
    columns: dict[str, list[object]] = {code: [] for code in phq9_items + gad7_items}
    for person in people:
        phq9 = (
            [None, *spread(0, 7)]
            if person.phq9 is None
            else spread(person.phq9 - person.item9, 8)
        )
        gad7 = [None, *spread(0, 6)] if person.gad7 is None else spread(person.gad7, 7)
        for code, value in zip(phq9_items, [*phq9, person.item9], strict=True):
            columns[code].append(value)
        for code, value in zip(gad7_items, gad7, strict=True):
            columns[code].append(value)
    for code, values in columns.items():
        responses[code] = pd.Series(values, dtype=pd.Int64Dtype())
    responses["SIPHQ"] = pd.Series(
        [p.impairment for p in people], dtype=pd.Int64Dtype()
    )
    for code, values in (
        ("DQSEX", [p.gender for p in people]),
        ("DQSTUFE", [p.level for p in people]),
        ("DIAGQ0", [p.diagnosis for p in people]),
        ("DIAGQ1[DEPR]", ["Y" if p.depression else None for p in people]),
        ("DIAGQ1[ANGS]", ["Y" if p.anxiety else None for p in people]),
    ):
        responses[code] = pd.Series(values, dtype=STRING)
    return responses


def compute(people: Sequence[Person]) -> MetricSet:
    responses = responses_for(people)
    return symptoms.compute(responses, compute_features(responses, SPEC), SPEC)


def compute_v3(people: Sequence[Person]) -> MetricSet:
    """The same for specification 2026.2 (``DIAGQ0`` has the no-answer code)."""
    responses = responses_for(people, SPEC_V3, "synthetic_2026_2_600.csv")
    return symptoms.compute(responses, compute_features(responses, SPEC_V3), SPEC_V3)


def distribution(metrics: MetricSet, metric_id: str) -> Distribution:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution)
    return metric


def proportion(metrics: MetricSet, metric_id: str) -> Proportion:
    metric = metrics[metric_id]
    assert isinstance(metric, Proportion)
    return metric


# Ten respondents, by hand. PHQ-9 sums 0 4 5 9 10 14 15 19 20 and one missing; GAD-7
# sums 0 4 9 10 5 14 15 16 and a missing one (row 8) and 3 (row 9).
PEOPLE = [
    Person(phq9=0, item9=0, gad7=0, impairment=0),
    Person(phq9=4, item9=0, gad7=4, impairment=1),
    Person(phq9=5, item9=1, gad7=9, impairment=2),
    Person(phq9=9, item9=1, gad7=10, impairment=3),
    Person(phq9=10, item9=2, gad7=5, impairment=2),
    Person(phq9=14, item9=2, gad7=14, impairment=1),
    Person(phq9=15, item9=3, gad7=15, impairment=0),
    Person(phq9=19, item9=3, gad7=16, impairment=2),
    Person(phq9=20, item9=3, gad7=None, impairment=None),
    Person(phq9=None, item9=0, gad7=3, impairment=3),
]


# --- hand-made cases ---------------------------------------------------------------


def test_phq9_severity_counts_the_bands_in_order() -> None:
    metric = distribution(compute(PEOPLE), PHQ9_SEVERITY_ID)
    assert metric.categories == PHQ9_SEVERITY_CATEGORIES
    assert metric.counts == (2, 2, 2, 2, 1)
    # Row 9 has an empty item, so the score cannot be computed (D12).
    assert (metric.n, metric.n_missing) == (9, 1)


def test_gad7_severity_counts_the_bands_in_order() -> None:
    metric = distribution(compute(PEOPLE), GAD7_SEVERITY_ID)
    assert metric.categories == GAD7_SEVERITY_CATEGORIES
    assert metric.counts == (3, 2, 2, 2)
    assert (metric.n, metric.n_missing) == (9, 1)


def test_cutoffs_use_respondents_with_a_score() -> None:
    metrics = compute(PEOPLE)
    assert proportion(metrics, PHQ9_CUTOFF_ID) == Proportion(5, 9, 1)
    assert proportion(metrics, GAD7_CUTOFF_ID) == Proportion(4, 9, 1)


def test_combined_leaves_out_an_undeterminable_respondent() -> None:
    metric = proportion(compute(PEOPLE), COMBINED_ID)
    # Rows 3-8 are burdened; row 8 by PHQ-9 alone (GAD-7 missing). Row 9 has no
    # PHQ-9 score and GAD-7 below 10: undeterminable, left out.
    assert metric == Proportion(6, 9, 1)


def test_item9_and_impairment_distributions_and_cut() -> None:
    metrics = compute(PEOPLE)
    item9 = distribution(metrics, ITEM9_DISTRIBUTION_ID)
    assert item9.categories == ("0", "1", "2", "3")
    # Row 9 answered item 9 although its PHQ-9 score is missing.
    assert item9.counts == (3, 2, 2, 3)
    assert (item9.n, item9.n_missing) == (10, 0)
    assert proportion(metrics, ITEM9_ELEVATED_ID) == Proportion(5, 10, 0)
    impairment = distribution(metrics, IMPAIRMENT_DISTRIBUTION_ID)
    assert impairment.categories == ("0", "1", "2", "3")
    assert impairment.counts == (2, 2, 3, 2)
    assert (impairment.n, impairment.n_missing) == (9, 1)
    assert proportion(metrics, IMPAIRMENT_ELEVATED_ID) == Proportion(5, 9, 1)


def test_empty_item9_is_missing() -> None:
    responses = responses_for(PEOPLE[:3])
    features = compute_features(responses, SPEC)
    features.loc[1, "phq9_item9"] = pd.NA
    metrics = symptoms.compute(responses, features, SPEC)
    assert distribution(metrics, ITEM9_DISTRIBUTION_ID).counts == (1, 1, 0, 0)
    assert distribution(metrics, ITEM9_DISTRIBUTION_ID).n_missing == 1
    assert proportion(metrics, ITEM9_ELEVATED_ID) == Proportion(0, 2, 1)


def test_nobody_has_a_score() -> None:
    people = [Person(phq9=None, item9=0, gad7=None, impairment=None)] * 3
    metrics = compute(people)
    assert distribution(metrics, PHQ9_SEVERITY_ID) == Distribution(
        PHQ9_SEVERITY_CATEGORIES, (0,) * 5, 3
    )
    assert proportion(metrics, PHQ9_CUTOFF_ID) == Proportion(0, 0, 3)
    assert proportion(metrics, COMBINED_ID) == Proportion(0, 0, 3)
    assert distribution(metrics, IMPAIRMENT_DISTRIBUTION_ID).n_missing == 3
    assert proportion(metrics, IMPAIRMENT_ELEVATED_ID) == Proportion(0, 0, 3)


def test_no_respondents() -> None:
    metrics = compute([])
    assert distribution(metrics, GAD7_SEVERITY_ID).n == 0
    assert proportion(metrics, COMBINED_ID) == Proportion(0, 0, 0)


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute([Person(phq9=12, item9=2, gad7=3, impairment=3)])
    assert proportion(metrics, PHQ9_CUTOFF_ID) == Proportion(1, 1, 0)
    assert distribution(metrics, PHQ9_SEVERITY_ID).counts == (0, 0, 1, 0, 0)


def test_answer_categories_come_from_the_spec() -> None:
    raw = yaml.safe_load(
        (
            Path(__file__).parents[2]
            / "src/spot_report/questionnaire/specs/2026.1.yaml"
        ).read_text(encoding="utf-8")
    )
    raw["numeric"]["SIPHQ"]["max"] = 4
    other = spec_from_mapping(raw)
    responses = responses_for(PEOPLE[:2])
    metrics = symptoms.compute(responses, compute_features(responses, other), other)
    assert distribution(metrics, IMPAIRMENT_DISTRIBUTION_ID).categories == (
        "0",
        "1",
        "2",
        "3",
        "4",
    )


# --- report v3 subgroups, by hand --------------------------------------------------

# Twelve respondents (phq9, item9, gad7, impairment, gender, level, DIAGQ0, depression
# option, anxiety option). PHQ-9 cut-off T F T F F T NA NA F T F T; GAD-7 cut-off
# F T T F F F T F F T F F; burdened T T T F F T T NA F T F T.
V3_PEOPLE = [
    Person(12, 2, 3, 3, "W", "Gym1", "Ja", depression=True),  # 0 burdened, diagnosed
    Person(4, 0, 11, 2, "W", "Gym1", "Nein", anxiety=True),  # 1 burdened, not diagnosed
    Person(15, 3, 14, 1, "M", "Gym2", "Nein", depression=True, anxiety=True),  # 2
    Person(3, 0, 2, 0, "M", "Gym2", "Ja"),  # 3 not burdened
    Person(9, 1, 9, 2, "W", "Gym2", "Nein"),  # 4 not burdened
    Person(10, 1, 0, None, "D", "Gym3", "Ja", depression=True),  # 5 PHQ-9 only
    Person(None, 0, 12, 3, "M", "Gym3", "Nein"),  # 6 burdened by GAD-7, no PHQ-9
    Person(None, 0, 4, 1, None, "Gym3", None),  # 7 burdened undetermined
    Person(5, 1, 6, 2, "W", "Gym4", None),  # 8 not burdened, DIAGQ0 empty
    Person(20, 3, 15, 3, "W", "Gym4", "Nein", depression=True, anxiety=True),  # 9
    Person(2, 0, 1, 0, "M", None, "Ja"),  # 10 not burdened, level empty
    Person(11, 2, 5, 1, "D", "Gym4", "Ja", anxiety=True),  # 11 PHQ-9 only
]


@pytest.fixture(scope="module")
def v3() -> MetricSet:
    return compute(V3_PEOPLE)


def check(metrics: MetricSet, metric_id: str, k: int, n: int, n_missing: int) -> None:
    metric = proportion(metrics, metric_id)
    assert (metric.k, metric.n, metric.n_missing) == (k, n, n_missing), metric_id


def test_the_hand_made_burden_is_as_described(v3: MetricSet) -> None:
    check(v3, "symptoms.combined.burdened", 7, 11, 1)
    check(v3, "symptoms.phq9.cutoff10", 5, 10, 2)
    check(v3, "symptoms.gad7.cutoff10", 4, 12, 0)


@pytest.mark.parametrize(
    ("suffix", "phq9", "gad7"),
    [
        # women: rows 0 1 4 8 9; men: rows 2 3 6 10 (row 6 has no PHQ-9 score).
        ("w", (2, 5, 0), (2, 5, 0)),
        ("m", (1, 3, 1), (2, 4, 0)),
    ],
)
def test_cutoffs_by_gender(
    v3: MetricSet,
    suffix: str,
    phq9: tuple[int, int, int],
    gad7: tuple[int, int, int],
) -> None:
    check(v3, f"symptoms.phq9.cutoff10.{suffix}", *phq9)
    check(v3, f"symptoms.gad7.cutoff10.{suffix}", *gad7)


def test_cutoffs_by_the_ticked_diagnosis_option(v3: MetricSet) -> None:
    # Depression ticked: rows 0 2 5 9, all with PHQ-9 at least 10. DIAGQ0 is not
    # consulted (row 2 says "no"). Anxiety ticked: rows 1 2 9 11, GAD-7 T T T F.
    check(v3, "symptoms.phq9.cutoff10.depression_diagnosis", 4, 4, 0)
    check(v3, "symptoms.gad7.cutoff10.anxiety_diagnosis", 3, 4, 0)


def test_a_missing_score_in_a_diagnosis_option_group_is_n_missing() -> None:
    people = [
        Person(12, 2, 3, 3, depression=True),
        Person(None, 0, 3, 3, depression=True),
        Person(None, 0, 3, 3),
    ]
    check(compute(people), "symptoms.phq9.cutoff10.depression_diagnosis", 1, 1, 1)


@pytest.mark.parametrize(
    ("suffix", "counts"),
    [
        ("w", (3, 5, 0)),
        ("m", (2, 4, 0)),
        ("d", (2, 2, 0)),
        ("gym1", (2, 2, 0)),
        ("gym2", (1, 3, 0)),
        ("gym3", (2, 2, 1)),  # row 7 is undetermined
        ("gym4", (2, 3, 0)),  # row 10 has no level
        ("gym1_w", (2, 2, 0)),
        ("gym1_m", (0, 0, 0)),
        ("gym1_d", (0, 0, 0)),
        ("gym2_w", (0, 1, 0)),
        ("gym2_m", (1, 2, 0)),
        ("gym2_d", (0, 0, 0)),
        ("gym3_w", (0, 0, 0)),  # row 7 has no gender: not in any gym3 cell
        ("gym3_m", (1, 1, 0)),
        ("gym3_d", (1, 1, 0)),
        ("gym4_w", (1, 2, 0)),
        ("gym4_m", (0, 0, 0)),
        ("gym4_d", (1, 1, 0)),
        ("diagnosed", (3, 5, 0)),  # rows 0 3 5 10 11
        ("not_diagnosed_no", (4, 5, 0)),  # rows 1 2 4 6 9; empty DIAGQ0 in neither
    ],
)
def test_combined_burden_by_subgroup(
    v3: MetricSet, suffix: str, counts: tuple[int, int, int]
) -> None:
    check(v3, f"symptoms.combined.burdened.{suffix}", *counts)


def test_combined_burden_n_missing_counts_only_members() -> None:
    # Row 7 (gym3, no gender) is undeterminable for gym3_w and not counted there, but
    # it is a gym3 member whose burden is unknown.
    people = [Person(12, 2, 3, 3, "W", "Gym3"), Person(None, 0, 4, 1, "W", "Gym3")]
    metrics = compute(people)
    check(metrics, "symptoms.combined.burdened.gym3_w", 1, 1, 1)
    check(metrics, "symptoms.combined.burdened.gym3_m", 0, 0, 0)


def test_only_phq9_only_gad7_and_both_among_respondents_with_both_scores(
    v3: MetricSet,
) -> None:
    # Rows 6 and 7 lack the PHQ-9 score: n_missing 2, n 10.
    check(v3, "symptoms.combined.only_phq9", 3, 10, 2)  # rows 0 5 11
    check(v3, "symptoms.combined.only_gad7", 1, 10, 2)  # row 1
    check(v3, "symptoms.combined.both", 2, 10, 2)  # rows 2 9


def test_nobody_has_both_scores() -> None:
    metrics = compute([Person(None, 0, 12, 1), Person(12, 2, None, 1)])
    for name in ("only_phq9", "only_gad7", "both"):
        check(metrics, f"symptoms.combined.{name}", 0, 0, 2)


def test_burden_groups_among_respondents_with_a_determined_group(
    v3: MetricSet,
) -> None:
    # Rows 7 (burden undetermined) and 8 (not burdened, DIAGQ0 empty) are n_missing.
    check(v3, "symptoms.groups.burdened_diagnosed", 3, 10, 2)  # rows 0 5 11
    check(v3, "symptoms.groups.burdened_not_diagnosed", 4, 10, 2)  # rows 1 2 6 9


@pytest.mark.parametrize(
    ("suffix", "counts"),
    [
        ("w", (2, 4, 1)),  # rows 0 1 4 8 9; row 8 undetermined
        ("m", (2, 4, 0)),
        ("gym1", (1, 2, 0)),
        ("gym2", (1, 3, 0)),
        ("gym3", (1, 2, 1)),  # row 7
        ("gym4", (1, 2, 1)),  # row 8
        ("gym1_w", (1, 2, 0)),
        ("gym1_m", (0, 0, 0)),
        ("gym2_w", (0, 1, 0)),
        ("gym2_m", (1, 2, 0)),
        ("gym3_w", (0, 0, 0)),
        ("gym3_m", (1, 1, 0)),
        ("gym4_w", (1, 1, 1)),
        ("gym4_m", (0, 0, 0)),
    ],
)
def test_burdened_not_diagnosed_by_subgroup(
    v3: MetricSet, suffix: str, counts: tuple[int, int, int]
) -> None:
    check(v3, f"symptoms.groups.burdened_not_diagnosed.{suffix}", *counts)


def test_there_are_no_diverse_group_cells() -> None:
    ids = {d.id for d in symptoms.definitions(SPEC)}
    assert not any(i.startswith("symptoms.groups.") and i.endswith("_d") for i in ids)
    assert "symptoms.groups.burdened_not_diagnosed.d" not in ids
    assert "symptoms.phq9.cutoff10.d" not in ids


def test_item9_any_answer(v3: MetricSet) -> None:
    # Item 9 answers 2 0 3 0 1 1 0 0 1 3 0 2; all twelve answered.
    check(v3, "symptoms.phq9_item9.cutoff1", 7, 12, 0)
    check(v3, "symptoms.phq9_item9.cutoff2", 4, 12, 0)


def test_empty_item9_is_missing_for_the_any_answer() -> None:
    responses = responses_for(PEOPLE[:3])
    features = compute_features(responses, SPEC)
    features.loc[1, "phq9_item9"] = pd.NA
    metrics = symptoms.compute(responses, features, SPEC)
    check(metrics, "symptoms.phq9_item9.cutoff1", 1, 2, 1)


@pytest.mark.parametrize(
    ("group", "counts", "high"),
    [
        # Impairment answers: burdened rows 0 1 2 5 6 9 11 are 3 2 1 - 3 3 1.
        ("burdened", (0, 2, 1, 3), (4, 6, 1)),
        # Not burdened rows 3 4 8 10 are 0 2 2 0.
        ("nonburdened", (2, 0, 2, 0), (2, 4, 0)),
    ],
)
def test_impairment_by_burden(
    v3: MetricSet,
    group: str,
    counts: tuple[int, int, int, int],
    high: tuple[int, int, int],
) -> None:
    metric = distribution(v3, f"symptoms.impairment.distribution.{group}")
    assert metric.categories == ("0", "1", "2", "3")
    assert metric.counts == counts
    assert (metric.n, metric.n_missing) == (sum(counts), high[2])
    check(v3, f"symptoms.impairment.cutoff2.{group}", *high)


def test_impairment_leaves_out_respondents_with_undetermined_burden(
    v3: MetricSet,
) -> None:
    # Row 7 (impairment 1, burdened undetermined) is in neither burden group and not
    # counted as missing: 6 + 4 respondents answered, 1 + 0 did not.
    assert distribution(v3, "symptoms.impairment.distribution.burdened").n == 6
    assert distribution(v3, "symptoms.impairment.distribution.nonburdened").n == 4
    assert distribution(v3, "symptoms.impairment.distribution").n == 11
    assert distribution(v3, "symptoms.impairment.distribution").n_missing == 1


def test_impairment_by_burden_group(v3: MetricSet) -> None:
    check(v3, "symptoms.impairment.cutoff2.burdened_diagnosed", 1, 2, 1)  # rows 0 5 11
    check(v3, "symptoms.impairment.cutoff2.burdened_not_diagnosed", 3, 4, 0)


def test_no_answer_to_diagnosis_is_not_diagnosed_in_spec_2026_2() -> None:
    people = [
        Person(12, 2, 3, 3, "W", "Gym1", "Ja"),
        Person(12, 2, 3, 3, "M", "Gym1", "NOANS"),
        Person(12, 2, 3, 1, "M", "Gym1", "Nein"),
        Person(3, 0, 3, 3, "W", "Gym1", "NOANS"),
    ]
    metrics = compute_v3(people)
    check(metrics, "symptoms.groups.burdened_diagnosed", 1, 4, 0)
    check(metrics, "symptoms.groups.burdened_not_diagnosed", 2, 4, 0)
    check(metrics, "symptoms.groups.burdened_not_diagnosed.m", 2, 2, 0)
    check(metrics, "symptoms.combined.burdened.diagnosed", 1, 1, 0)
    # Only the "no" code is in not_diagnosed_no.
    check(metrics, "symptoms.combined.burdened.not_diagnosed_no", 1, 1, 0)
    check(metrics, "symptoms.impairment.cutoff2.burdened_not_diagnosed", 1, 2, 0)


def test_empty_gender_and_level_answers_belong_to_no_subgroup() -> None:
    people = [Person(12, 2, 3, 3, None, None), Person(1, 0, 1, 1, None, None)]
    metrics = compute(people)
    for suffix in CROSSTAB:
        check(metrics, f"symptoms.combined.burdened.{suffix}", 0, 0, 0)
    check(metrics, "symptoms.combined.burdened", 1, 2, 0)


def test_small_subgroups_are_not_suppressed() -> None:
    metrics = compute([Person(12, 2, 3, 3, "D", "Gym2", "Ja")])
    check(metrics, "symptoms.combined.burdened.gym2_d", 1, 1, 0)
    check(metrics, "symptoms.groups.burdened_diagnosed", 1, 1, 0)


def test_no_respondents_in_any_subgroup() -> None:
    metrics = compute([])
    for definition in symptoms.definitions(SPEC):
        metric = metrics[definition.id]
        assert metric.n == 0, definition.id
        assert metric.n_missing == 0, definition.id


# --- registry wiring -----------------------------------------------------------------


def test_definitions_match_computed_ids_and_kinds() -> None:
    metrics = compute(PEOPLE)
    assert {d.id for d in symptoms.definitions(SPEC)} == set(metrics)
    default_registry(SPEC).check(metrics)
    assert all(d.domain == "symptoms" for d in symptoms.definitions(SPEC))
    assert all(d.since == SPEC.version for d in symptoms.definitions(SPEC))


def test_definition_items_are_spec_columns() -> None:
    for definition in symptoms.definitions(SPEC):
        assert definition.items
        for item in definition.items:
            SPEC.question(item)


GENDERS = ("m", "w", "d")  # spec order
LEVELS = ("gym1", "gym2", "gym3", "gym4")
CROSSTAB = (
    *GENDERS,
    *LEVELS,
    *(f"{level}_{gender}" for level in LEVELS for gender in GENDERS),
)
BINARY_SET = (
    "m",
    "w",
    *LEVELS,
    *(f"{level}_{gender}" for level in LEVELS for gender in ("m", "w")),
)
EXISTING_IDS = {
    ("symptoms.phq9.severity", "distribution"),
    ("symptoms.phq9.cutoff10", "proportion"),
    ("symptoms.gad7.severity", "distribution"),
    ("symptoms.gad7.cutoff10", "proportion"),
    ("symptoms.combined.burdened", "proportion"),
    ("symptoms.phq9_item9.distribution", "distribution"),
    ("symptoms.phq9_item9.cutoff2", "proportion"),
    ("symptoms.impairment.distribution", "distribution"),
    ("symptoms.impairment.cutoff2", "proportion"),
}


def v3_ids() -> set[tuple[str, str]]:
    """The ids of ADR 0005 appendix A.1 for this domain, written out independently."""
    ids = set(EXISTING_IDS)
    for scale in ("phq9", "gad7"):
        ids |= {(f"symptoms.{scale}.cutoff10.{s}", "proportion") for s in ("w", "m")}
    ids |= {
        ("symptoms.phq9.cutoff10.depression_diagnosis", "proportion"),
        ("symptoms.gad7.cutoff10.anxiety_diagnosis", "proportion"),
    }
    for sub in (*CROSSTAB, "diagnosed", "not_diagnosed_no"):
        ids.add((f"symptoms.combined.burdened.{sub}", "proportion"))
    for name in ("only_phq9", "only_gad7", "both"):
        ids.add((f"symptoms.combined.{name}", "proportion"))
    for group in ("burdened_diagnosed", "burdened_not_diagnosed"):
        ids.add((f"symptoms.groups.{group}", "proportion"))
    for sub in BINARY_SET:
        ids.add((f"symptoms.groups.burdened_not_diagnosed.{sub}", "proportion"))
    for group in ("burdened", "nonburdened"):
        ids.add((f"symptoms.impairment.distribution.{group}", "distribution"))
        ids.add((f"symptoms.impairment.cutoff2.{group}", "proportion"))
    for group in ("burdened_diagnosed", "burdened_not_diagnosed"):
        ids.add((f"symptoms.impairment.cutoff2.{group}", "proportion"))
    ids.add(("symptoms.phq9_item9.cutoff1", "proportion"))
    return ids


@pytest.mark.parametrize("spec", [SPEC, SPEC_V3], ids=["2026.1", "2026.2"])
def test_expected_ids(spec: QuestionnaireSpec) -> None:
    assert {(d.id, d.kind) for d in symptoms.definitions(spec)} == v3_ids()
    assert len(symptoms.definitions(spec)) == len(v3_ids())


@pytest.mark.parametrize(
    ("version", "fixture"),
    [("2026.1", "synthetic_300.csv"), ("2026.2", "synthetic_2026_2_600.csv")],
)
def test_definitions_equal_computed_ids_on_the_fixtures(
    version: str, fixture: str
) -> None:
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / fixture, "csv", spec)
    metrics = symptoms.compute(responses, compute_features(responses, spec), spec)
    assert set(metrics) == {d.id for d in symptoms.definitions(spec)}
    default_registry(spec).check(metrics)


def test_definition_items_include_the_subgroup_columns() -> None:
    by_id = {d.id: d for d in symptoms.definitions(SPEC)}
    cutoff = by_id["symptoms.phq9.cutoff10.depression_diagnosis"]
    assert cutoff.items == (*PHQ9_ITEMS, "DIAGQ1[DEPR]")
    group = by_id["symptoms.groups.burdened_not_diagnosed.gym1_w"]
    assert set(group.items) == {*PHQ9_ITEMS, *GAD7_ITEMS, "DIAGQ0", "DQSTUFE", "DQSEX"}
    assert len(group.items) == len(set(group.items))
    assert set(by_id["symptoms.groups.burdened_diagnosed"].items) == {
        *PHQ9_ITEMS,
        *GAD7_ITEMS,
        "DIAGQ0",
    }
    assert by_id["symptoms.impairment.cutoff2.nonburdened"].items[0] == "SIPHQ"
    assert set(by_id["symptoms.phq9_item9.cutoff1"].items) == {PHQ9_ITEMS[8]}


def test_item9_definition_depends_on_the_ninth_phq9_item() -> None:
    by_id = {d.id: d for d in symptoms.definitions(SPEC)}
    assert by_id[ITEM9_DISTRIBUTION_ID].items == (PHQ9_ITEMS[8],)


# --- legacy parity ------------------------------------------------------------------

#: Legacy band codes that differ from the feature categories.
LEGACY_BAND = {"mod_severe": "moderately_severe"}


def _read(dataset: str) -> pd.DataFrame:
    return read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = _read(dataset)
    metrics = compute_metrics(responses, compute_features(responses, SPEC), SPEC)
    expected = load_expected(dataset)
    checked: set[str] = set()

    def check(key: str, new: float | None) -> None:
        assert_parity(dataset, key, new)
        checked.add(key)

    def check_cut(prefix: str, metric: Proportion) -> None:
        check(f"{prefix}.n", metric.k)
        check(f"{prefix}.pct", metric.share)

    def check_distribution(
        prefix: str, metric: Distribution, names: dict[str, str] | None = None
    ) -> None:
        assert metric.shares is not None
        for category, count, share in zip(
            metric.categories, metric.counts, metric.shares, strict=True
        ):
            name = (names or {}).get(category, category)
            check(f"{prefix}.count.{name}", count)
            check(f"{prefix}.pct.{name}", share)

    for scale, severity_id, cut_id in (
        ("phq9", PHQ9_SEVERITY_ID, PHQ9_CUTOFF_ID),
        ("gad7", GAD7_SEVERITY_ID, GAD7_CUTOFF_ID),
    ):
        legacy = {new: old for old, new in LEGACY_BAND.items()}
        severity = distribution(metrics, severity_id)
        check_cut(f"symptoms.{scale}.top", proportion(metrics, cut_id))
        check_distribution(f"symptoms.{scale}.sev", severity, legacy)

    check_cut("symptoms.combined.top", proportion(metrics, COMBINED_ID))

    for name, distribution_id, elevated_id, letter in (
        ("suicidal", ITEM9_DISTRIBUTION_ID, ITEM9_ELEVATED_ID, "S"),
        ("impairment", IMPAIRMENT_DISTRIBUTION_ID, IMPAIRMENT_ELEVATED_ID, "I"),
    ):
        check_cut(f"symptoms.{name}.top", proportion(metrics, elevated_id))
        check_distribution(
            f"symptoms.{name}.dist",
            distribution(metrics, distribution_id),
            {str(v): f"{letter}{v}" for v in range(4)},
        )

    # The legacy keys `symptoms.<scale>.sev.diagcount.*` are no longer compared: the
    # severity-by-diagnosis ids were removed (roadmap R81).
    assert checked == {
        key for key in expected.under("symptoms") if ".sev.diagcount." not in key
    }


# --- prototype baseline (questionnaire 2026.2) -------------------------------------

PROTOTYPE = "synthetic_2026_2_600"
#: Ids without a prototype number (populations the prototype does not compute).
NOT_IN_PROTOTYPE = {
    "symptoms.combined.only_phq9",
    "symptoms.combined.only_gad7",
    "symptoms.groups.burdened_not_diagnosed.gym1",
    "symptoms.groups.burdened_not_diagnosed.gym2",
    "symptoms.groups.burdened_not_diagnosed.gym3",
    "symptoms.groups.burdened_not_diagnosed.gym4",
    "symptoms.impairment.cutoff2.burdened_diagnosed",
    "symptoms.impairment.cutoff2.burdened_not_diagnosed",
}
#: Prototype keys for populations without an id (ADR 0005 appendix A.1): the cut-offs of
#: the "diverse" group.
PROTOTYPE_ONLY = {"symptoms.phq9.cutoff10.d", "symptoms.gad7.cutoff10.d"}


def test_prototype_parity() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_V3)
    metrics = symptoms.compute(responses, compute_features(responses, SPEC_V3), SPEC_V3)
    expected = load_expected(PROTOTYPE)
    checked: set[str] = set()

    def check_key(key: str, value: float | None) -> None:
        assert_parity(PROTOTYPE, key, value)
        checked.add(key)

    compared = set()
    for metric_id, metric in metrics.items():
        if metric_id in NOT_IN_PROTOTYPE:
            continue
        compared.add(metric_id)
        check_key(f"{metric_id}.n", metric.n)
        if isinstance(metric, Proportion):
            check_key(f"{metric_id}.k", metric.k)
            check_key(f"{metric_id}.pct", metric.share)
        else:
            assert isinstance(metric, Distribution)
            assert metric.shares is not None
            for category, count, share in zip(
                metric.categories, metric.counts, metric.shares, strict=True
            ):
                check_key(f"{metric_id}.count.{category}", count)
                check_key(f"{metric_id}.pct.{category}", share)
    assert compared | NOT_IN_PROTOTYPE == set(metrics)
    unchecked = {key for key in expected.under("symptoms") if key not in checked}
    assert {key.rsplit(".", 1)[0] for key in unchecked} == PROTOTYPE_ONLY


def test_prototype_n_is_the_whole_group_here() -> None:
    """No empty answers in the 600 fixture: n of the groups equals the group size."""
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_V3)
    metrics = symptoms.compute(responses, compute_features(responses, SPEC_V3), SPEC_V3)
    assert all(metric.n_missing == 0 for metric in metrics.values())
