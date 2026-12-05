"""Diagnosis-type and treatment metrics (R15): cases, wiring, parity."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import compute_features, yes_no
from spot_report.ingest import read_responses
from spot_report.metrics import (
    MetricSet,
    Proportion,
    compute_metrics,
    default_registry,
    diagnoses,
)
from spot_report.metrics.diagnoses import treatment_id, type_id
from spot_report.questionnaire import load_spec
from tests.parity import assert_parity, expected_datasets, load_expected

SPEC = load_spec("2026.1")
STRING = pd.StringDtype(na_value=pd.NA)
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
GROUPS = ("DIAGQ1", "DIAGQ3")

Ticks = Mapping[str, Sequence[str]]


def frame(rows: Sequence[tuple[str | None, Ticks]]) -> pd.DataFrame:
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
        for option in SPEC.multi_select_options(group):
            name = option.code.removeprefix(f"{group}[").removesuffix("]")
            if option.required or name in ticked:
                columns[option.code] = [
                    option.selected if name in ticks.get(group, ()) else None
                    for _, ticks in rows
                ]
        other = SPEC.other_text(group)
        assert other is not None
        columns[other.code] = [
            "x" if "other" in ticks.get(group, ()) else None for _, ticks in rows
        ]
    return pd.DataFrame(
        {code: pd.Series(v, dtype=STRING) for code, v in columns.items()}
    )


def compute(responses: pd.DataFrame) -> MetricSet:
    features = pd.DataFrame({"diagnosis": yes_no(responses, SPEC, "DIAGQ0")})
    return diagnoses.compute(responses, features, SPEC)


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


def test_expected_ids() -> None:
    types = ("depr", "angs", "esst", "adhs", "ptbs", "bipo", "psyc", "bord", "other")
    treatments = ("not", "medi", "ther", "stat", "other")
    assert {d.id for d in diagnoses.definitions(SPEC)} == {
        *(f"diagnoses.type.{o}" for o in types),
        *(f"diagnoses.treatment.{o}.diagnosed" for o in treatments),
    }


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

    # The legacy keys of the removed ids (`diagnoses.top.*`, `diagnoses.help.*`,
    # `diagnoses.help_usage.*`, `diagnoses.help_upset.*`) are no longer compared
    # (roadmap R81).
    assert checked == {
        key
        for key in expected.under("diagnoses")
        if not key.startswith(
            (
                "diagnoses.top.",
                "diagnoses.help.",
                "diagnoses.help_usage.",
                "diagnoses.help_upset.",
            )
        )
    }
