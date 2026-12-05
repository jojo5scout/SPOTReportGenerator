"""Turn a synthetic survey export into the fixtures for questionnaire 2026.2 (R55).

The source is a fully synthetic LimeSurvey CSV (ADR 0005 Q4); its path is a command-line
argument and is never stored in the repository. The source file is never copied as
is. The tool

1. reads it with the production reader and checks it against spec 2026.2: every heading
   is a column code of the spec, every cell of a questionnaire column is a code or a
   number the spec allows (``spot_report.ingest.validate``), metadata cells are short
   tokens without whitespace;
2. replaces every filled free-text cell (``HELPALL[other]``, ``DIAGQ1[other]``,
   ``DIAGQ3[other]``, ``ANGE2``) by the token ``TEXT``, so that fill counts stay and no
   text survives;
3. writes ``synthetic_2026_2_<n>.csv`` (all ``n`` responses) and
   ``synthetic_2026_2_small.csv`` in the LimeSurvey CSV format of
   ``tools/make_csv_fixtures.py``: UTF-8 without BOM, comma, LF, empty cells empty.

Small-school fixture
--------------------
It is derived from the full data by a fixed rule, with no randomness and no edited
cell: for every school level x gender cell (``SMALL_SCHOOL_QUOTAS``) the first ``k``
responses of that cell in file order are kept, in file order. The quotas give cells
with 10 or more, 5 to 9, 1 to 4 and 0 respondents, a "diverse" group below 10, a
whole school of at least 10 respondents and exactly one filled ``HELPALL[other]`` (the
help source "other" with a count below 5). The tool refuses to write the fixture if the
source has too few rows for a quota, if the result lacks a "prefer not to answer"
answer in ``DIAGQ0`` or ``HELPNEED`` (the codes of the spec) or if it does not have
exactly one filled ``HELPALL[other]``.

Usage::

    uv run python tools/import_synthetic.py <source.csv>            # write fixtures
    uv run python tools/import_synthetic.py <source.csv> --check    # compare only

``--check`` writes nothing and fails (exit code 1) if the source has findings or if a
committed fixture differs from what the tool would write. Exit code 2: the source
cannot be read. Messages contain file names, column codes and counts, never cell values.
This tool is not run in CI, the unit tests use a hand-made file.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import pandas as pd

from spot_report.ingest import ReadError, read_csv_responses, validate
from spot_report.questionnaire import QuestionnaireSpec, load_spec

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures"

SPEC_VERSION = "2026.2"
FREE_TEXT_TOKEN = "TEXT"
SMALL_NAME = "synthetic_2026_2_small.csv"

LEVEL_COLUMN = "DQSTUFE"
GENDER_COLUMN = "DQSEX"
DIAGNOSIS_COLUMN = "DIAGQ0"
HELP_NEED_COLUMN = "HELPNEED"
HELP_OTHER_COLUMN = "HELPALL[other]"

# Respondents kept per (school level, gender) cell of the small-school fixture.
# Cell sizes: 10 or more (Gym1 W, Gym2 W, Gym4 M), 5 to 9 (Gym1 M, Gym2 M, Gym3 W),
# 1 to 4 (Gym1 D, Gym3 M, Gym3 D, Gym4 D), 0 (Gym2 D, Gym4 W); 63 in total, 5 of them
# diverse. The 12 responses of Gym4 M include the only filled HELPALL[other] among the
# kept rows of the 600-response source.
SMALL_SCHOOL_QUOTAS: Mapping[tuple[str, str], int] = {
    ("Gym1", "M"): 9,
    ("Gym1", "W"): 12,
    ("Gym1", "D"): 1,
    ("Gym2", "M"): 6,
    ("Gym2", "W"): 10,
    ("Gym2", "D"): 0,
    ("Gym3", "M"): 3,
    ("Gym3", "W"): 6,
    ("Gym3", "D"): 2,
    ("Gym4", "M"): 12,
    ("Gym4", "W"): 0,
    ("Gym4", "D"): 2,
}
MIN_SCHOOL_SIZE = 10  # privacy rule 1: no report below 10 respondents

# Metadata cells (other than the id and the language column) are short code-like tokens
# or a LimeSurvey timestamp (the survey's dummy timestamp when it is not date-stamped).
METADATA_TOKEN = re.compile(r"\S{1,20}|\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")


class ImportProblem(ValueError):
    """The source has findings or cannot yield the fixtures (message: no values)."""


class UnreadableSource(ImportProblem):
    """The source file cannot be read as a LimeSurvey CSV."""


def full_name(responses: int) -> str:
    """File name of the fixture with all responses of the source."""
    return f"synthetic_2026_2_{responses}.csv"


# --- checks and transformation -------------------------------------------------------


def source_findings(responses: pd.DataFrame, spec: QuestionnaireSpec) -> list[str]:
    """Problems of a source table: column codes, positions and counts only."""
    problems: list[str] = []
    known = set(spec.known_columns)
    unknown = [i + 1 for i, c in enumerate(responses.columns) if c not in known]
    if unknown:
        problems.append(f"{len(unknown)} headings are not codes of the spec: {unknown}")
    if responses.empty:
        problems.append("no responses")
    problems.extend(
        f"{finding.rule.value}: {finding.column} ({finding.count})"
        for finding in validate(responses, spec)
    )
    checked = {spec.response_id}
    if spec.language is not None:
        checked.add(spec.language.column)
    for code in spec.metadata_columns:
        if code in checked or code not in responses.columns:
            continue
        cells = responses[code].dropna().astype("string")
        bad = int((~cells.str.fullmatch(METADATA_TOKEN)).sum())
        if bad:
            problems.append(f"metadata_not_a_token: {code} ({bad})")
    return problems


def replace_free_text(responses: pd.DataFrame, spec: QuestionnaireSpec) -> pd.DataFrame:
    """A copy in which every filled free-text cell holds the token."""
    result = responses.copy()
    for code in spec.free_text_columns:
        if code in result.columns:
            filled = result[code].notna()
            result[code] = result[code].mask(filled, FREE_TEXT_TOKEN)
    return result


def derive_small_school(
    responses: pd.DataFrame,
    spec: QuestionnaireSpec,
    quotas: Mapping[tuple[str, str], int] = SMALL_SCHOOL_QUOTAS,
) -> pd.DataFrame:
    """The first ``k`` responses of every level x gender cell, in file order."""
    keep: list[int] = []
    for (level, gender), quota in quotas.items():
        rows = responses.index[
            (responses[LEVEL_COLUMN] == level) & (responses[GENDER_COLUMN] == gender)
        ]
        if len(rows) < quota:
            raise ImportProblem(
                f"cell {level} x {gender}: {len(rows)} responses, quota is {quota}"
            )
        keep.extend(rows[:quota])
    small = responses.loc[sorted(keep)].reset_index(drop=True)
    problems = small_school_findings(small, spec)
    if problems:
        raise ImportProblem("; ".join(problems))
    return small


def small_school_findings(small: pd.DataFrame, spec: QuestionnaireSpec) -> list[str]:
    """What the small-school fixture must contain besides its cell sizes."""
    problems: list[str] = []
    if len(small) < MIN_SCHOOL_SIZE:
        problems.append(f"small school has {len(small)} responses")
    for code in (DIAGNOSIS_COLUMN, HELP_NEED_COLUMN):
        no_answer = spec.no_answer_code(code)
        if no_answer is None or not (small[code] == no_answer).any():
            problems.append(f"no 'prefer not to answer' answer in {code}")
    other = int(small[HELP_OTHER_COLUMN].notna().sum())
    if other != 1:
        problems.append(f"{HELP_OTHER_COLUMN} filled in {other} responses, not 1")
    return problems


def to_csv_bytes(responses: pd.DataFrame) -> bytes:
    """LimeSurvey-style CSV: UTF-8, comma, LF, empty cells empty, heading row first."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(list(responses.columns))
    text = responses.astype("string").fillna("")
    writer.writerows(text.itertuples(index=False, name=None))
    return buffer.getvalue().encode("utf-8")


