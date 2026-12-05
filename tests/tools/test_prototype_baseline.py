"""The prototype baseline tool (roadmap R58) and its committed expected file.

The prototype itself is not available in CI. The tests build a tiny frame shaped like
the prototype's derived frame (raw code columns plus its derived columns) and check the
stored keys and numbers by hand; the committed file is checked through ``tests/parity``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from tests.parity import (
    EXPECTED_DIR,
    LEGACY_GENERATOR,
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    find_deviation,
    load_expected,
    load_known_deviations,
    parse_expected,
)
from tools import name_check
from tools.prototype_baseline import (
    DATASET,
    DIAGNOSIS_TYPES,
    EXCLUDED,
    GAD7_BANDS,
    HELP_OPTIONS,
    PHQ9_BANDS,
    SBI_ITEMS,
    SOURCE_GROUPS,
    STIG_ITEMS,
    Baseline,
    BaselineError,
    baseline_values,
    check_bands,
    compare_with_fixture,
    derive_flags,
    header,
    help_group_columns,
    percent_entry,
    render,
    statistic_entry,
    verify_flags,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "tests" / "fixtures" / f"{DATASET}.csv"
DENYLIST = REPO_ROOT / ".denylist.txt"

# --------------------------------------------------------------------------------------
# A hand-made frame like the prototype's (six respondents)
# --------------------------------------------------------------------------------------

#: Prototype group column per group (the tool finds them by their codes).
GROUP_COLUMNS = {group: f"hg_{group}_x" for group in SOURCE_GROUPS}

ROWS: list[dict[str, Any]] = [
    # sex, level, PHQ-9, GAD-7 sums, diagnosis, help, sources, absences, ...
    {"DQSEX": "W", "DQSTUFE": "Gym1", "phq": 12, "gad": 3, "DIAGQ0": "Ja",
     "diag_types": ["DEPR"], "treat": ["MEDI"], "HELPNEED": "HJA",
     "sources": ["FAMI", "SCHU"], "FEHLTAGQ0": "FEJA", "FEHLTAGQ1": "FE06",
     "SIPHQ": 2, "item9": 1, "ANGE1": "Ja", "lang": "de", "res": 20, "stig1": 5,
     "sbi": 1},
    {"DQSEX": "W", "DQSTUFE": "Gym1", "phq": 6, "gad": 11, "DIAGQ0": "Nein",
     "diag_types": [], "treat": [], "HELPNEED": "HNEIN", "sources": [],
     "FEHLTAGQ0": "FEJA", "FEHLTAGQ1": "FE01", "SIPHQ": 3, "item9": 0,
     "ANGE1": "Nein", "lang": "de", "res": 25, "stig1": 6, "sbi": 2},
    {"DQSEX": "M", "DQSTUFE": "Gym1", "phq": 2, "gad": 1, "DIAGQ0": "Nein",
     "diag_types": [], "treat": [], "HELPNEED": "HJA", "sources": ["NIEM"],
     "FEHLTAGQ0": "FENE", "FEHLTAGQ1": None, "SIPHQ": 0, "item9": 0,
     "ANGE1": "Nein", "lang": "de", "res": 30, "stig1": 7, "sbi": 3},
    {"DQSEX": "M", "DQSTUFE": "Gym2", "phq": 7, "gad": 4, "DIAGQ0": "NOANS",
     "diag_types": [], "treat": [], "HELPNEED": "HNOAN", "sources": [],
     "FEHLTAGQ0": "FENE", "FEHLTAGQ1": None, "SIPHQ": 1, "item9": 2,
     "ANGE1": None, "lang": "de", "res": 22, "stig1": 8, "sbi": 4},
    {"DQSEX": "D", "DQSTUFE": "Gym2", "phq": 0, "gad": 0, "DIAGQ0": "Ja",
     "diag_types": ["ANGS"], "treat": ["NOTRN"], "HELPNEED": "HJA",
     "sources": ["FREU"], "FEHLTAGQ0": "FENE", "FEHLTAGQ1": None, "SIPHQ": 0,
     "item9": 0, "ANGE1": "Nein", "lang": "en", "res": None, "stig1": 9, "sbi": 5},
    {"DQSEX": "W", "DQSTUFE": "Gym2", "phq": 20, "gad": 16, "DIAGQ0": "NOANS",
     "diag_types": [], "treat": [], "HELPNEED": "HJA",
     "sources": ["PSYO", "other"], "FEHLTAGQ0": "FEJA", "FEHLTAGQ1": "FE20",
     "SIPHQ": 2, "item9": 3, "ANGE1": "Nein", "lang": "de", "res": 15,
     "stig1": 10, "sbi": 6},
]  # fmt: skip


def _bands(scores: pd.Series, bands: tuple[tuple[str, int, int], ...]) -> pd.Series:
    edges = [-1] + [hi for _, _, hi in bands]
    return pd.cut(scores, edges, labels=[f"band{i}" for i in range(len(bands))])


def make_frame() -> pd.DataFrame:
    """Raw code columns and the prototype's derived columns, built by hand."""
    records = []
    for i, row in enumerate(ROWS, start=1):
        record: dict[str, Any] = {
            "id": i,
            "startlanguage": row["lang"],
            "DQSEX": row["DQSEX"],
            "DQSTUFE": row["DQSTUFE"],
            "DQAGE": 14 + i,
            "DIAGQ0": row["DIAGQ0"],
            "FEHLTAGQ0": row["FEHLTAGQ0"],
            "FEHLTAGQ1": row["FEHLTAGQ1"],
            "HELPNEED": row["HELPNEED"],
            "SIPHQ": row["SIPHQ"],
            "ANGE1": row["ANGE1"],
        }
        for code in DIAGNOSIS_TYPES:
            record[f"DIAGQ1[{code}]"] = "Y" if code in row["diag_types"] else None
        for code in ("NOTRN", "MEDI", "THER", "other"):
            record[f"DIAGQ3[{code}]"] = "Y" if code in row["treat"] else None
        for column in SBI_ITEMS:
            record[column] = row["sbi"]
        for position, column in enumerate(STIG_ITEMS):
            record[column] = row["stig1"] - position
        records.append(record)
    d = pd.DataFrame(records)
    raw = list(d.columns)

    d["phq"] = [r["phq"] for r in ROWS]
    d["gad"] = [r["gad"] for r in ROWS]
    d["phq10"] = d["phq"] >= 10
    d["gad10"] = d["gad"] >= 10
    d["burden_x"] = d["phq10"] | d["gad10"]
    highest = d[["phq", "gad"]].max(axis=1)
    d["category_x"] = [
        "c3" if b else ("c2" if h >= 5 else "c1")
        for b, h in zip(d["burden_x"], highest, strict=True)
    ]
    d["phq_band"] = _bands(d["phq"], PHQ9_BANDS)
    d["gad_band"] = _bands(d["gad"], GAD7_BANDS)
    d["item9"] = [r["item9"] for r in ROWS]
    d["sbi_exh"] = d["SBI[SBIQ0]"] * 4
    d["sbi_cyn"] = d["SBI[SBIQ1]"] * 5
    d["sbi_tot"] = d[list(SBI_ITEMS)].sum(axis=1)
    d["res_total"] = pd.Series([r["res"] for r in ROWS], dtype=float)
    d["res_complete"] = d["res_total"].notna()
    d["absent_x"] = d["FEHLTAGQ0"] == "FEJA"
    d["seeker_x"] = d["HELPNEED"] == "HJA"
    d["none_x"] = d["HELPNEED"] == "HNEIN"
    d["diag"] = d["DIAGQ0"] == "Ja"
    d["treated_x"] = (
        d[["DIAGQ3[MEDI]", "DIAGQ3[THER]", "DIAGQ3[other]"]].notna().any(axis=1)
    )
    d["suggestion_x"] = d["ANGE1"] == "Ja"
    for code in (*HELP_OPTIONS, "other"):
        d[f"h_{code}"] = [code in r["sources"] for r in ROWS]
    for group, codes in SOURCE_GROUPS.items():
        d[GROUP_COLUMNS[group]] = d[[f"h_{c}" for c in codes]].any(axis=1)
    d.attrs["raw"] = raw
    return d


