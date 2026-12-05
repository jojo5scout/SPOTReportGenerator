"""Demography metrics (R14, R59): hand-made cases, wiring, legacy/prototype parity."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import BURDEN_GROUP_DTYPE, compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Count,
    Distribution,
    MetricError,
    MetricSet,
    Proportion,
    Summary,
    compute_metrics,
    default_registry,
    demography,
)
from spot_report.metrics import compute as compute_module
from spot_report.metrics.demography import (
    AGE_ID,
    FEMALE_ID,
    GENDER_ID,
    LANGUAGE_ID,
    LEVEL_GENDER_ID,
    LEVEL_ID,
    RESPONDENTS_ID,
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
STRING = pd.StringDtype(na_value=pd.NA)
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"


def frame(
    sex: list[object],
    level: list[object],
    age: list[object] | None = None,
    language: list[object] | None = None,
) -> pd.DataFrame:
    """Demographic columns only, with the reader's dtypes; age and language empty."""
    count = len(sex)
    return pd.DataFrame(
        {
            "DQSEX": pd.Series(sex, dtype=STRING),
            "DQSTUFE": pd.Series(level, dtype=STRING),
            "DQAGE": pd.Series(age or [None] * count, dtype="Int64"),
            "startlanguage": pd.Series(language or [None] * count, dtype=STRING),
        }
    )


def features_for(groups: list[str | None]) -> pd.DataFrame:
    """A feature table with only ``burden_group`` (what the female share needs)."""
    return pd.DataFrame(
        {"burden_group": pd.Series(groups, dtype=BURDEN_GROUP_DTYPE)},
        index=pd.RangeIndex(len(groups)),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame | None = None,
    spec: QuestionnaireSpec = SPEC,
) -> MetricSet:
    if features is None:
        features = features_for([None] * len(responses))
    return demography.compute(responses, features, spec)


def distribution(metrics: MetricSet, metric_id: str) -> Distribution:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution)
    return metric


def respondents(metrics: MetricSet) -> Count:
    metric = metrics[RESPONDENTS_ID]
    assert isinstance(metric, Count)
    return metric


# --- hand-made cases ---------------------------------------------------------------


def test_respondents_are_the_response_rows() -> None:
    """Every row counts, also one with every demographic question empty (ADR 0004)."""
    metrics = compute(frame(["M", None, "W"], [None, None, "Gym1"]))
    assert respondents(metrics) == Count(3, 0)
    gender = distribution(metrics, GENDER_ID)
    assert gender.n + gender.n_missing == respondents(metrics).n


def test_counts_in_spec_order_by_hand() -> None:
    responses = frame(
        sex=["W", "M", "W", "W", "D", "M"],
        level=["Gym1", "Gym4", "Gym1", "Gym2", "Gym2", "Gym2"],
    )
    metrics = compute(responses)

    gender = distribution(metrics, GENDER_ID)
    assert gender.categories == ("M", "W", "D")
    assert gender.counts == (2, 3, 1)
    assert (gender.n, gender.n_missing) == (6, 0)
    assert gender.shares == (2 / 6, 3 / 6, 1 / 6)

    level = distribution(metrics, LEVEL_ID)
    assert level.categories == ("Gym1", "Gym2", "Gym3", "Gym4")
    assert level.counts == (2, 3, 0, 1)


def test_empty_answers_are_left_out_of_the_denominator() -> None:
    """D12: an empty answer is not shown; the share is of the answered respondents."""
    responses = frame(
        sex=["M", None, "W", "W"],
        level=[None, None, "Gym3", "Gym3"],
    )
    metrics = compute(responses)

    gender = distribution(metrics, GENDER_ID)
    assert gender.counts == (1, 2, 0)
    assert (gender.n, gender.n_missing) == (3, 1)
    # The legacy program would divide by 4 (all respondents); D12 divides by 3.
    assert gender.shares == (1 / 3, 2 / 3, 0.0)

    level = distribution(metrics, LEVEL_ID)
    assert level.counts == (0, 0, 2, 0)
    assert (level.n, level.n_missing) == (2, 2)