def build_fixtures(source: Path) -> dict[str, bytes]:
    """File name -> content of both fixtures. Raises on any finding."""
    spec = load_spec(SPEC_VERSION)
    try:
        responses = read_csv_responses(source, spec)
    except ReadError as exc:
        raise UnreadableSource(exc.reason) from None
    problems = source_findings(responses, spec)
    if problems:
        raise ImportProblem("source has findings: " + "; ".join(problems))
    clean = replace_free_text(responses, spec)
    return {
        full_name(len(clean)): to_csv_bytes(clean),
        SMALL_NAME: to_csv_bytes(derive_small_school(clean, spec)),
    }


# --- command line --------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("source", type=Path, help="synthetic LimeSurvey CSV export")
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing, fail if the source has findings or a fixture differs",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=FIXTURE_DIR,
        help="fixture folder (default: tests/fixtures)",
    )
    args = parser.parse_args(argv)

    try:
        fixtures = build_fixtures(args.source)
    except UnreadableSource as exc:
        print(f"error: source cannot be read: {exc}", file=sys.stderr)
        return 2
    except ImportProblem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    stale = []
    for name, content in fixtures.items():
        target = args.output_dir / name
        if args.check:
            if not target.is_file() or target.read_bytes() != content:
                stale.append(name)
        else:
            target.write_bytes(content)
            print(f"wrote {name}")
    if stale:
        print(f"out of date or missing: {stale}", file=sys.stderr)
        return 1
    if args.check:
        print("fixtures are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