@pytest.fixture(scope="module")
def frame() -> pd.DataFrame:
    return make_frame()


@pytest.fixture(scope="module")
def values(frame: pd.DataFrame) -> dict[str, dict[str, Any]]:
    return baseline_values(frame, derive_flags(frame), GROUP_COLUMNS)


def _value(values: dict[str, dict[str, Any]], key: str) -> object:
    return values[key]["value"]


# --------------------------------------------------------------------------------------
# Keys and numbers on the hand-made frame
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("demography.respondents.count", 6),
        ("demography.gender.distribution.count.W", 3),
        ("demography.gender.distribution.n", 6),
        ("demography.level_gender.distribution.count.Gym2_D", 1),
        ("demography.language.distribution.count.en", 1),
        ("symptoms.combined.burdened.k", 3),
        ("symptoms.combined.both.k", 1),
        ("symptoms.combined.burdened.gym1_w.k", 2),
        ("symptoms.combined.burdened.gym1_w.n", 2),
        ("symptoms.combined.burdened.gym2_d.n", 1),
        ("symptoms.combined.burdened.diagnosed.k", 1),
        ("symptoms.combined.burdened.diagnosed.n", 2),
        ("symptoms.combined.burdened.not_diagnosed_no.k", 1),
        # "not diagnosed" includes "prefer not to answer", denominator everyone.
        ("symptoms.groups.burdened_not_diagnosed.k", 2),
        ("symptoms.groups.burdened_not_diagnosed.n", 6),
        ("symptoms.groups.burdened_not_diagnosed.w.k", 2),
        ("symptoms.phq9.severity.count.moderate", 1),
        ("symptoms.phq9.severity.count.severe", 1),
        ("symptoms.gad7.severity.count.severe", 1),
        ("symptoms.impairment.distribution.burdened.count.2", 2),
        ("symptoms.impairment.cutoff2.k", 3),
        ("symptoms.phq9_item9.cutoff1.k", 3),
        ("symptoms.phq9.cutoff10.depression_diagnosis.k", 1),
        ("symptoms.gad7.cutoff10.anxiety_diagnosis.k", 0),
        ("association.symptoms.category.count.severe", 3),
        ("association.symptoms.category.count.medium", 1),
        ("association.severe.diagnosis_status.count.diagnosed_treated", 1),
        ("association.severe.diagnosis_status.count.diagnosed_untreated", 0),
        ("association.severe.diagnosis_status.count.not_diagnosed", 1),
        ("association.severe.diagnosis_status.count.no_answer", 1),
        ("association.mildnone.diagnosis_status.count.diagnosed_untreated", 1),
        ("absences.absence.reported.k", 3),
        ("absences.days.distribution.n", 3),
        ("absences.days.distribution.count.FE01", 1),
        ("absences.days.distribution.burdened.count.none", 0),
        ("absences.days.distribution.nonburdened.count.none", 3),
        ("absences.days.distribution.burdened.n", 3),
        ("absences.days.6plus.k", 2),
        ("help.need.distribution.count.HJA", 4),
        ("help.need.distribution.burdened_not_diagnosed.count.HNEIN", 1),
        ("help.need.none.burdened_not_diagnosed.k", 1),
        ("help.need.sought.diagnosed.k", 2),
        ("help.source.fami.seekers.k", 1),
        ("help.source.fami.seekers.n", 4),
        ("help.source.niem.seekers.k", 1),
        ("help.source.psyo.seekers_burdened.k", 1),
        ("help.source.freu.seekers_nonburdened.k", 1),
        ("help.source_group.private.seekers.k", 2),
        ("help.source_group.other.seekers.k", 1),
        ("help.source_group.school.burdened_all.k", 1),
        ("help.source.schu.burdened_all.n", 3),
        ("diagnoses.diagnosis.distribution.count.NOANS", 2),
        ("diagnoses.treatment.any.diagnosed.k", 1),
        ("diagnoses.treatment.notrn.diagnosed.k", 1),
        ("diagnoses.treatment.medi.diagnosed.n", 2),
        ("diagnoses.type.angs.k", 1),
        ("resilience.res.total.n", 5),
        ("resilience.res.total.n_missing", 1),
        ("resilience.res.total.burdened.n", 3),
        ("burnout.sbi.total.n", 6),
        ("burnout.sbi.exhaustion.gym1.n", 3),
        ("stigma.stig.item1.burdened.n", 3),
        ("wishes.suggestion.reported.k", 1),
        ("wishes.suggestion.reported.n", 6),
    ],
)
def test_counts(values: dict[str, dict[str, Any]], key: str, expected: int) -> None:
    assert values[key] == {"kind": "count", "value": expected}


