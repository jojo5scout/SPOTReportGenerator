"""Association metrics (R18): hand-made cases, wiring and legacy parity."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import SYMPTOM_CATEGORIES, compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Distribution,
    MetricSet,
    association,
    compute_metrics,
    default_registry,
)
from spot_report.metrics.association import (
    CATEGORY_ID,
    STATUS_CATEGORIES,
    category_id,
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
V3_FIXTURE = "synthetic_2026_2_600.csv"
STRING = pd.StringDtype(na_value=pd.NA)
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
YES = SPEC.yes_code("DIAGQ0")
NO = SPEC.no_code("DIAGQ0")
YES_V3 = SPEC_V3.yes_code("DIAGQ0")
NO_V3 = SPEC_V3.no_code("DIAGQ0")
NO_ANSWER = SPEC_V3.no_answer_code("DIAGQ0")
assert NO_ANSWER is not None


@dataclass(frozen=True)
class Person:
    """One respondent; a score of ``None`` means one empty item of that scale."""

    phq9: int | None
    gad7: int | None
    diagnosis: str | None  # the DIAGQ0 code, or None for an empty answer
    treated: bool = False
    #: A ticked "none" treatment option does not make a treatment.
    no_treatment_ticked: bool = False
    #: A filled "other" treatment text is a treatment (ADR 0004).
    other_treatment: bool = False


def spread(total: int, count: int) -> list[int | None]:
    """Item values 0-3 with the given sum, filled from the first item."""
    items: list[int | None] = []
    for _ in range(count):
        items.append(min(3, total))
        total -= items[-1] or 0
    assert total == 0
    return items


def _items(score: int | None, count: int) -> list[int | None]:
    return [None, *spread(0, count - 1)] if score is None else spread(score, count)


def responses_for(
    people: Sequence[Person],
    spec: QuestionnaireSpec = SPEC,
    fixture: str = "synthetic_300.xlsx",
) -> pd.DataFrame:
    """Complete responses (first rows of a fixture) with the used columns replaced."""
    base = read_responses(FIXTURE_DIR / fixture, fixture.rsplit(".", 1)[1], spec)
    responses = base.head(len(people)).reset_index(drop=True)
    for scale, getter in (("PHQ9", "phq9"), ("GAD7", "gad7")):
        items = spec.scale(scale).columns
        rows = [_items(getattr(p, getter), len(items)) for p in people]
        for position, code in enumerate(items):
            responses[code] = pd.Series(
                [row[position] for row in rows], dtype=pd.Int64Dtype()
            )
    responses["DIAGQ0"] = pd.Series([p.diagnosis for p in people], dtype=STRING)
    options = spec.multi_select_options("DIAGQ3")
    none_option = next(q.code for q in options if q.none_option)
    treatment = next(q.code for q in options if not q.none_option)
    for question in options:
        code = question.code
        responses[code] = pd.Series(
            [
                "Y"
                if (code == treatment and p.treated)
                or (code == none_option and p.no_treatment_ticked)
                else None
                for p in people
            ],
            dtype=STRING,
        )
    other = spec.other_text("DIAGQ3")
    assert other is not None
    responses[other.code] = pd.Series(
        ["x" if p.other_treatment else None for p in people], dtype=STRING
    )
    return responses


def compute(people: Sequence[Person]) -> MetricSet:
    responses = responses_for(people)
    return association.compute(responses, compute_features(responses, SPEC), SPEC)


def compute_v3(people: Sequence[Person]) -> MetricSet:
    responses = responses_for(people, SPEC_V3, V3_FIXTURE)
    return association.compute(responses, compute_features(responses, SPEC_V3), SPEC_V3)


def distribution(metrics: MetricSet, metric_id: str) -> Distribution:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution)
    return metric


# Fourteen respondents, by hand. Category and status in the comment.
PEOPLE = [
    # severe: PHQ-9 or GAD-7 at or above 10
    Person(12, 2, YES, treated=True),  # severe, diagnosed_treated
    Person(2, 10, YES),  # severe, diagnosed_untreated
    Person(None, 15, YES, treated=True),  # severe (PHQ-9 missing), treated
    Person(20, 20, NO),  # severe, not_diagnosed
    Person(10, 0, NO),  # severe at the cut-off, not_diagnosed
    # medium: both present, none at 10, one at 5-9
    Person(7, 1, NO),  # medium, not_diagnosed
    Person(4, 5, YES, no_treatment_ticked=True),  # medium, untreated
    Person(9, 9, YES, treated=True),  # medium, diagnosed_treated
    Person(5, 0, NO),  # medium at the lower bound, not_diagnosed
    # mildnone: both present and below 5
    Person(0, 4, NO, treated=True),  # mildnone, not_diagnosed (treatment
    # does not matter without a diagnosis)
    Person(4, 4, None),  # mildnone, DIAGQ0 empty
    # undetermined: a present score below 10 and a missing one, or both missing
    Person(3, None, NO),
    Person(7, None, YES, treated=True),
    Person(None, None, NO),
]


def counts(metrics: MetricSet, metric_id: str) -> tuple[int, ...]:
    return distribution(metrics, metric_id).counts


# --- hand-made cases ---------------------------------------------------------------


def test_symptom_category_distribution_and_undetermined_respondents() -> None:
    metric = distribution(compute(PEOPLE), CATEGORY_ID)
    assert metric.categories == ("mildnone", "medium", "severe")
    assert metric.categories == SYMPTOM_CATEGORIES
    assert metric.counts == (2, 4, 5)
    # Three respondents cannot be assigned: a score below 10 and a missing score.
    assert (metric.n, metric.n_missing) == (11, 3)


def test_status_distributions_of_all_respondents() -> None:
    metrics = compute(PEOPLE)
    assert distribution(metrics, category_id("severe")).categories == STATUS_CATEGORIES
    assert counts(metrics, category_id("severe")) == (2, 1, 2)
    assert counts(metrics, category_id("medium")) == (1, 1, 2)
    # Mildnone: one not diagnosed; the respondent with an empty DIAGQ0 is n_missing.
    mildnone = distribution(metrics, category_id("mildnone"))
    assert (mildnone.counts, mildnone.n_missing) == ((0, 0, 1), 1)
    assert (mildnone.n, mildnone.n_missing) == (1, 1)


@pytest.mark.parametrize(
    ("phq9", "gad7", "expected"),
    [
        (10, 0, "severe"),
        (9, 9, "medium"),
        (4, 4, "mildnone"),
        (5, 4, "medium"),
        (4, 5, "medium"),
        (12, None, "severe"),  # the present score decides
        (None, 10, "severe"),
        (9, None, None),  # the missing score could be 10 or more
        (None, 3, None),
        (None, None, None),
    ],
)
def test_category_rule_for_every_missing_value_case(
    phq9: int | None, gad7: int | None, expected: str | None
) -> None:
    metrics = compute([Person(phq9, gad7, NO)])
    overall = distribution(metrics, CATEGORY_ID)
    if expected is None:
        assert (overall.n, overall.n_missing) == (0, 1)
        assert all(
            sum(counts(metrics, category_id(c))) == 0 for c in overall.categories
        )
    else:
        assert (overall.n, overall.n_missing) == (1, 0)
        assert overall.counts[overall.categories.index(expected)] == 1
        assert counts(metrics, category_id(expected)) == (0, 0, 1)


def test_severe_is_the_burdened_feature() -> None:
    features = compute_features(responses_for(PEOPLE), SPEC)
    category, burdened = features["symptom_category"], features["burdened"]
    known = burdened.notna()
    assert (category[known].eq("severe") == burdened[known].astype(bool)).all()
    assert category[~known].isna().all()


def test_none_treatment_option_is_not_a_treatment() -> None:
    metrics = compute([Person(6, 0, YES, no_treatment_ticked=True)])
    assert counts(metrics, category_id("medium")) == (0, 1, 0)


def test_filled_other_treatment_is_a_treatment() -> None:
    metrics = compute([Person(6, 0, YES, other_treatment=True)])
    assert counts(metrics, category_id("medium")) == (1, 0, 0)


def test_treatment_without_diagnosis_does_not_count() -> None:
    metrics = compute([Person(6, 0, NO, treated=True)])
    assert counts(metrics, category_id("medium")) == (0, 0, 1)


def test_empty_diagnosis_is_left_out_of_the_status_partition() -> None:
    people = [Person(14, 0, None, treated=True), Person(14, 0, YES)]
    metric = distribution(compute(people), category_id("severe"))
    assert metric.counts == (0, 1, 0)
    assert (metric.n, metric.n_missing) == (1, 1)


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute([Person(14, 0, YES, treated=True)])
    assert counts(metrics, category_id("severe")) == (1, 0, 0)


def test_no_respondents() -> None:
    metrics = compute([])
    assert distribution(metrics, CATEGORY_ID) == Distribution(
        SYMPTOM_CATEGORIES, (0, 0, 0), 0
    )
    assert distribution(metrics, category_id("severe")).n == 0


# --- registry wiring -----------------------------------------------------------------


def test_definitions_match_computed_ids_and_kinds() -> None:
    metrics = compute(PEOPLE)
    assert {d.id for d in association.definitions(SPEC)} == set(metrics)
    default_registry(SPEC).check(metrics)
    assert all(d.domain == "association" for d in association.definitions(SPEC))
    assert all(d.kind == "distribution" for d in association.definitions(SPEC))
    assert all(d.since == SPEC.version for d in association.definitions(SPEC))


def test_definition_items_are_spec_columns() -> None:
    for definition in association.definitions(SPEC):
        assert definition.items
        for item in definition.items:
            SPEC.question(item)


def test_expected_ids() -> None:
    expected = {"association.symptoms.category"}
    for category in ("mildnone", "medium", "severe"):
        expected.add(f"association.{category}.diagnosis_status")
    assert {d.id for d in association.definitions(SPEC)} == expected


def test_domain_is_part_of_compute_metrics() -> None:
    responses = responses_for(PEOPLE)
    metrics = compute_metrics(responses, compute_features(responses, SPEC), SPEC)
    assert CATEGORY_ID in metrics


# --- legacy parity ------------------------------------------------------------------

#: Legacy names of the symptom categories (ADR 0004 renamed ``moderate``).
LEGACY_CATEGORY = {"mildnone": "mildnone", "medium": "moderate", "severe": "severe"}

#: Legacy status columns as sums of the new status categories.
LEGACY_STATUS = {
    "known_diag": ("diagnosed_treated", "diagnosed_untreated"),
    "treated": ("diagnosed_treated",),
    "unknown_diag": ("not_diagnosed",),
}


def _legacy_count(metric: Distribution, status: str) -> int:
    return sum(
        count
        for name, count in zip(metric.categories, metric.counts, strict=True)
        if name in LEGACY_STATUS[status]
    )


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)
    metrics = compute_metrics(responses, compute_features(responses, SPEC), SPEC)
    expected = load_expected(dataset)
    checked: set[str] = set()

    def check(key: str, new: int) -> None:
        assert_parity(dataset, key, new)
        checked.add(key)

    def check_table(prefix: str, category: str, metric: Distribution) -> None:
        for status in LEGACY_STATUS:
            check(
                f"{prefix}.{LEGACY_CATEGORY[category]}.{status}",
                _legacy_count(metric, status),
            )

    for category in SYMPTOM_CATEGORIES:
        overall = distribution(metrics, category_id(category))
        check_table("assoc.table_all", category, overall)

    severe = distribution(metrics, category_id("severe"))
    medium = distribution(metrics, category_id("medium"))
    check("assoc.overlap.symp_and_diag_n", _legacy_count(severe, "known_diag"))
    check("assoc.overlap.symp_diag_treated_n", _legacy_count(severe, "treated"))
    check("assoc.overlap.symp_no_diag_n", _legacy_count(severe, "unknown_diag"))
    check("assoc.overlap.moderate_no_diag_n", _legacy_count(medium, "unknown_diag"))

    # The legacy per-level tables (`assoc.by_level.*`) are no longer compared: the
    # per-level ids were removed (roadmap R81).
    assert checked == {
        key for key in expected.under("assoc") if not key.startswith("assoc.by_level.")
    }


# --- report v3: category no_answer (2026.2, ADR 0005 §3.9) ----------------------------

STATUS_V3 = (
    "diagnosed_treated",
    "diagnosed_untreated",
    "not_diagnosed",
    "no_answer",
)

# Hand-made respondents of 2026.2: category and status in the comment.
PEOPLE_V3 = [
    Person(12, 2, YES_V3, treated=True),  # severe, diagnosed_treated
    Person(2, 10, YES_V3),  # severe, diagnosed_untreated
    Person(20, 20, NO_V3),  # severe, not_diagnosed
    Person(10, 0, NO_ANSWER),  # severe, no_answer
    Person(15, 15, NO_ANSWER, treated=True),  # severe, no_answer (treatment ignored)
    Person(14, 0, None),  # severe, DIAGQ0 empty: n_missing
    Person(7, 1, NO_V3),  # medium, not_diagnosed
    Person(4, 5, NO_ANSWER),  # medium, no_answer
    Person(9, 9, YES_V3, no_treatment_ticked=True),  # medium, diagnosed_untreated
    Person(0, 4, NO_ANSWER),  # mildnone, no_answer
    Person(3, 3, YES_V3, other_treatment=True),  # mildnone, diagnosed_treated
    Person(3, None, NO_ANSWER),  # undetermined category: in no group
]


def test_status_categories_follow_the_spec() -> None:
    assert association.status_categories(SPEC) == STATUS_CATEGORIES
    assert association.status_categories(SPEC) == (
        "diagnosed_treated",
        "diagnosed_untreated",
        "not_diagnosed",
    )
    assert association.status_categories(SPEC_V3) == STATUS_V3


def test_no_answer_is_the_fourth_category_and_a_partition() -> None:
    metrics = compute_v3(PEOPLE_V3)
    severe = distribution(metrics, category_id("severe"))
    assert severe.categories == STATUS_V3
    assert severe.counts == (1, 1, 1, 2)
    # The respondent with an empty DIAGQ0 is n_missing, not a category.
    assert (severe.n, severe.n_missing) == (5, 1)
    assert severe.n == sum(severe.counts)
    medium = distribution(metrics, category_id("medium"))
    assert medium.counts == (0, 1, 1, 1)
    assert (medium.n, medium.n_missing) == (3, 0)
    mildnone = distribution(metrics, category_id("mildnone"))
    assert mildnone.counts == (1, 0, 0, 1)
    assert (mildnone.n, mildnone.n_missing) == (2, 0)


def test_symptom_category_is_unchanged_in_v3() -> None:
    metric = distribution(compute_v3(PEOPLE_V3), CATEGORY_ID)
    assert metric.categories == ("mildnone", "medium", "severe")
    assert metric.counts == (2, 3, 6)
    assert (metric.n, metric.n_missing) == (11, 1)


def test_not_diagnosed_is_the_no_code_only() -> None:
    metrics = compute_v3([Person(14, 0, NO_V3), Person(14, 0, NO_ANSWER)])
    assert counts(metrics, category_id("severe")) == (0, 0, 1, 1)


def test_no_answer_does_not_depend_on_treatment() -> None:
    metrics = compute_v3([Person(14, 0, NO_ANSWER, treated=True)])
    assert counts(metrics, category_id("severe")) == (0, 0, 0, 1)


def test_empty_diagnosis_stays_n_missing_in_v3() -> None:
    metric = distribution(
        compute_v3([Person(14, 0, None), Person(14, 0, NO_ANSWER)]),
        category_id("severe"),
    )
    assert metric.counts == (0, 0, 0, 1)
    assert (metric.n, metric.n_missing) == (1, 1)


def test_no_respondents_in_v3_keeps_four_categories() -> None:
    metric = distribution(compute_v3([]), category_id("severe"))
    assert metric.categories == STATUS_V3
    assert metric.counts == (0, 0, 0, 0)


def test_2026_1_keeps_three_categories() -> None:
    metrics = compute(PEOPLE)
    for name in SYMPTOM_CATEGORIES:
        assert distribution(metrics, category_id(name)).categories == STATUS_CATEGORIES


@pytest.mark.parametrize(
    ("spec", "fixture"),
    [(SPEC, "synthetic_300.csv"), (SPEC_V3, V3_FIXTURE)],
)
def test_definitions_equal_computed_ids_on_the_fixtures(
    spec: QuestionnaireSpec, fixture: str
) -> None:
    responses = read_responses(FIXTURE_DIR / fixture, "csv", spec)
    features = compute_features(responses, spec)
    metrics = association.compute(responses, features, spec)
    definitions = association.definitions(spec)
    assert {d.id for d in definitions} == set(metrics)
    default_registry(spec).check(metrics)
    for definition in definitions:
        for item in definition.items:
            spec.question(item)
    expected = {"association.symptoms.category"}
    expected |= {f"association.{c}.diagnosis_status" for c in SYMPTOM_CATEGORIES}
    assert {d.id for d in definitions} == expected


def test_v3_definitions_list_the_treatment_options_without_the_none_option() -> None:
    definition = next(
        d for d in association.definitions(SPEC_V3) if d.id == category_id("severe")
    )
    assert "DIAGQ0" in definition.items
    options = {q.code: q.none_option for q in SPEC_V3.multi_select_options("DIAGQ3")}
    assert sum(options.values()) == 1
    for code, none_option in options.items():
        assert (code in definition.items) is (not none_option)


def test_fixture_with_no_answer_cells_has_a_fourth_category() -> None:
    responses = read_responses(FIXTURE_DIR / V3_FIXTURE, "csv", SPEC_V3)
    metrics = association.compute(
        responses, compute_features(responses, SPEC_V3), SPEC_V3
    )
    no_answer = sum(
        distribution(metrics, category_id(c)).counts[3] for c in SYMPTOM_CATEGORIES
    )
    assert no_answer == (
        responses["DIAGQ0"] == NO_ANSWER
    ).sum() - _undetermined_refusals(responses)


def _undetermined_refusals(responses: pd.DataFrame) -> int:
    features = compute_features(responses, SPEC_V3)
    refused = responses["DIAGQ0"] == NO_ANSWER
    return int((refused & features["symptom_category"].isna()).sum())


# --- prototype parity (R58 baseline, questionnaire 2026.2) ----------------------------

PROTOTYPE = "synthetic_2026_2_600"


def test_prototype_baseline_is_registered() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)


def test_prototype_parity() -> None:
    """Every association number of the prototype matches (no deviation recorded).

    ``diagnosed_untreated`` is the prototype's diagnosed minus treated; the prototype's
    ``n`` is the size of the category, here equal to the metric's ``n`` because the
    fixture has no empty ``DIAGQ0``.
    """
    responses = read_responses(FIXTURE_DIR / V3_FIXTURE, "csv", SPEC_V3)
    metrics = compute_metrics(responses, compute_features(responses, SPEC_V3), SPEC_V3)
    expected = load_expected(PROTOTYPE)
    keys = set(expected.under("association"))
    checked: set[str] = set()
    for key in sorted(keys):
        parts = key.split(".")
        metric_id = ".".join(parts[:3])
        metric = distribution(metrics, metric_id)
        if parts[3] == "n":
            value = metric.n
        else:
            index = metric.categories.index(parts[4])
            if parts[3] == "count":
                value = metric.counts[index]
            else:
                assert parts[3] == "pct"
                assert metric.shares is not None
                value = metric.shares[index]
        if metric_id == CATEGORY_ID:
            assert metric.n_missing == 0
        assert_parity(PROTOTYPE, key, value)
        checked.add(key)
    assert checked == keys
    assert any(".no_answer" in key for key in checked)
