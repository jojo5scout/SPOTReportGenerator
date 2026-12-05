"""The synthetic import tool, on a hand-made source (the real one is not in the repo).

The source is built from spec 2026.2 with one valid answer per column; free-text cells
hold a placeholder that must never reach the output. Assertions contain counts only.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd
import pytest

from spot_report.ingest import read_csv_responses
from spot_report.questionnaire import QuestionKind, QuestionnaireSpec, load_spec
from tools.import_synthetic import (
    FREE_TEXT_TOKEN,
    SMALL_NAME,
    SMALL_SCHOOL_QUOTAS,
    build_fixtures,
    full_name,
    main,
    replace_free_text,
    source_findings,
)

SPEC = load_spec("2026.2")
SECRET = "some placeholder, with comma"
LEVELS = ("Gym1", "Gym2", "Gym3", "Gym4")
GENDERS = ("M", "W", "D")
PER_CELL = 14
HEADINGS = [q.code for q in SPEC.questions if q.required]


def _answer(code: str, spec: QuestionnaireSpec) -> str:
    """One valid, non-empty answer for a column of the spec."""
    question = spec.question(code)
    match question.kind:
        case QuestionKind.SINGLE_CHOICE:
            return question.codes[0]
        case QuestionKind.NUMERIC:
            return str(question.min_value)
        case QuestionKind.MULTI_SELECT_OPTION:
            return question.selected or "Y"
        case QuestionKind.FREE_TEXT:
            return SECRET
        case _:
            return "1980-01-01 00:00:00" if code == "submitdate" else "x"


HELP_OTHER = "HELPALL[other]"
HELP_OTHER_ROW = 2  # position in its cell of the only response with HELPALL[other]
HELP_OTHER_CELL = ("Gym4", "M")


def make_source(path: Path, *, free_text_every: int = 2) -> Path:
    """14 responses in each of the 12 level x gender cells, every second with texts.

    ``HELPALL[other]`` is filled in one response only, the second of ``Gym4 x M``, which
    the small school keeps (it needs exactly one).
    """
    rows = []
    number = 0
    for level in LEVELS:
        for gender in GENDERS:
            for _ in range(PER_CELL):
                number += 1
                row = {code: _answer(code, SPEC) for code in HEADINGS}
                row["id"] = str(number)
                row["DQSTUFE"], row["DQSEX"] = level, gender
                row["startlanguage"] = "de"
                # The first response of each cell has the "prefer not to answer" codes
                # of the two yes/no/no-answer questions (needed by the small school).
                if number % PER_CELL == 1:
                    row["DIAGQ0"] = SPEC.no_answer_code("DIAGQ0") or ""
                    row["HELPNEED"] = SPEC.no_answer_code("HELPNEED") or ""
                for code in SPEC.free_text_columns:
                    if number % free_text_every:
                        row[code] = ""
                in_cell = (number - 1) % PER_CELL + 1
                if (level, gender) != HELP_OTHER_CELL or in_cell != HELP_OTHER_ROW:
                    row[HELP_OTHER] = ""
                else:
                    row[HELP_OTHER] = SECRET
                rows.append(row)
    return write_rows(path, HEADINGS, rows)


def write_rows(path: Path, headings: list[str], rows: list[dict[str, str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headings)
        writer.writerows([row.get(h, "") for h in headings] for row in rows)
    return path


@pytest.fixture
def source(tmp_path: Path) -> Path:
    return make_source(tmp_path / "source.csv")


def test_hand_made_source_has_no_findings(source: Path) -> None:
    responses = read_csv_responses(source, SPEC)
    assert source_findings(responses, SPEC) == []
    assert len(responses) == len(LEVELS) * len(GENDERS) * PER_CELL


def test_free_text_becomes_the_token_and_fill_counts_stay(source: Path) -> None:
    before = read_csv_responses(source, SPEC)
    after = replace_free_text(before, SPEC)
    for code in SPEC.free_text_columns:
        assert int(before[code].notna().sum()) > 0
        assert after[code].notna().sum() == before[code].notna().sum()
        assert set(after[code].dropna()) == {FREE_TEXT_TOKEN}
    other = [c for c in before.columns if c not in SPEC.free_text_columns]
    assert before[other].equals(after[other])


def test_written_fixtures_have_no_text_and_the_limesurvey_layout(
    source: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(source), "--output-dir", str(out)]) == 0
    name = full_name(len(LEVELS) * len(GENDERS) * PER_CELL)
    assert sorted(p.name for p in out.iterdir()) == sorted([name, SMALL_NAME])
    for path in out.iterdir():
        raw = path.read_bytes()
        assert SECRET.encode() not in raw
        assert not raw.startswith(b"\xef\xbb\xbf")
        assert b"\r" not in raw
        assert b'"' not in raw  # nothing needs quoting once the texts are gone
        assert raw.endswith(b"\n")
        assert len({line.count(b",") for line in raw.splitlines()}) == 1
        assert raw.splitlines()[0].decode().split(",") == HEADINGS
    full = read_csv_responses(out / name, SPEC)
    original = read_csv_responses(source, SPEC)
    assert full.drop(columns=list(SPEC.free_text_columns)).equals(
        original.drop(columns=list(SPEC.free_text_columns))
    )
    for code in SPEC.free_text_columns:
        assert full[code].notna().sum() == original[code].notna().sum()


def test_small_school_follows_the_quotas(source: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(source), "--output-dir", str(out)]) == 0
    small = read_csv_responses(out / SMALL_NAME, SPEC)
    counts = small.groupby(["DQSTUFE", "DQSEX"]).size().to_dict()
    for cell, quota in SMALL_SCHOOL_QUOTAS.items():
        assert counts.get(cell, 0) == quota
    assert small["id"].is_unique
    # first k of a cell, in file order: ids 1..k of the first cell
    assert small["id"].is_monotonic_increasing


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("unknown_heading", "headings are not codes"),
        ("invalid_code", "invalid_code: DQSEX"),
        ("out_of_range", "out_of_range: DQAGE"),
        ("invalid_marker", "invalid_marker: HELPALL[FAMI]"),
        ("bad_metadata", "metadata_not_a_token: seed"),
        ("missing_column", "missing_column: ANGE1"),
    ],
)
def test_bad_sources_are_rejected_without_values(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    mutation: str,
    expected: str,
) -> None:
    frame = pd.read_csv(make_source(tmp_path / "ok.csv"), dtype=str).fillna("")
    secret = "leaky value"
    match mutation:
        case "unknown_heading":
            frame["Question text with spaces"] = "1"
        case "invalid_code":
            frame.loc[0, "DQSEX"] = secret
        case "out_of_range":
            frame.loc[0, "DQAGE"] = "99"
        case "invalid_marker":
            frame.loc[0, "HELPALL[FAMI]"] = secret
        case "bad_metadata":
            frame.loc[0, "seed"] = "a value with spaces"
        case "missing_column":
            frame = frame.drop(columns=["ANGE1"])
    bad = tmp_path / "bad.csv"
    frame.to_csv(bad, index=False, lineterminator="\n")
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(bad), "--output-dir", str(out)]) == 1
    err = capsys.readouterr().err
    assert expected in err
    assert secret not in err
    assert "Question text" not in err
    assert list(out.iterdir()) == []  # nothing written


def test_unreadable_source_is_exit_code_2(tmp_path: Path) -> None:
    assert main([str(tmp_path / "missing.csv"), "--output-dir", str(tmp_path)]) == 2


def test_source_with_too_few_rows_for_a_quota_is_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.read_csv(make_source(tmp_path / "ok.csv"), dtype=str).fillna("")
    thin = frame[~((frame.DQSTUFE == "Gym1") & (frame.DQSEX == "W"))]
    path = tmp_path / "thin.csv"
    thin.to_csv(path, index=False, lineterminator="\n")
    assert main([str(path), "--output-dir", str(tmp_path)]) == 1
    assert "Gym1 x W" in capsys.readouterr().err


def test_small_school_needs_prefer_not_to_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    frame = pd.read_csv(make_source(tmp_path / "ok.csv"), dtype=str).fillna("")
    frame["HELPNEED"] = SPEC.question("HELPNEED").codes[0]
    path = tmp_path / "no_hnoan.csv"
    frame.to_csv(path, index=False, lineterminator="\n")
    assert main([str(path), "--output-dir", str(tmp_path)]) == 1
    assert "HELPNEED" in capsys.readouterr().err


@pytest.mark.parametrize("filled", [0, 2])
def test_small_school_needs_exactly_one_help_other(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], filled: int
) -> None:
    frame = pd.read_csv(make_source(tmp_path / "ok.csv"), dtype=str).fillna("")
    level, gender = HELP_OTHER_CELL
    cell = (frame["DQSTUFE"] == level) & (frame["DQSEX"] == gender)
    rows = frame.index[cell][:filled]
    frame[HELP_OTHER] = ""
    frame.loc[rows, HELP_OTHER] = SECRET
    path = tmp_path / "help_other.csv"
    frame.to_csv(path, index=False, lineterminator="\n")
    assert main([str(path), "--output-dir", str(tmp_path)]) == 1
    assert HELP_OTHER in capsys.readouterr().err


def test_small_school_has_one_help_other(source: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(source), "--output-dir", str(out)]) == 0
    small = read_csv_responses(out / SMALL_NAME, SPEC)
    assert int(small[HELP_OTHER].notna().sum()) == 1


def test_check_mode_writes_nothing_and_detects_stale_fixtures(
    source: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(source), "--check", "--output-dir", str(out)]) == 1  # missing
    assert list(out.iterdir()) == []

    assert main([str(source), "--output-dir", str(out)]) == 0
    assert main([str(source), "--check", "--output-dir", str(out)]) == 0

    small = out / SMALL_NAME
    small.write_bytes(small.read_bytes() + b"\n")
    capsys.readouterr()
    assert main([str(source), "--check", "--output-dir", str(out)]) == 1
    assert SMALL_NAME in capsys.readouterr().err


def test_check_mode_fails_when_the_source_changes(source: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assert main([str(source), "--output-dir", str(out)]) == 0
    frame = pd.read_csv(source, dtype=str).fillna("")
    frame.loc[0, "DQAGE"] = "17"
    changed = tmp_path / "changed.csv"
    frame.to_csv(changed, index=False, lineterminator="\n")
    assert main([str(changed), "--check", "--output-dir", str(out)]) == 1


def test_build_is_deterministic(source: Path) -> None:
    assert build_fixtures(source) == build_fixtures(source)