def test_every_question_unanswered() -> None:
    metrics = compute(frame([None, None], [None, None]))
    for metric_id in (GENDER_ID, LEVEL_ID):
        metric = distribution(metrics, metric_id)
        assert (metric.n, metric.n_missing, metric.shares) == (0, 2, None)


def test_no_respondents() -> None:
    metrics = compute(frame([], []))
    assert respondents(metrics) == Count(0, 0)
    assert distribution(metrics, GENDER_ID).counts == (0, 0, 0)
    assert distribution(metrics, GENDER_ID).n_missing == 0


def test_small_groups_are_not_suppressed() -> None:
    gender = distribution(compute(frame(["D"], ["Gym1"])), GENDER_ID)
    assert gender.counts == (0, 0, 1)


# --- age, level x gender, language, female share ------------------------------------


def summary(metrics: MetricSet, metric_id: str) -> Summary:
    metric = metrics[metric_id]
    assert isinstance(metric, Summary)
    return metric


def proportion(metrics: MetricSet, metric_id: str) -> Proportion:
    metric = metrics[metric_id]
    assert isinstance(metric, Proportion)
    return metric


def test_age_summary_by_hand() -> None:
    # Ages 14, 15, 15, 17 (one empty): mean 61/4, SD from the sum of squares 4.75 / 3.
    responses = frame(["M"] * 5, ["Gym1"] * 5, age=[14, 15, None, 15, 17])
    age = summary(compute(responses), AGE_ID)
    assert (age.n, age.n_missing) == (4, 1)
    assert age.mean == 15.25
    assert age.sd == pytest.approx((4.75 / 3) ** 0.5)
    assert (age.min, age.q1, age.median, age.q3, age.max) == (14, 14.75, 15, 15.5, 17)


def test_age_summary_without_any_age() -> None:
    age = summary(compute(frame(["M", "W"], ["Gym1", "Gym2"])), AGE_ID)
    assert (age.n, age.n_missing, age.mean) == (0, 2, None)


def test_level_gender_by_hand() -> None:
    responses = frame(
        sex=["M", "W", "W", "D", "M", None, "W"],
        level=["Gym1", "Gym1", "Gym1", "Gym4", "Gym1", "Gym2", None],
    )
    metric = distribution(compute(responses), LEVEL_GENDER_ID)
    # Levels outer, genders inner, both in spec order.
    assert metric.categories == tuple(
        f"Gym{level}_{gender}" for level in range(1, 5) for gender in "MWD"
    )
    assert dict(zip(metric.categories, metric.counts, strict=True)) == {
        "Gym1_M": 2,
        "Gym1_W": 2,
        "Gym1_D": 0,
        "Gym2_M": 0,
        "Gym2_W": 0,
        "Gym2_D": 0,
        "Gym3_M": 0,
        "Gym3_W": 0,
        "Gym3_D": 0,
        "Gym4_M": 0,
        "Gym4_W": 0,
        "Gym4_D": 1,
    }
    # An empty gender (Gym2) and an empty level (W) are both n_missing.
    assert (metric.n, metric.n_missing) == (5, 2)
    assert metric.shares is not None
    assert metric.shares[0] == 2 / 5


def test_language_by_hand() -> None:
    responses = frame(
        ["M", "W", "W", "D"],
        ["Gym1"] * 4,
        language=["de", "en", "de", None],
    )
    metric = distribution(compute(responses, spec=SPEC_V3), LANGUAGE_ID)
    assert metric.categories == ("de", "en")
    assert metric.counts == (2, 1)
    assert (metric.n, metric.n_missing) == (3, 1)


