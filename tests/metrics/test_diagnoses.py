"""Diagnosis, diagnosis-type and treatment metrics (R15, R62): cases, wiring, parity."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import any_selected, compute_features, yes_no
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Distribution,
    MetricSet,
    Proportion,
    compute_metrics,
    default_registry,
    diagnoses,
)
from spot_report.metrics.diagnoses import (
    DISTRIBUTION_ID,
    TREATMENT_ANY_ID,
    treatment_id,
    type_id,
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
GROUPS = ("DIAGQ1", "DIAGQ3")

Ticks = Mapping[str, Sequence[str]]


def frame(
    rows: Sequence[tuple[str | None, Ticks]], spec: QuestionnaireSpec = SPEC
) -> pd.DataFrame:
    """Responses with the columns of DIAGQ0, DIAGQ1 and DIAGQ3 and the reader's dtypes.

    Every row is the answer to DIAGQ0 and the ticked options per group; an option
    that is not ticked is an empty cell. Optional option columns are present only if
    some row ticks them. The option ``other`` fills the group's "other" text column
    with a placeholder (only filled-or-not is used, ADR 0004).
    """
    columns: dict[str, list[str | None]] = {
        "DIAGQ0": [answer for answer, _ in rows],
    }
    for group in GROUPS:
        ticked = {option for _, ticks in rows for option in ticks.get(group, ())}
        for option in spec.multi_select_options(group):
            name = option.code.removeprefix(f"{group}[").removesuffix("]")
            if option.required or name in ticked:
                columns[option.code] = [
                    option.selected if name in ticks.get(group, ()) else None
                    for _, ticks in rows
                ]
        other = spec.other_text(group)
        assert other is not None
        columns[other.code] = [
            "x" if "other" in ticks.get(group, ()) else None for _, ticks in rows
        ]
    return pd.DataFrame(
        {code: pd.Series(v, dtype=STRING) for code, v in columns.items()}
    )


def compute(responses: pd.DataFrame, spec: QuestionnaireSpec = SPEC) -> MetricSet:
    features = pd.DataFrame(
        {
            "diagnosis": yes_no(responses, spec, "DIAGQ0"),
            "treatment_any": any_selected(responses, spec, "DIAGQ3"),
        }
    )
    return diagnoses.compute(responses, features, spec)


def distribution(metrics: MetricSet, metric_id: str) -> Distribution:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution)
    return metric


def proportion(metrics: MetricSet, metric_id: str) -> Proportion:
    metric = metrics[metric_id]
    assert isinstance(metric, Proportion)
    return metric


# Ten respondents, by hand (rows 0-9). Diagnosed: 0, 1, 2, 3, 7, 8, 9 (7 people);
# not diagnosed: 4, 5; DIAGQ0 empty: 6. Rows 4 and 6 tick options although they are not
# part of the diagnosed group.
ROWS: list[tuple[str | None, Ticks]] = [
    ("Ja", {"DIAGQ1": ["DEPR", "ANGS"], "DIAGQ3": ["MEDI", "THER"]}),
    ("Ja", {"DIAGQ1": ["DEPR"], "DIAGQ3": ["THER"]}),
    ("Ja", {"DIAGQ1": ["ESST"], "DIAGQ3": ["NOT"]}),
    ("Ja", {}),
    ("Nein", {"DIAGQ1": ["DEPR"], "DIAGQ3": ["MEDI"]}),
    ("Nein", {}),
    (None, {"DIAGQ1": ["DEPR"], "DIAGQ3": ["THER"]}),
    ("Ja", {"DIAGQ1": ["PTBS"], "DIAGQ3": []}),
    ("Ja", {"DIAGQ1": ["BIPO"], "DIAGQ3": []}),
    ("Ja", {"DIAGQ1": ["PSYC"], "DIAGQ3": ["MEDI"]}),
]


# --- hand-made cases ---------------------------------------------------------------


def test_types_are_counted_for_diagnosed_respondents_of_all_respondents() -> None:
    metrics = compute(frame(ROWS))
    expected = {
        "DEPR": 2,  # rows 0 and 1; rows 4 (not diagnosed) and 6 (empty) do not count
        "ANGS": 1,
        "ESST": 1,
        "ADHS": 0,
        "PTBS": 1,
        "BIPO": 1,
        "PSYC": 1,
        "BORD": 0,  # optional column absent: nobody selected it
        "other": 0,
    }
    for option, count in expected.items():
        metric = proportion(metrics, type_id(option))
        assert (metric.k, metric.n, metric.n_missing) == (count, 10, 0), option


def test_treatment_among_the_diagnosed() -> None:
    metrics = compute(frame(ROWS))
    expected = {"NOT": 1, "MEDI": 2, "THER": 2, "STAT": 0, "other": 0}
    for option, count in expected.items():
        metric = proportion(metrics, treatment_id(option))
        assert (metric.k, metric.n, metric.n_missing) == (count, 7, 1), option


# Four respondents who chose "other" (ADR 0004). Rows 0-2 diagnosed, row 3 not.
OTHER_ROWS: list[tuple[str | None, Ticks]] = [
    ("Ja", {"DIAGQ1": ["other"], "DIAGQ3": ["other"]}),
    ("Ja", {"DIAGQ1": ["DEPR"], "DIAGQ3": ["NOT"]}),
    ("Ja", {}),
    ("Nein", {"DIAGQ1": ["other"]}),
]


def test_filled_other_text_counts_as_an_option() -> None:
    metrics = compute(frame(OTHER_ROWS))
    assert proportion(metrics, type_id("other")) == Proportion(1, 4, 0)  # row 0
    assert proportion(metrics, treatment_id("other")) == Proportion(1, 3, 0)


def test_whitespace_in_the_other_text_is_not_an_answer() -> None:
    responses = frame([("Ja", {})])
    responses["DIAGQ3[other]"] = pd.Series(["  "], dtype=STRING)
    assert proportion(compute(responses), treatment_id("other")) == Proportion(0, 1, 0)


def test_nobody_diagnosed_and_nobody_answered() -> None:
    for rows, (n, missing) in (
        ([("Nein", {"DIAGQ3": ["THER"]})] * 2, (0, 0)),
        ([(None, {"DIAGQ3": ["THER"]})] * 2, (0, 2)),
    ):
        metrics = compute(frame(rows))
        treatment = proportion(metrics, treatment_id("THER"))
        assert (treatment.k, treatment.n, treatment.n_missing) == (0, n, missing)
        # The type share still divides by everybody (kept legacy behaviour).
        assert proportion(metrics, type_id("DEPR")) == Proportion(0, 2, 0)


def test_no_respondents() -> None:
    metrics = compute(frame([]))
    assert proportion(metrics, type_id("DEPR")) == Proportion(0, 0, 0)
    assert proportion(metrics, treatment_id("THER")) == Proportion(0, 0, 0)


def test_small_groups_are_not_suppressed() -> None:
    metrics = compute(frame([("Ja", {"DIAGQ1": ["DEPR"], "DIAGQ3": ["THER"]})]))
    assert proportion(metrics, type_id("DEPR")) == Proportion(1, 1, 0)
    assert proportion(metrics, treatment_id("THER")) == Proportion(1, 1, 0)


def test_diagnosis_distribution_counts_the_codes_in_spec_order() -> None:
    metric = distribution(compute(frame(ROWS)), DISTRIBUTION_ID)
    assert metric.categories == ("Ja", "Nein")
    # Ja: rows 0-3 and 7-9; Nein: rows 4 and 5; row 6 is empty.
    assert (metric.counts, metric.n, metric.n_missing) == ((7, 2), 9, 1)


def test_any_treatment_among_the_diagnosed() -> None:
    metric = proportion(compute(frame(ROWS)), TREATMENT_ANY_ID)
    # Diagnosed: rows 0, 1, 2, 3, 7, 8, 9. Treated: rows 0, 1 and 9; row 2 ticks only
    # "no treatment" and does not count; row 6 (DIAGQ0 empty) is n_missing.
    assert (metric.k, metric.n, metric.n_missing) == (3, 7, 1)


def test_filled_other_text_counts_as_any_treatment() -> None:
    metric = proportion(compute(frame(OTHER_ROWS_ANY)), TREATMENT_ANY_ID)
    assert (metric.k, metric.n, metric.n_missing) == (2, 3, 0)


# Rows 0-2 diagnosed: "other" only, "no treatment" only, nothing; row 3 not diagnosed.
OTHER_ROWS_ANY: list[tuple[str | None, Ticks]] = [
    ("Ja", {"DIAGQ3": ["other"]}),
    ("Ja", {"DIAGQ3": ["NOT"]}),
    ("Ja", {"DIAGQ3": ["MEDI"]}),
    ("Nein", {"DIAGQ3": ["MEDI"]}),
]


# Questionnaire 2026.2, eight respondents (rows 0-7). DIAGQ0: Ja 0, 1, 4, 7; Nein 3, 6;
# NOANS 2; empty 5. Rows 2 (prefer not to answer) and 5 (empty) tick options but are
# not part of the diagnosed group.
ROWS_V3: list[tuple[str | None, Ticks]] = [
    ("Ja", {"DIAGQ1": ["BORD"], "DIAGQ3": ["MEDI"]}),
    ("Ja", {"DIAGQ1": ["DEPR", "BORD"], "DIAGQ3": ["NOTRN"]}),
    ("NOANS", {"DIAGQ1": ["DEPR"], "DIAGQ3": ["THER"]}),
    ("Nein", {}),
    ("Ja", {"DIAGQ3": ["other"]}),
    (None, {"DIAGQ3": ["MEDI"]}),
    ("Nein", {}),
    ("Ja", {}),
]


def test_version_2026_2_diagnosis_distribution_has_the_no_answer_code() -> None:
    metric = distribution(compute(frame(ROWS_V3, SPEC_V3), SPEC_V3), DISTRIBUTION_ID)
    assert metric.categories == ("Ja", "Nein", "NOANS")
    assert (metric.counts, metric.n, metric.n_missing) == ((4, 2, 1), 7, 1)


def test_version_2026_2_treatment_options_and_any() -> None:
    metrics = compute(frame(ROWS_V3, SPEC_V3), SPEC_V3)
    # Diagnosed: rows 0, 1, 4, 7 (n = 4); row 5 has an empty DIAGQ0 (n_missing = 1);
    # NOANS (row 2) is answered and not diagnosed, so not missing.
    expected = {
        "notrn": 1,  # row 1
        "medi": 1,  # row 0 (row 5 is not diagnosed)
        "ther": 0,  # row 2 is not diagnosed
        "other": 1,  # row 4
        "any": 2,  # rows 0 and 4; "notrn" is no treatment
    }
    for option, count in expected.items():
        metric = proportion(metrics, treatment_id(option))
        assert (metric.k, metric.n, metric.n_missing) == (count, 4, 1), option
    assert treatment_id("any") == TREATMENT_ANY_ID
    assert not {
        "diagnoses.treatment.not.diagnosed",
        "diagnoses.treatment.stat.diagnosed",
    } & set(metrics)


def test_version_2026_2_borderline_is_a_required_type_option() -> None:
    assert SPEC_V3.question("DIAGQ1[BORD]").required
    metrics = compute(frame(ROWS_V3, SPEC_V3), SPEC_V3)
    assert proportion(metrics, type_id("bord")) == Proportion(2, 8, 0)  # rows 0, 1
    assert proportion(metrics, type_id("depr")) == Proportion(1, 8, 0)  # not row 2


def test_no_answer_to_the_diagnosis_question() -> None:
    metrics = compute(
        frame([(None, {}), (None, {"DIAGQ3": ["THER"]})], SPEC_V3), SPEC_V3
    )
    metric = distribution(metrics, DISTRIBUTION_ID)
    assert (metric.counts, metric.n, metric.n_missing) == ((0, 0, 0), 0, 2)
    assert proportion(metrics, TREATMENT_ANY_ID) == Proportion(0, 0, 2)


def test_no_respondents_for_the_new_ids() -> None:
    metrics = compute(frame([]))
    assert distribution(metrics, DISTRIBUTION_ID).n == 0
    assert proportion(metrics, TREATMENT_ANY_ID) == Proportion(0, 0, 0)


# --- registry wiring -----------------------------------------------------------------


def test_definitions_match_computed_ids_and_kinds() -> None:
    metrics = compute(frame(ROWS))
    assert {d.id for d in diagnoses.definitions(SPEC)} == set(metrics)
    default_registry(SPEC).check(metrics)
    assert all(d.domain == "diagnoses" for d in diagnoses.definitions(SPEC))
    assert all(d.since == SPEC.version for d in diagnoses.definitions(SPEC))


def test_ids_are_the_same_whether_optional_columns_are_present() -> None:
    assert set(compute(frame([("Ja", {})]))) == set(compute(frame(ROWS)))


def test_definition_items_are_spec_columns() -> None:
    for definition in diagnoses.definitions(SPEC):
        assert definition.items[0] == "DIAGQ0"
        for item in definition.items:
            SPEC.question(item)


def test_only_the_other_text_columns_are_used() -> None:
    """Free text is used only as filled-or-not "other" (D14 as amended, ADR 0004)."""
    others = {
        text.code for group in GROUPS if (text := SPEC.other_text(group)) is not None
    }
    assert others == {"DIAGQ1[other]", "DIAGQ3[other]"}
    used = {i for d in diagnoses.definitions(SPEC) for i in d.items}
    assert used & set(SPEC.free_text_columns) == others


TYPES = ("depr", "angs", "esst", "adhs", "ptbs", "bipo", "psyc", "bord", "other")
TREATMENTS = {
    "2026.1": ("not", "medi", "ther", "stat", "other"),
    "2026.2": ("notrn", "medi", "ther", "other"),
}


@pytest.mark.parametrize("spec", [SPEC, SPEC_V3], ids=["2026.1", "2026.2"])
def test_expected_ids(spec: QuestionnaireSpec) -> None:
    assert {(d.id, d.kind) for d in diagnoses.definitions(spec)} == {
        ("diagnoses.diagnosis.distribution", "distribution"),
        *((f"diagnoses.type.{o}", "proportion") for o in TYPES),
        *(
            (f"diagnoses.treatment.{o}.diagnosed", "proportion")
            for o in (*TREATMENTS[spec.version], "any")
        ),
    }
    assert (
        len(diagnoses.definitions(spec))
        == 1 + len(TYPES) + len(TREATMENTS[spec.version]) + 1
    )
    assert not any(
        d.id.startswith("diagnoses.help") for d in diagnoses.definitions(spec)
    )


def test_definition_items_of_the_new_ids() -> None:
    by_id = {d.id: d for d in diagnoses.definitions(SPEC_V3)}
    assert by_id[DISTRIBUTION_ID].items == ("DIAGQ0",)
    assert by_id[TREATMENT_ANY_ID].items == (
        "DIAGQ0",
        "DIAGQ3[NOTRN]",
        "DIAGQ3[MEDI]",
        "DIAGQ3[THER]",
        "DIAGQ3[other]",
    )
    for definition in by_id.values():
        for item in definition.items:
            SPEC_V3.question(item)


@pytest.mark.parametrize(
    ("version", "fixture"),
    [("2026.1", "synthetic_300.csv"), ("2026.2", "synthetic_2026_2_600.csv")],
)
def test_definitions_equal_computed_ids_on_the_fixtures(
    version: str, fixture: str
) -> None:
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / fixture, "csv", spec)
    metrics = diagnoses.compute(responses, compute_features(responses, spec), spec)
    assert set(metrics) == {d.id for d in diagnoses.definitions(spec)}
    default_registry(spec).check(metrics)


# --- legacy parity ------------------------------------------------------------------

#: Legacy key names of the diagnosis types and their option codes.
LEGACY_TYPES = {
    "Dep": "DEPR",
    "Angst": "ANGS",
    "Esss": "ESST",
    "ADHS": "ADHS",
    "PTBS": "PTBS",
    "BiPo": "BIPO",
    "Schizo": "PSYC",
    "Bord": "BORD",
    "andereDiag": "other",
}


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

    for legacy, option in LEGACY_TYPES.items():
        metric = proportion(metrics, type_id(option))
        check(f"diagnoses.count.{legacy}", metric.k)
        check(f"diagnoses.pct.{legacy}", metric.share)

    for option in ("THER", "MEDI", "STAT", "NOT", "OTHER"):
        metric = proportion(metrics, treatment_id(option))
        check(f"diagnoses.treatment.count.{option}", metric.k)
        check(f"diagnoses.treatment.pct.{option}", metric.share)

    # `diagnoses.top.*` (diagnosis reported, of all respondents) is the yes count and
    # share of the diagnosis distribution (R62).
    answers = distribution(metrics, DISTRIBUTION_ID)
    yes = answers.counts[answers.categories.index("Ja")]
    check("diagnoses.top.n", yes)
    check("diagnoses.top.pct", yes / answers.n if answers.n else None)

    # The legacy keys of the removed ids (`diagnoses.help.*`, `diagnoses.help_usage.*`,
    # `diagnoses.help_upset.*`) are no longer compared (roadmap R81).
    assert checked == {
        key
        for key in expected.under("diagnoses")
        if not key.startswith(
            (
                "diagnoses.help.",
                "diagnoses.help_usage.",
                "diagnoses.help_upset.",
            )
        )
    }


# --- prototype baseline (questionnaire 2026.2) -------------------------------------

PROTOTYPE = "synthetic_2026_2_600"


def test_prototype_parity() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_V3)
    metrics = diagnoses.compute(
        responses, compute_features(responses, SPEC_V3), SPEC_V3
    )
    expected = load_expected(PROTOTYPE)
    checked: set[str] = set()

    def check(key: str, value: float | None) -> None:
        assert_parity(PROTOTYPE, key, value)
        checked.add(key)

    for metric_id, metric in metrics.items():
        check(f"{metric_id}.n", metric.n)
        if isinstance(metric, Proportion):
            check(f"{metric_id}.k", metric.k)
            check(f"{metric_id}.pct", metric.share)
        else:
            assert isinstance(metric, Distribution)
            assert metric.shares is not None
            for category, count, share in zip(
                metric.categories, metric.counts, metric.shares, strict=True
            ):
                check(f"{metric_id}.count.{category}", count)
                check(f"{metric_id}.pct.{category}", share)
    assert checked == set(expected.under("diagnoses"))
    assert all(metric.n_missing == 0 for metric in metrics.values())
