"""Every dataset in tests/fixtures/ is a synthetic, code-only response table.

The tests are parametrised over the files present, so a new fixture is checked as soon
as it is added. Assertion messages contain counts and column codes only, never cell
values.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from spot_report.ingest import read_responses, validate
from spot_report.questionnaire import load_spec

FIXTURE_DIR = Path(__file__).parent / "fixtures"
FIXTURE_SUFFIXES = frozenset({".xlsx", ".csv"})
FIXTURES = sorted(
    p for p in FIXTURE_DIR.iterdir() if p.suffix.lower() in FIXTURE_SUFFIXES
)

# The questionnaire version of each fixture; files not listed use DEFAULT_VERSION.
DEFAULT_VERSION = "2026.1"
FULL_2026_2 = "synthetic_2026_2_600.csv"
SMALL_2026_2 = "synthetic_2026_2_small.csv"
FIXTURE_VERSIONS = {FULL_2026_2: "2026.2", SMALL_2026_2: "2026.2"}
FIXTURES_2026_2 = [p for p in FIXTURES if FIXTURE_VERSIONS.get(p.name) == "2026.2"]
# The token that replaces every filled free-text cell (tools/import_synthetic.py).
FREE_TEXT_TOKEN = "TEXT"
# Metadata columns may hold a LimeSurvey timestamp (with a space).
TIMESTAMP_COLUMNS = ("submitdate", "startdate", "datestamp")
TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")

# A question code such as `DQAGE` or `PHQ9[PHQQ1]`: no spaces, no sentences.
HEADING_CODE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\[[A-Za-z0-9_]+\])?")
# Answer codes are numbers, ISO dates or short tokens; texts would be longer.
MAX_CODE_LENGTH = 20


def load_fixture(path: Path) -> pd.DataFrame:
    """Load a fixture with the production reader (LimeSurvey CSV format or XLSX)."""
    spec = load_spec(FIXTURE_VERSIONS.get(path.name, DEFAULT_VERSION))
    return read_responses(path, path.suffix.lower().lstrip("."), spec)


def load_raw(path: Path) -> pd.DataFrame:
    """Every cell as text, exactly as written (no stripping, no NA inference)."""
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    return pd.read_excel(path, dtype=str)


def test_fixtures_are_present() -> None:
    assert FIXTURES, "no fixture files found in tests/fixtures/"


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_loads_and_is_not_empty(path: Path) -> None:
    df = load_fixture(path)
    assert len(df) > 0
    assert len(df.columns) > 0


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_headings_are_question_codes(path: Path) -> None:
    df = load_raw(path)
    not_codes = [
        i for i, c in enumerate(df.columns) if not HEADING_CODE.fullmatch(str(c))
    ]
    assert not_codes == [], f"headings at positions {not_codes} are not codes"
    assert df.columns.is_unique


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_cells_are_codes_not_texts(path: Path) -> None:
    df = load_fixture(path)
    for column in df.columns:
        values = df[column].dropna()
        if pd.api.types.is_numeric_dtype(values):
            continue
        as_text = values.astype(str)
        if column in TIMESTAMP_COLUMNS:
            as_text = as_text[~as_text.str.fullmatch(TIMESTAMP)]
        too_long = int((as_text.str.len() > MAX_CODE_LENGTH).sum())
        with_space = int(as_text.str.contains(r"\s", regex=True).sum())
        assert too_long == 0, f"{column}: {too_long} cells longer than a code"
        assert with_space == 0, f"{column}: {with_space} cells contain whitespace"


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_response_ids_are_unique(path: Path) -> None:
    df = load_fixture(path)
    assert "id" in df.columns
    assert df["id"].is_unique


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name)
def test_fixture_cells_have_no_surrounding_whitespace(path: Path) -> None:
    # The reader strips cells, so check the files as written.
    df = load_raw(path)
    for column in df.columns:
        values = df[column].dropna()
        padded = int((values != values.str.strip()).sum())
        assert padded == 0, f"{column}: {padded} cells with surrounding whitespace"


# --- fixtures for questionnaire 2026.2 (R55) -----------------------------------------


def test_2026_2_fixtures_are_present() -> None:
    assert [p.name for p in FIXTURES_2026_2] == [FULL_2026_2, SMALL_2026_2]


@pytest.mark.parametrize("path", FIXTURES_2026_2, ids=lambda p: p.name)
def test_2026_2_fixture_validates_without_findings(path: Path) -> None:
    spec = load_spec("2026.2")
    df = load_fixture(path)
    assert validate(df, spec) == ()
    unknown = [c for c in df.columns if c not in spec.known_columns]
    assert unknown == []
    missing = [c for c in spec.required_columns if c not in df.columns]
    assert missing == []


@pytest.mark.parametrize("path", FIXTURES_2026_2, ids=lambda p: p.name)
def test_2026_2_fixture_free_texts_are_only_the_token(path: Path) -> None:
    spec = load_spec("2026.2")
    df = load_fixture(path)
    for code in spec.free_text_columns:
        assert set(df[code].dropna()) <= {FREE_TEXT_TOKEN}, code


@pytest.mark.parametrize("path", FIXTURES_2026_2, ids=lambda p: p.name)
def test_2026_2_fixture_respects_the_display_conditions(path: Path) -> None:
    spec = load_spec("2026.2")
    df = load_fixture(path)
    diagnosed = df["DIAGQ0"] == "Ja"
    helped = df["HELPNEED"] == "HJA"
    absent = df["FEHLTAGQ0"] == "FEJA"
    german = df["startlanguage"] == "de"
    shown = {
        "DIAGQ1": diagnosed,
        "DIAGQ3": diagnosed,
        "HELPALL": helped,
    }
    for group, condition in shown.items():
        for code in (
            *(q.code for q in spec.multi_select_options(group)),
            f"{group}[other]",
        ):
            assert df.loc[~condition, code].isna().all(), code
    assert df.loc[~absent, "FEHLTAGQ1"].isna().all()
    assert df.loc[absent, "FEHLTAGQ1"].notna().all()
    for code in spec.scale("RES").columns:
        assert df.loc[~german, code].isna().all(), code
        assert df.loc[german, code].notna().all(), code


def test_600_fixture_has_600_unique_responses() -> None:
    df = load_fixture(FIXTURE_DIR / FULL_2026_2)
    assert len(df) == 600
    assert df["id"].is_unique


def test_small_school_fixture_has_the_designed_cells() -> None:
    df = load_fixture(FIXTURE_DIR / SMALL_2026_2)
    spec = load_spec("2026.2")
    # Whole school: at least 10 respondents (privacy rule 1), but a small sample.
    assert 30 <= len(df) <= 70
    assert df["id"].is_unique
    levels = spec.question("DQSTUFE").codes
    genders = spec.question("DQSEX").codes
    cells = (
        pd.crosstab(df["DQSTUFE"], df["DQSEX"])
        .reindex(index=list(levels), columns=list(genders), fill_value=0)
        .stack()
    )
    assert len(cells) == len(levels) * len(genders)
    assert int((cells == 0).sum()) >= 1  # level x gender cells without respondents
    assert int(cells.between(1, 4).sum()) >= 1  # cells shown as "<5"
    assert int(cells.between(5, 9).sum()) >= 1
    assert int((cells < 10).sum()) >= 1  # below the group size of privacy rule 1
    assert int((cells >= 10).sum()) >= 1  # and cells that reach it
    # The "diverse" group exists but is below 10.
    diverse = int((df["DQSEX"] == "D").sum())
    assert 1 <= diverse < 10
    # "Prefer not to answer" answers.
    assert int((df["DIAGQ0"] == spec.no_answer_code("DIAGQ0")).sum()) >= 1
    assert int((df["HELPNEED"] == spec.no_answer_code("HELPNEED")).sum()) >= 1
    # Exactly one filled HELPALL[other]: the help source "other" with a count of 1 to 4.
    assert int(df["HELPALL[other]"].notna().sum()) == 1