def test_female_share_of_the_group_by_hand() -> None:
    responses = frame(
        sex=["W", "M", "W", None, "D", "W", "W"],
        level=["Gym1"] * 7,
    )
    features = features_for(
        [
            "burdened_not_diagnosed",  # W: counts
            "burdened_not_diagnosed",  # M
            "burdened_diagnosed",  # W, but another group
            "burdened_not_diagnosed",  # gender empty: n_missing of the group
            "burdened_not_diagnosed",  # D
            None,  # group undeterminable: not part of any group, not missing
            "nonburdened",  # W, not burdened
        ]
    )
    for spec in (SPEC, SPEC_V3):
        female = proportion(compute(responses, features, spec), FEMALE_ID)
        assert (female.k, female.n, female.n_missing) == (1, 3, 1)
        assert female.share == 1 / 3


def test_female_share_of_an_empty_group() -> None:
    responses = frame(["W", "W"], ["Gym1", "Gym1"])
    features = features_for(["burdened_diagnosed", "nonburdened"])
    female = proportion(compute(responses, features), FEMALE_ID)
    assert (female.k, female.n, female.n_missing, female.share) == (0, 0, 0, None)


def test_female_share_follows_the_features_of_real_answers() -> None:
    """With the real features: burden from the PHQ-9 and GAD-7 sums, DIAGQ0."""
    responses = read_responses(FIXTURE_DIR / "synthetic_300.csv", "csv", SPEC).head(4)
    responses = responses.reset_index(drop=True)
    columns = [*SPEC.scale("PHQ9").columns, *SPEC.scale("GAD7").columns]
    high = [True, True, True, False]
    responses["DQSEX"] = pd.Series(["W", "M", "W", "W"], dtype=STRING)
    responses["DIAGQ0"] = pd.Series(["Nein", "Nein", "Ja", "Nein"], dtype=STRING)
    for column in columns:
        responses[column] = pd.Series(
            [2 if flag else 0 for flag in high], dtype="Int64"
        )
    features = compute_features(responses, SPEC)
    # Burdened and not diagnosed: the first two; one of them is female.
    female = proportion(compute(responses, features), FEMALE_ID)
    assert (female.k, female.n, female.n_missing) == (1, 2, 0)


# --- registry wiring -----------------------------------------------------------------


def test_definitions_per_spec() -> None:
    v1 = {d.id for d in demography.definitions(SPEC)}
    v3 = {d.id for d in demography.definitions(SPEC_V3)}
    # The language column exists only in 2026.2 (ADR 0005 §3.6).
    assert SPEC.language is None
    assert LANGUAGE_ID not in v1
    assert v3 - v1 == {LANGUAGE_ID}
    assert {
        RESPONDENTS_ID,
        GENDER_ID,
        LEVEL_ID,
        AGE_ID,
        LEVEL_GENDER_ID,
        FEMALE_ID,
    } <= v1


def test_definitions_match_computed_ids_and_kinds() -> None:
    responses = frame(["M"], ["Gym1"], age=[15], language=["de"])
    for spec in (SPEC, SPEC_V3):
        metrics = compute(responses, spec=spec)
        assert {d.id for d in demography.definitions(spec)} == set(metrics)
        default_registry(spec).check(metrics)
        assert all(d.domain == "demography" for d in demography.definitions(spec))
    assert all(d.since == "2026.1" for d in demography.definitions(SPEC))
    since = {d.id: d.since for d in demography.definitions(SPEC_V3)}
    assert since[LANGUAGE_ID] == "2026.2"


@pytest.mark.parametrize(
    ("dataset", "spec", "suffix"),
    [
        ("synthetic_300", SPEC, "xlsx"),
        ("synthetic_2026_2_600", SPEC_V3, "csv"),
    ],
)
def test_definitions_match_computed_ids_on_fixtures(
    dataset: str, spec: QuestionnaireSpec, suffix: str
) -> None:
    responses = read_responses(FIXTURE_DIR / f"{dataset}.{suffix}", suffix, spec)
    metrics = compute(responses, compute_features(responses, spec), spec)
    assert {d.id for d in demography.definitions(spec)} == set(metrics)
    default_registry(spec).check(metrics)


def test_definition_items_are_spec_columns() -> None:
    for spec in (SPEC, SPEC_V3):
        for definition in demography.definitions(spec):
            for item in definition.items:
                assert item in spec.known_columns


