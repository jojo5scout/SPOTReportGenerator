"""Features added for report v3 (R56), on hand-made responses for both specs.

Covers ``diagnosis`` with "prefer not to answer", ``burden_group``, ``help_sought``
and the scale scoring helper (item reversal and offset), for questionnaire 2026.1 and
2026.2. Metrics are not tested here: the metric registry for 2026.2 builds in stage 2.
"""

from __future__ import annotations

import dataclasses
import logging
import warnings
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from spot_report.features import (
    BOOLEAN_FEATURES,
    BURDEN_GROUPS,
    CATEGORY_FEATURES,
    FeatureInputError,
    burden_group,
    compute_features,
    feature_columns,
    integer_features,
    scale_sum,
    scored_items,
)
from spot_report.questionnaire import (
    QuestionKind,
    QuestionnaireSpec,
    load_spec,
    spec_from_mapping,
)

SPEC_2026_1 = load_spec("2026.1")
SPEC_2026_2 = load_spec("2026.2")
SPECS = [SPEC_2026_1, SPEC_2026_2]
SPEC_IDS = ["2026.1", "2026.2"]
SPEC_FILE_2026_1 = (
    Path(__file__).parents[1] / "src/spot_report/questionnaire/specs/2026.1.yaml"
)
STRING = pd.StringDtype(na_value=pd.NA)

Row = dict[str, Any]


# --- building responses with the reader's dtypes ----------------------------------


def frame(spec: QuestionnaireSpec, *rows: Mapping[str, Any]) -> pd.DataFrame:
    """Responses like the reader's: every required column, scale items at their minimum.

    Each entry of ``rows`` updates the base row of one respondent.
    """
    base: Row = dict.fromkeys(spec.required_columns)
    for scale in spec.scales:
        base.update(dict.fromkeys(scale.columns, scale.min_value))
    base.update(SIPHQ=0, DIAGQ0="Nein")
    full = [{**base, **row, "id": number} for number, row in enumerate(rows, start=1)]
    data = {}
    for code in base:
        integer = (
            code == spec.response_id or spec.question(code).kind is QuestionKind.NUMERIC
        )
        data[code] = pd.Series(
            [row[code] for row in full],
            dtype=pd.Int64Dtype() if integer else STRING,
        )
    return pd.DataFrame(data, columns=list(base))


def phq9(spec: QuestionnaireSpec, total: int) -> Row:
    """PHQ-9 item answers that add up to ``total``."""
    return _spread(spec.scale("PHQ9").columns, total, 3)


def gad7(spec: QuestionnaireSpec, total: int) -> Row:
    """GAD-7 item answers that add up to ``total``."""
    return _spread(spec.scale("GAD7").columns, total, 3)


def _spread(columns: Sequence[str], total: int, item_max: int) -> Row:
    values: Row = {}
    rest = total
    for code in columns:
        values[code] = min(rest, item_max)
        rest -= values[code]
    assert rest == 0
    return values


@contextmanager
def silent(caplog: pytest.LogCaptureFixture) -> Iterator[None]:
    """Fail on any warning or log record emitted inside the block."""
    caplog.clear()
    with caplog.at_level(logging.DEBUG), warnings.catch_warnings():
        warnings.simplefilter("error")
        yield
    assert caplog.records == []


# --- schema ----------------------------------


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_columns_and_dtypes_follow_the_contract(
    spec: QuestionnaireSpec, caplog: pytest.LogCaptureFixture
) -> None:
    with silent(caplog):
        features = compute_features(frame(spec, {}, {}), spec)
    assert tuple(features.columns) == feature_columns(spec)
    for column in integer_features(spec):
        assert features[column].dtype == pd.Int64Dtype(), column
    for column in BOOLEAN_FEATURES:
        assert features[column].dtype == pd.BooleanDtype(), column
    assert "help_sought" in BOOLEAN_FEATURES
    assert "burden_group" in CATEGORY_FEATURES
    group = features["burden_group"]
    assert isinstance(group.dtype, pd.CategoricalDtype)
    assert tuple(group.cat.categories) == BURDEN_GROUPS
    assert BURDEN_GROUPS == (
        "nonburdened",
        "burdened_diagnosed",
        "burdened_not_diagnosed",
    )