def test_statistics(values: dict[str, dict[str, Any]]) -> None:
    # RES sums 20, 25, 30, 22, 15 (one English response without a sum).
    assert values["resilience.res.total.mean"]["unrounded"] == pytest.approx(22.4)
    # Burdened: 20, 25, 15.
    assert values["resilience.res.total.burdened.mean"]["unrounded"] == 20
    assert values["resilience.res.total.burdened.sd"]["unrounded"] == pytest.approx(5)
    # STIG item 1 as the prototype holds it (already reversed): 5 to 10.
    item1 = "stigma.stig.item1"
    assert values[f"{item1}.mean"] == {
        "kind": "statistic",
        "value": 7.5,
        "decimals": 1,
        "unrounded": 7.5,
    }
    assert values[f"{item1}.sd"]["unrounded"] == pytest.approx(math.sqrt(3.5))
    # Median 7.5 shown without decimals: half-up.
    assert values[f"{item1}.median"]["value"] == 8
    assert values[f"{item1}.median"]["unrounded"] == 7.5
    # Burnout item 1 (column SBIQ0) on 1..6.
    assert values["burnout.sbi.item1.mean"]["unrounded"] == 3.5
    assert _value(values, "demography.age.summary.min") == 15
    assert _value(values, "demography.age.summary.max") == 20