def test_compute_metrics_merges_the_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only this domain, so that the hand-made frame needs no other columns.
    monkeypatch.setattr(compute_module, "DOMAINS", (demography,))
    responses = frame(["M", "W"], ["Gym1", "Gym2"])
    features = features_for([None, None])
    assert compute_metrics(responses, features, SPEC) == compute(responses, features)


# --- legacy parity ------------------------------------------------------------------


def _read(dataset: str) -> pd.DataFrame:
    return read_responses(FIXTURE_DIR / f"{dataset}.xlsx", "xlsx", SPEC)


@pytest.mark.parametrize("dataset", expected_datasets())
def test_legacy_parity(dataset: str) -> None:
    responses = _read(dataset)
    features = compute_features(responses, SPEC)
    metrics = compute_metrics(responses, features, SPEC)
    expected = load_expected(dataset)
    checked = set()

    # `demography.all` is the number of respondents.
    assert_parity(dataset, "demography.all", respondents(metrics).n)
    checked.add("demography.all")

    for prefix, metric_id in (("gender", GENDER_ID), ("level", LEVEL_ID)):
        metric = distribution(metrics, metric_id)
        assert metric.shares is not None
        for category, count, share in zip(
            metric.categories, metric.counts, metric.shares, strict=True
        ):
            for kind, new in (("count", count), ("pct", share)):
                key = f"demography.{prefix}.{kind}.{category}"
                assert_parity(dataset, key, new)
                checked.add(key)

    # The legacy age chart keys (`demography.age_chart.*`) are no longer compared: the
    # age distribution was removed (roadmap R81).
    assert checked == {
        key
        for key in expected.under("demography")
        if not key.startswith("demography.age_chart.")
    } | {"demography.all"}


def test_duplicate_metric_ids_across_domains_are_an_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(compute_module, "DOMAINS", (demography, demography))
    responses = frame(["M"], ["Gym1"])
    with pytest.raises(MetricError, match="computed twice"):
        compute_metrics(responses, features_for([None]), SPEC)


# --- prototype baseline (questionnaire 2026.2) -------------------------------------

PROTOTYPE = "synthetic_2026_2_600"


def test_prototype_parity() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)
    responses = read_responses(FIXTURE_DIR / f"{PROTOTYPE}.csv", "csv", SPEC_V3)
    features = compute_features(responses, SPEC_V3)
    metrics = compute(responses, features, SPEC_V3)
    expected = load_expected(PROTOTYPE)
    checked: set[str] = set()

    def check(key: str, value: float | None) -> None:
        assert_parity(PROTOTYPE, key, value)
        checked.add(key)

    check("demography.respondents.count", respondents(metrics).n)
    for metric_id in (GENDER_ID, LEVEL_ID, LEVEL_GENDER_ID, LANGUAGE_ID):
        metric = distribution(metrics, metric_id)
        assert metric.shares is not None
        # No empty answers in the fixture: n is the number of respondents.
        assert metric.n_missing == 0
        if metric_id != LANGUAGE_ID:  # the prototype prints counts only
            check(f"{metric_id}.n", metric.n)
        for category, count, share in zip(
            metric.categories, metric.counts, metric.shares, strict=True
        ):
            check(f"{metric_id}.count.{category}", count)
            if metric_id != LANGUAGE_ID:
                check(f"{metric_id}.pct.{category}", share)

    age = summary(metrics, AGE_ID)
    assert age.n_missing == 0
    for name in ("mean", "median", "min", "max"):  # the prototype prints no n, no SD
        check(f"{AGE_ID}.{name}", getattr(age, name))

    # The prototype has no female-share key; the same numbers are in its figure 1:
    # the group's size (k of the group) and the women in it (k of the gender cell).
    female = proportion(metrics, FEMALE_ID)
    assert female.n_missing == 0
    assert_parity(PROTOTYPE, "symptoms.groups.burdened_not_diagnosed.k", female.n)
    assert_parity(PROTOTYPE, "symptoms.groups.burdened_not_diagnosed.w.k", female.k)

    assert checked == set(expected.under("demography"))