def test_a_complete_response_for_2026_2(caplog: pytest.LogCaptureFixture) -> None:
    spec = SPEC_2026_2
    row = {**phq9(spec, 11), **gad7(spec, 4), "DIAGQ0": "Ja", "HELPNEED": "HJA"}
    with silent(caplog):
        features = compute_features(frame(spec, row), spec)
    got = features.iloc[0]
    assert got["phq9_sum"] == 11
    assert got["gad7_sum"] == 4
    assert got["burdened"]
    assert got["burden_group"] == "burdened_diagnosed"
    assert got["diagnosis"]
    assert got["help_sought"]
    # Every SBI item answered 1 (the minimum of 2026.2): subscales 4 and 5, total 9.
    assert got["sbi_total_sum"] == 9


# --- diagnosis ----------------------------------


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_diagnosis_is_true_only_for_the_yes_code(spec: QuestionnaireSpec) -> None:
    answers = [spec.yes_code("DIAGQ0"), spec.no_code("DIAGQ0"), None]
    df = frame(spec, *({"DIAGQ0": answer} for answer in answers))
    diagnosis = compute_features(df, spec)["diagnosis"]
    assert diagnosis.dtype == pd.BooleanDtype()
    assert diagnosis.iloc[:2].tolist() == [True, False]
    assert diagnosis.iloc[2] is pd.NA


def test_prefer_not_to_answer_is_no_diagnosis_in_2026_2() -> None:
    spec = SPEC_2026_2
    no_answer = spec.no_answer_code("DIAGQ0")
    assert no_answer == "NOANS"
    df = frame(spec, {"DIAGQ0": no_answer}, {"DIAGQ0": "Nein"})
    diagnosis = compute_features(df, spec)["diagnosis"]
    assert diagnosis.tolist() == [False, False]


# --- burden_group ----------------------------------

BURDEN_CASES = [
    # (PHQ-9 sum, GAD-7 sum, DIAGQ0, expected group)
    (12, 0, "Ja", "burdened_diagnosed"),
    (0, 12, "Ja", "burdened_diagnosed"),
    (12, 0, "Nein", "burdened_not_diagnosed"),
    (0, 12, "Nein", "burdened_not_diagnosed"),
    (9, 9, "Ja", "nonburdened"),
    (9, 9, "Nein", "nonburdened"),
    (0, 0, "Ja", "nonburdened"),
    # DIAGQ0 empty: undetermined, also for someone who is not burdened.
    (12, 0, None, None),
    (0, 0, None, None),
]


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
@pytest.mark.parametrize(
    ("phq", "gad", "answer", "expected"),
    BURDEN_CASES,
    ids=[f"{p}-{g}-{a}" for p, g, a, _ in BURDEN_CASES],
)
def test_burden_group_truth_table(
    spec: QuestionnaireSpec,
    phq: int,
    gad: int,
    answer: str | None,
    expected: str | None,
) -> None:
    df = frame(spec, {**phq9(spec, phq), **gad7(spec, gad), "DIAGQ0": answer})
    group = compute_features(df, spec)["burden_group"]
    assert (None if pd.isna(group.iloc[0]) else group.iloc[0]) == expected


def test_burdened_with_prefer_not_to_answer_is_not_diagnosed() -> None:
    spec = SPEC_2026_2
    df = frame(
        spec,
        {**phq9(spec, 12), "DIAGQ0": "NOANS"},
        {**gad7(spec, 10), "DIAGQ0": "NOANS"},
        {"DIAGQ0": "NOANS"},
    )
    group = compute_features(df, spec)["burden_group"]
    assert group.tolist() == [
        "burdened_not_diagnosed",
        "burdened_not_diagnosed",
        "nonburdened",
    ]


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_burden_group_is_na_where_burdened_is_undetermined(
    spec: QuestionnaireSpec,
) -> None:
    first_phq9_item = spec.scale("PHQ9").columns[0]
    df = frame(
        spec,
        # PHQ-9 incomplete, GAD-7 below its cut-off: burdened is NA.
        {**phq9(spec, 12), first_phq9_item: None, "DIAGQ0": "Ja"},
        # PHQ-9 incomplete but GAD-7 at its cut-off: burdened is True.
        {**phq9(spec, 12), first_phq9_item: None, **gad7(spec, 10), "DIAGQ0": "Ja"},
        # Both scores incomplete.
        {**dict.fromkeys(spec.scale("GAD7").columns), first_phq9_item: None},
    )
    features = compute_features(df, spec)
    assert features["burdened"].isna().tolist() == [True, False, True]
    group = features["burden_group"]
    assert group.isna().tolist() == [True, False, True]
    assert group.iloc[1] == "burdened_diagnosed"