def test_percentages(values: dict[str, dict[str, Any]]) -> None:
    assert values["symptoms.combined.burdened.pct"] == {
        "kind": "percent",
        "value": 50,
        "decimals": 0,
        "unrounded": 50.0,
        "numerator": 3,
        "denominator": 6,
    }
    assert values["help.source.fami.seekers.pct"]["unrounded"] == 25.0
    # An empty crosstab cell (no respondents in Gym3).
    assert values["symptoms.combined.burdened.gym3.pct"]["unrounded"] is None
    assert values["burnout.sbi.total.gym3_w.mean"]["value"] is None


def test_no_suffix_for_the_whole_school_and_aliases(
    values: dict[str, dict[str, Any]],
) -> None:
    assert "symptoms.combined.burdened..k" not in values
    assert {k.split(".")[1] for k in values if k.startswith("resilience.")} == {"res"}
    assert {k.split(".")[1] for k in values if k.startswith("stigma.")} == {"stig"}


def test_hand_made_document_is_comparable(
    values: dict[str, dict[str, Any]], tmp_path: Path
) -> None:
    document = {
        "header": {**header("abc1234", {"a.py": "0" * 16}, "test"), "dataset": "hm"},
        "values": values,
    }
    parse_expected(json.loads(render(document)), dataset="hm")
    (tmp_path / "hm.json").write_text(render(document), encoding="utf-8")
    (tmp_path / "known_deviations.yaml").write_text("deviations: []\n")
    assert expected_datasets(tmp_path, generator=PROTOTYPE_GENERATOR) == ("hm",)
    assert expected_datasets(tmp_path) == ()
    kwargs: dict[str, Any] = {
        "expected_dir": tmp_path,
        "deviations_file": tmp_path / "known_deviations.yaml",
    }
    assert_parity("hm", "help.source.fami.seekers.pct", 1 / 4, **kwargs)
    assert_parity("hm", "resilience.res.total.mean", 22.4, **kwargs)
    with pytest.raises(AssertionError):
        assert_parity("hm", "symptoms.combined.burdened.k", 2, **kwargs)


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def test_entries() -> None:
    assert percent_entry(69, 200)["value"] == 35  # half-up
    assert percent_entry(0, 0) == {
        "kind": "percent",
        "value": 0,
        "decimals": 0,
        "unrounded": None,
        "numerator": 0,
        "denominator": 0,
    }
    with pytest.raises(BaselineError):
        percent_entry(3, 2)
    assert statistic_entry(float("nan"), 1)["value"] is None
    assert statistic_entry(2.25, 1)["value"] == 2.3
    assert statistic_entry(13, 0)["value"] == 13


def test_a_key_computed_twice_must_agree() -> None:
    baseline = Baseline()
    baseline.count("a.b", 1)
    baseline.count("a.b", 1)
    with pytest.raises(BaselineError, match="twice"):
        baseline.count("a.b", 2)


def test_help_group_columns() -> None:
    prototype = {f"g{i}": list(codes) for i, codes in enumerate(SOURCE_GROUPS.values())}
    columns = help_group_columns(prototype)
    assert columns["private"] == "hg_g0"
    assert columns["nobody"] == "hg_g4"
    with pytest.raises(BaselineError):
        help_group_columns({**prototype, "g0": ["FAMI"]})