def test_burden_group_on_boolean_inputs() -> None:
    burdened = pd.Series([True, True, False, False, pd.NA, True], dtype="boolean")
    diagnosis = pd.Series([True, False, True, False, True, pd.NA], dtype="boolean")
    group = burden_group(burdened, diagnosis)
    assert group.isna().tolist() == [False, False, False, False, True, True]
    assert group.iloc[:4].tolist() == [
        "burdened_diagnosed",
        "burdened_not_diagnosed",
        "nonburdened",
        "nonburdened",
    ]
    assert tuple(group.cat.categories) == BURDEN_GROUPS


# --- help_sought ----------------------------------


def test_help_sought_follows_the_yes_code_in_2026_2() -> None:
    spec = SPEC_2026_2
    yes = spec.yes_code("HELPNEED")
    no = spec.no_code("HELPNEED")
    no_answer = spec.no_answer_code("HELPNEED")
    assert (yes, no_answer) == ("HJA", "HNOAN")
    df = frame(spec, *({"HELPNEED": answer} for answer in (yes, no, no_answer, None)))
    sought = compute_features(df, spec)["help_sought"]
    assert sought.dtype == pd.BooleanDtype()
    assert sought.iloc[:3].tolist() == [True, False, False]
    assert sought.iloc[3] is pd.NA


def test_help_sought_is_na_for_everyone_in_2026_1() -> None:
    spec = SPEC_2026_1
    with pytest.raises(KeyError):
        spec.question("HELPNEED")
    features = compute_features(frame(spec, {}, {}, {}), spec)
    assert "help_sought" in features.columns
    assert features["help_sought"].dtype == pd.BooleanDtype()
    assert features["help_sought"].isna().all()


def test_help_sought_is_na_when_an_optional_column_is_absent() -> None:
    raw = yaml.safe_load(
        SPEC_FILE_2026_1.with_name("2026.2.yaml").read_text(encoding="utf-8")
    )
    raw["single_choice"]["HELPNEED"]["required"] = False
    optional = spec_from_mapping(raw)
    assert not optional.question("HELPNEED").required
    df = frame(optional, {}, {})
    assert "HELPNEED" not in df.columns
    assert compute_features(df, optional)["help_sought"].isna().all()


# --- scored items and sums ----------------------------------


def _sbi_row(spec: QuestionnaireSpec, answer: int) -> Row:
    return dict.fromkeys(spec.scale("SBI").columns, answer)


def test_sbi_sums_of_2026_1_are_on_the_1_to_6_basis() -> None:
    spec = SPEC_2026_1
    df = frame(spec, _sbi_row(spec, 0), _sbi_row(spec, 5), _sbi_row(spec, 2))
    features = compute_features(df, spec)
    # Answers 0-5 plus the item offset 1: exhaustion 4 items, cynicism 5, total 9.
    assert features["sbi_exhaustion_sum"].tolist() == [4, 24, 12]
    assert features["sbi_cynicism_sum"].tolist() == [5, 30, 15]
    assert features["sbi_total_sum"].tolist() == [9, 54, 27]


def test_sbi_sums_without_offset_are_raw_answer_sums() -> None:
    raw = yaml.safe_load(SPEC_FILE_2026_1.read_text(encoding="utf-8"))
    del raw["scales"]["SBI"]["item_offset"]
    spec = spec_from_mapping(raw)
    assert spec.scale("SBI").item_offset == 0
    df = frame(spec, _sbi_row(spec, 0), _sbi_row(spec, 5), _sbi_row(spec, 2))
    features = compute_features(df, spec)
    assert features["sbi_exhaustion_sum"].tolist() == [0, 20, 8]
    assert features["sbi_cynicism_sum"].tolist() == [0, 25, 10]
    assert features["sbi_total_sum"].tolist() == [0, 45, 18]


def test_sbi_sums_of_2026_2_use_the_answers_as_exported() -> None:
    spec = SPEC_2026_2
    assert spec.scale("SBI").item_offset == 0
    df = frame(spec, _sbi_row(spec, 1), _sbi_row(spec, 6), _sbi_row(spec, 3))
    features = compute_features(df, spec)
    assert features["sbi_exhaustion_sum"].tolist() == [4, 24, 12]
    assert features["sbi_cynicism_sum"].tolist() == [5, 30, 15]
    assert features["sbi_total_sum"].tolist() == [9, 54, 27]


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_an_empty_sbi_item_makes_the_sums_missing_not_partial(
    spec: QuestionnaireSpec,
) -> None:
    sbi = spec.scale("SBI")
    empty = sbi.subscales[0].columns[0]
    features = compute_features(frame(spec, {empty: None}, {}), spec)
    name = sbi.subscales[0].name.lower()
    assert features[f"sbi_{name}_sum"].isna().tolist() == [True, False]
    assert features["sbi_total_sum"].isna().tolist() == [True, False]
    other = sbi.subscales[1].name.lower()
    assert not features[f"sbi_{other}_sum"].isna().any()


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_stigma_items_one_and_three_are_reversed(spec: QuestionnaireSpec) -> None:
    stig = spec.scale("STIG")
    assert stig.reverse == ("StigmaQ1", "StigmaQ3")
    answers = {"StigmaQ1": 1, "StigmaQ2": 1, "StigmaQ3": 10, "StigmaQ4": 4}
    df = frame(spec, {**answers, "StigmaQ5": 7}, {})
    scored = scored_items(df, stig)
    assert tuple(scored.columns) == stig.columns
    assert scored.iloc[0].tolist() == [10, 1, 1, 4, 7]  # 11 - 1, 1, 11 - 10, 4, 7
    assert all(scored[c].dtype == pd.Int64Dtype() for c in scored.columns)
    # The second respondent has the scale minimum (1) in every item.
    assert scored.iloc[1].tolist() == [10, 1, 10, 1, 1]


@pytest.mark.parametrize("spec", SPECS, ids=SPEC_IDS)
def test_scored_items_keep_missing_answers_missing(spec: QuestionnaireSpec) -> None:
    stig = spec.scale("STIG")
    df = frame(spec, {"StigmaQ1": None, "StigmaQ2": None, "StigmaQ3": 4})
    scored = scored_items(df, stig)
    assert scored["StigmaQ1"].isna().all()  # a reversed item stays NA
    assert scored["StigmaQ2"].isna().all()
    assert scored.at[0, "StigmaQ3"] == 7
    assert scale_sum(df, stig).isna().all()


def test_scored_items_apply_the_offset() -> None:
    spec = SPEC_2026_1
    sbi = spec.scale("SBI")
    df = frame(spec, {sbi.columns[0]: 3, sbi.columns[1]: None})
    scored = scored_items(df, sbi)
    assert scored.at[0, sbi.columns[0]] == 4
    assert scored[sbi.columns[1]].isna().all()
    assert scored.at[0, sbi.columns[2]] == 1  # answer 0 + offset 1


def test_scored_items_combine_reversal_and_offset() -> None:
    spec = SPEC_2026_2
    stig = dataclasses.replace(spec.scale("STIG"), item_offset=2)
    df = frame(spec, {"StigmaQ1": 3, "StigmaQ2": 3})
    scored = scored_items(df, stig)
    assert scored.at[0, "StigmaQ1"] == 11 - 3 + 2  # reversed, then offset
    assert scored.at[0, "StigmaQ2"] == 3 + 2  # offset only
    assert scored.at[0, "StigmaQ3"] == 11 - 1 + 2


def test_scored_items_of_a_subset_of_columns() -> None:
    spec = SPEC_2026_1
    sbi = spec.scale("SBI")
    subscale = sbi.subscales[0].columns
    df = frame(spec, {})
    scored = scored_items(df, sbi, subscale)
    assert tuple(scored.columns) == subscale
    assert scale_sum(df, sbi, subscale).tolist() == [len(subscale) * 1]
    with pytest.raises(ValueError, match="outside scale"):
        scored_items(df, sbi, ["PHQ9[PHQQ1]"])


def test_scored_items_need_integer_columns() -> None:
    spec = SPEC_2026_1
    df = frame(spec, {}).astype({"StigmaQ1": "float64"})
    with pytest.raises(FeatureInputError, match="StigmaQ1"):
        scored_items(df, spec.scale("STIG"))