def test_check_bands() -> None:
    check_bands([("x", lo, hi) for _, lo, hi in PHQ9_BANDS], PHQ9_BANDS)
    with pytest.raises(BaselineError):
        check_bands([("x", 0, 5)], GAD7_BANDS)


def test_verify_flags(frame: pd.DataFrame) -> None:
    flags = derive_flags(frame)
    verify_flags(frame, frame.attrs["raw"], flags)
    with pytest.raises(BaselineError, match="seeker"):
        verify_flags(frame.drop(columns="seeker_x"), frame.attrs["raw"], flags)
    with pytest.raises(BaselineError, match="category"):
        verify_flags(frame.drop(columns="category_x"), frame.attrs["raw"], flags)


def test_compare_with_fixture() -> None:
    fixture = pd.DataFrame({"id": ["1", "2"], "ANGE2": ["TEXT", None]})
    compare_with_fixture(
        pd.DataFrame({"id": ["1", "2"], "ANGE2": ["x", None]}), fixture
    )
    with pytest.raises(BaselineError, match="ANGE2"):
        compare_with_fixture(
            pd.DataFrame({"id": ["1", "2"], "ANGE2": [None, "x"]}), fixture
        )
    with pytest.raises(BaselineError, match="id"):
        compare_with_fixture(
            pd.DataFrame({"id": ["1", "3"], "ANGE2": ["x", None]}), fixture
        )


# --------------------------------------------------------------------------------------
# The committed expected file
# --------------------------------------------------------------------------------------


def test_committed_file_is_the_prototype_baseline() -> None:
    assert expected_datasets(generator=PROTOTYPE_GENERATOR) == (DATASET,)
    assert DATASET not in expected_datasets(generator=LEGACY_GENERATOR)
    expected = load_expected(DATASET)
    assert expected.header["source"] == f"{DATASET}.csv"
    assert expected.generated_by.startswith("prototype scripts, ")
    assert not set(EXCLUDED) & set(expected)
    for value in expected.header.values():
        assert not str(value).startswith(("/", "~")), "absolute path in header"


def test_committed_file_values_reproduce_themselves() -> None:
    expected = load_expected(DATASET)
    deviations = load_known_deviations()
    for key, entry in expected.items():
        deviation = find_deviation(deviations, DATASET, key)
        if deviation is not None:
            # A recorded deviation says the new program differs from this file's
            # number; the file itself must still show the recorded legacy value.
            assert deviation.legacy == entry.value
            continue
        if entry.kind == "percent" and entry.denominator:
            assert entry.numerator is not None
            new: float | int | None = entry.numerator / entry.denominator
        else:
            new = entry.reference
        assert_parity(DATASET, key, new)


def test_committed_file_uses_aliases_and_codes_only() -> None:
    expected = load_expected(DATASET)
    domains = {key.split(".")[0] for key in expected}
    assert domains == {
        "absences",
        "association",
        "burnout",
        "demography",
        "diagnoses",
        "help",
        "resilience",
        "stigma",
        "symptoms",
        "wishes",
    }
    assert {k.split(".")[1] for k in expected.under("resilience")} == {"res"}
    assert {k.split(".")[1] for k in expected.under("stigma")} == {"stig"}


def test_committed_file_matches_the_fixture() -> None:
    fixture = pd.read_csv(FIXTURE, dtype=str, keep_default_na=False, na_values=[""])
    expected = load_expected(DATASET)
    assert expected.count("demography.respondents.count") == len(fixture)
    for column, metric in (
        ("DQSEX", "demography.gender.distribution"),
        ("DQSTUFE", "demography.level.distribution"),
        ("DIAGQ0", "diagnoses.diagnosis.distribution"),
        ("HELPNEED", "help.need.distribution"),
    ):
        for code, count in fixture[column].value_counts().items():
            assert expected.count(f"{metric}.count.{code}") == count, (column, code)
    assert expected.count("resilience.res.total.n_missing") == int(
        (fixture["startlanguage"] == "en").sum()
    )


@pytest.mark.skipif(not DENYLIST.is_file(), reason="needs the local denylist")
def test_committed_file_passes_the_name_check() -> None:
    terms = name_check.load_denylist(DENYLIST)
    for path in (
        EXPECTED_DIR / f"{DATASET}.json",
        REPO_ROOT / "tools" / "prototype_baseline.py",
        Path(__file__),
    ):
        assert name_check.scan_file(path, terms) == [], path.name
