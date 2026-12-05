"""Generate the prototype baseline for questionnaire 2026.2 (roadmap R58).

Runs the data preparation of the report v3 prototype scripts on the synthetic
600-response dataset and writes the numbers its number script prints to
``tests/fixtures/expected/synthetic_2026_2_600.json`` (ADR 0005 §3.18), in the format of
the legacy baseline (``tools/legacy_baseline.py``, ``tests/fixtures/README.md``), so
``tests/parity.py`` compares with it unchanged.

This script is **not** run in CI. The test suite imports only its pure helpers, which
need nothing but pandas; the prototype is imported only by :func:`main`. Running it
needs the folder with the two prototype scripts (from the private content pack;
read-only: nothing in it is changed or written, not even bytecode caches), the synthetic
source CSV the fixture was imported from (``tools/import_synthetic.py``) and an
environment with pandas, NumPy and matplotlib (the prototype imports matplotlib). From
the repository root:

.. code-block:: bash

    uv venv --python 3.12 /tmp/proto-env
    VIRTUAL_ENV=/tmp/proto-env uv pip install pandas numpy matplotlib
    /tmp/proto-env/bin/python tools/prototype_baseline.py <prototype-dir> <source.csv> \
        tests/fixtures/expected                    # write the file
    /tmp/proto-env/bin/python tools/prototype_baseline.py <prototype-dir> <source.csv> \
        tests/fixtures/expected --check            # fail if it is out of date

How the numbers are obtained:

* The prototype's own loading and scoring run unchanged (``load_data`` of its chart
  module): exclusion of incomplete responses, sums, cut-offs, severity bands, STIG items
  1 and 3 reversed, SBI sums, the RES sum of the German version, help-source flags and
  groups, the diagnosis flag. Paths are command-line arguments and never stored.
* From that frame the tool computes, unrounded, the numbers the number script prints,
  with the same masks and denominators (including its habit of dividing by whole groups
  that contain missing answers: reproduced, not corrected), plus the group shares of
  figures 1 to 3 of the chart module, which the number script does not print.
* Simple flags whose prototype column name is not English (burden flag, absence, help
  answers, treatment, suggestion, combined symptom category) are recomputed with the
  prototype's exact expression, and :func:`verify_flags` checks that each equals one of
  the prototype's own derived columns.
* The source CSV must equal the committed fixture except for the free-text cells, which
  the fixture replaces by a token (:func:`compare_with_fixture`); the numbers are
  therefore those of the fixture.
* ``--verify`` additionally runs the number script itself with its output discarded and
  checks that every count, fraction and mean it formats is in the baseline or belongs to
  a group listed in ``EXCLUDED``.

Never stored: texts and labels, anything derived from the free-text answers (the wish
categories and their assignment rules are not even run), reference values and display
thresholds of the prototype's configuration, and the groups in ``EXCLUDED``.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import io
import json
import math
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from types import ModuleType
from typing import Any

import pandas as pd

SCHEMA_VERSION = 1
DATASET = "synthetic_2026_2_600"
GENERATOR = "tools/prototype_baseline.py"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURE = REPO_ROOT / "tests" / "fixtures" / f"{DATASET}.csv"

#: The two prototype modules: data preparation and scoring, and the printed numbers.
DATA_MODULE = "make_charts"
PRINT_MODULE = "compute_numbers"
PROTOTYPE_FILES: tuple[str, ...] = (f"{PRINT_MODULE}.py", f"{DATA_MODULE}.py")

KIND_COUNT = "count"
KIND_PERCENT = "percent"
KIND_STATISTIC = "statistic"

#: Decimals the prototype shows: percentages as integers, means and SDs with one
#: decimal, medians of scales without decimals; the age summary as printed.
PERCENT_DECIMALS = 0
MEAN_DECIMALS = 1
MEDIAN_DECIMALS = 0

# --------------------------------------------------------------------------------------
# Codes of questionnaire 2026.2 (the spec's codes; the tool does not load the spec, so
# that it runs in the prototype's environment)
# --------------------------------------------------------------------------------------

GENDERS: tuple[str, ...] = ("M", "W", "D")
#: Genders of the prototype's crosstabs (no "diverse" column).
CROSSTAB_GENDERS: tuple[str, ...] = ("W", "M")
LEVELS: tuple[str, ...] = ("Gym1", "Gym2", "Gym3", "Gym4")
LANGUAGES: tuple[str, ...] = ("de", "en")

#: Severity bands: category code of ``features.py`` and the score range of the band.
PHQ9_BANDS: tuple[tuple[str, int, int], ...] = (
    ("minimal", 0, 4),
    ("mild", 5, 9),
    ("moderate", 10, 14),
    ("moderately_severe", 15, 19),
    ("severe", 20, 27),
)
GAD7_BANDS: tuple[tuple[str, int, int], ...] = (
    ("minimal", 0, 4),
    ("mild", 5, 9),
    ("moderate", 10, 14),
    ("severe", 15, 21),
)
SYMPTOM_CATEGORIES: tuple[str, ...] = ("mildnone", "medium", "severe")
#: Lowest score of the "mild" band of both scales (the prototype's combined grouping).
MEDIUM_FROM = 5
ANSWERS_0_3: tuple[int, ...] = (0, 1, 2, 3)

DIAGNOSIS = "DIAGQ0"
DIAGNOSIS_CODES: tuple[str, ...] = ("Ja", "Nein", "NOANS")
YES, NO, NO_ANSWER = DIAGNOSIS_CODES
DIAGNOSIS_TYPES: tuple[str, ...] = (
    "DEPR",
    "ANGS",
    "ESST",
    "ADHS",
    "PTBS",
    "BIPO",
    "PSYC",
    "BORD",
    "other",
)
DEPRESSION, ANXIETY = "DEPR", "ANGS"
TREATMENT_NONE = "NOTRN"
#: Treatment options that count as "in treatment" in the prototype.
TREATMENTS: tuple[str, ...] = ("MEDI", "THER", "other")

ABSENCE, ABSENCE_YES = "FEHLTAGQ0", "FEJA"
ABSENCE_DAYS = "FEHLTAGQ1"
DAY_CODES: tuple[str, ...] = ("FE01", "FE03", "FE06", "FE11", "FE20")
SIX_PLUS: tuple[str, ...] = ("FE06", "FE11", "FE20")

HELP_NEED = "HELPNEED"
HELP_CODES: tuple[str, ...] = ("HJA", "HNEIN", "HNOAN")
HELP_YES, HELP_NO, _HELP_NO_ANSWER = HELP_CODES
#: The ten options of ``HELPALL`` in spec order, and its free-text "other".
HELP_OPTIONS: tuple[str, ...] = (
    "FAMI",
    "FREU",
    "HAUS",
    "SCHU",
    "LEHR",
    "PSYO",
    "PSYA",
    "BERA",
    "NIEM",
    "SOZI",
)
HELP_NONE = "NIEM"
SOURCE_GROUPS: Mapping[str, tuple[str, ...]] = {
    "private": ("FAMI", "FREU"),
    "school": ("SCHU", "SOZI", "LEHR"),
    "professional": ("HAUS", "PSYO", "PSYA", "BERA"),
    "other": ("other",),
    "nobody": ("NIEM",),
}

SUGGESTION, SUGGESTION_YES = "ANGE1", "Ja"
IMPAIRMENT = "SIPHQ"
AGE = "DQAGE"
LANGUAGE = "startlanguage"
FREE_TEXT: tuple[str, ...] = (
    "HELPALL[other]",
    "DIAGQ1[other]",
    "DIAGQ3[other]",
    "ANGE2",
)

SBI_ITEMS: tuple[str, ...] = tuple(f"SBI[SBIQ{i}]" for i in range(9))
SBI_EXHAUSTION: tuple[str, ...] = tuple(f"SBI[SBIQ{i}]" for i in (0, 3, 6, 8))
SBI_CYNICISM: tuple[str, ...] = tuple(f"SBI[SBIQ{i}]" for i in (1, 2, 4, 5, 7))
STIG_ITEMS: tuple[str, ...] = tuple(f"StigmaQ{i}" for i in range(1, 6))

# Columns of the prototype's derived frame read by name (English or code-like names).
PHQ, GAD = "phq", "gad"
PHQ_CUTOFF, GAD_CUTOFF = "phq10", "gad10"
PHQ_BAND, GAD_BAND = "phq_band", "gad_band"
ITEM9 = "item9"
DIAGNOSED = "diag"
RES_TOTAL, RES_COMPLETE = "res_total", "res_complete"
#: SBI scale columns of the prototype and the scale names of the metric ids.
SBI_SCALES: Mapping[str, str] = {
    "exhaustion": "sbi_exh",
    "cynicism": "sbi_cyn",
    "total": "sbi_tot",
}
SOURCE_PREFIX = "h_"
SOURCE_GROUP_PREFIX = "hg_"

#: Groups of printed numbers that are deliberately not stored, with the reason.
EXCLUDED: Mapping[str, str] = {
    "age bins": (
        "age classes merged by the prototype's display threshold; the age distribution "
        "is not a metric (ADR 0005 §3.15)"
    ),
    "PHQ-9 and GAD-7 sum mean and SD": "not a metric (ADR 0005 appendix A.1)",
    "PHQ-9, GAD-7 and RES item means and SDs": "not metrics (ADR 0005 appendix A.1)",
    "STIG answer distributions": "not metrics (ADR 0005 appendix A.1)",
    "medium symptom category without diagnosis": "not a metric",
    "help answers of burdened respondents with diagnosis answer no": (
        "population is not a subgroup of architecture section 6.2.1"
    ),
    "help source SCHU among all diagnosed": (
        "population is not a base of the help domain"
    ),
    "number of help sources per seeker": "not a metric",
    "absence day buckets as share of all respondents": (
        "not the denominator of a metric"
    ),
    "burdened share among respondents with absences": "not a metric",
    "SBI mean per item of a scale and share of mean agreement 4 or more": (
        "not metrics"
    ),
    "effect sizes and differences to reference values": (
        "use reference values or are not metrics (ADR 0005 §3.18)"
    ),
    "treatment other without medication or therapy": "not a metric",
    "whole school as a share of all respondents": "always 100 %, not a metric",
    "free-text fill counts and wish categories": (
        "free texts are not used (ADR 0005 §3.18, D14)"
    ),
}


class BaselineError(RuntimeError):
    """The prototype produced something this script does not know how to store."""


# --------------------------------------------------------------------------------------
# Entries
# --------------------------------------------------------------------------------------


def round_half_up(value: float | Fraction, decimals: int) -> Decimal:
    """Half-up rounding of the shortest representation, as the prototype rounds."""
    number = (
        Decimal(value.numerator) / Decimal(value.denominator)
        if isinstance(value, Fraction)
        else Decimal(repr(float(value)))
    )
    return number.quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP)


def _shown(number: Decimal, decimals: int) -> int | float:
    return int(number) if decimals == 0 else float(number)


def count_entry(value: object) -> dict[str, Any]:
    if isinstance(value, bool):
        raise BaselineError("a count is a bool")
    number = int(value)  # type: ignore[call-overload]
    if number != value or number < 0:
        raise BaselineError("a count is not a non-negative integer")
    return {"kind": KIND_COUNT, "value": number}


def percent_entry(numerator: int, denominator: int) -> dict[str, Any]:
    """``100 * numerator / denominator``; denominator 0: 0 %, unrounded null."""
    k, n = int(numerator), int(denominator)
    if k < 0 or n < 0 or k > n:
        raise BaselineError("a fraction has an impossible numerator or denominator")
    exact = Fraction(k, n) * 100 if n else None
    return {
        "kind": KIND_PERCENT,
        "value": 0 if exact is None else _shown(round_half_up(exact, 0), 0),
        "decimals": PERCENT_DECIMALS,
        "unrounded": None if exact is None else float(exact),
        "numerator": k,
        "denominator": n,
    }


def statistic_entry(value: object, decimals: int) -> dict[str, Any]:
    """A mean, SD, median, minimum or maximum; ``value`` rounded half-up as shown."""
    number = float(value)  # type: ignore[arg-type]
    if not math.isfinite(number):
        return {
            "kind": KIND_STATISTIC,
            "value": None,
            "decimals": None,
            "unrounded": None,
        }
    return {
        "kind": KIND_STATISTIC,
        "value": _shown(round_half_up(number, decimals), decimals),
        "decimals": decimals,
        "unrounded": number,
    }


@dataclass
class Baseline:
    """The stored numbers by key; a key computed twice must give the same entry."""

    values: dict[str, dict[str, Any]] = field(default_factory=dict)

    def add(self, key: str, entry: dict[str, Any]) -> None:
        previous = self.values.get(key)
        if previous is not None and previous != entry:
            raise BaselineError(f"{key} computed twice with different results")
        self.values[key] = entry

    def count(self, key: str, value: object) -> None:
        self.add(key, count_entry(value))

    def proportion(self, metric: str, k: object, n: object) -> None:
        """``<metric>.k``, ``.n`` and ``.pct`` (share of ``k`` in ``n``)."""
        self.count(f"{metric}.k", k)
        self.count(f"{metric}.n", n)
        self.add(f"{metric}.pct", percent_entry(int(k), int(n)))  # type: ignore[call-overload]

    def distribution(
        self,
        metric: str,
        counts: Mapping[str, object],
        n: object,
        *,
        shares: bool = True,
    ) -> None:
        """``<metric>.n``; per category ``.count.<c>`` and ``.pct.<c>``."""
        self.count(f"{metric}.n", n)
        for category, k in counts.items():
            self.count(f"{metric}.count.{category}", k)
            if shares:
                self.add(
                    f"{metric}.pct.{category}",
                    percent_entry(int(k), int(n)),  # type: ignore[call-overload]
                )

    def statistic(self, key: str, value: object, decimals: int) -> None:
        self.add(key, statistic_entry(value, decimals))

    def mean(self, metric: str, values: pd.Series, n: object | None = None) -> None:
        """``.n`` (the non-missing values unless given) and ``.mean``."""
        present = values.dropna()
        self.count(f"{metric}.n", len(present) if n is None else n)
        self.statistic(f"{metric}.mean", present.mean(), MEAN_DECIMALS)

    def summary(self, metric: str, values: pd.Series, *, median: bool) -> None:
        """``.n``, ``.mean``, ``.sd`` (ddof 1) and optionally ``.median``."""
        present = values.dropna()
        self.mean(metric, present)
        self.statistic(f"{metric}.sd", present.std(ddof=1), MEAN_DECIMALS)
        if median:
            self.statistic(f"{metric}.median", values.median(), MEDIAN_DECIMALS)


# --------------------------------------------------------------------------------------
# The prototype's frame
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Flags:
    """Per-respondent flags recomputed with the prototype's expressions."""

    burdened: pd.Series  # PHQ-9 or GAD-7 cut-off
    absent: pd.Series  # absence answer is the yes code
    seeker: pd.Series  # help answer is the yes code
    help_none: pd.Series  # help answer is the no code
    treated: pd.Series  # medication, therapy or a filled "other" treatment
    suggestion: pd.Series  # wishes answer is the yes code
    category: pd.Series  # combined symptom category (``SYMPTOM_CATEGORIES``)


def derive_flags(d: pd.DataFrame) -> Flags:
    burdened = d[PHQ_CUTOFF] | d[GAD_CUTOFF]
    highest = d[[PHQ, GAD]].max(axis=1)
    medium, mildnone, severe = (
        SYMPTOM_CATEGORIES[1],
        SYMPTOM_CATEGORIES[0],
        SYMPTOM_CATEGORIES[2],
    )
    category = pd.Series(mildnone, index=d.index).mask(highest >= MEDIUM_FROM, medium)
    category = category.mask(burdened, severe)
    treated = d[[f"DIAGQ3[{c}]" for c in TREATMENTS]].notna().any(axis=1)
    return Flags(
        burdened=burdened,
        absent=d[ABSENCE] == ABSENCE_YES,
        seeker=d[HELP_NEED] == HELP_YES,
        help_none=d[HELP_NEED] == HELP_NO,
        treated=treated,
        suggestion=d[SUGGESTION] == SUGGESTION_YES,
        category=category,
    )


def verify_flags(d: pd.DataFrame, raw_columns: Sequence[str], flags: Flags) -> None:
    """Each recomputed flag equals one of the prototype's own derived columns.

    The combined category must partition the respondents exactly like one derived
    column (one prototype label per category and vice versa).
    """
    derived = [c for c in d.columns if c not in set(raw_columns)]
    booleans = [d[c] for c in derived if d[c].dtype == bool]
    for name in ("burdened", "absent", "seeker", "help_none", "treated", "suggestion"):
        flag = getattr(flags, name)
        if not any(flag.equals(column) for column in booleans):
            raise BaselineError(f"flag {name} matches no derived prototype column")
    for column in derived:
        if pd.api.types.is_bool_dtype(d[column]) or pd.api.types.is_numeric_dtype(
            d[column]
        ):
            continue
        pairs = pd.DataFrame({"a": flags.category, "b": d[column]}).drop_duplicates()
        if len(pairs) == flags.category.nunique() == d[column].nunique():
            return
    raise BaselineError("the symptom category matches no derived prototype column")


def help_group_columns(groups: Mapping[str, Sequence[str]]) -> dict[str, str]:
    """Prototype source-group column per group of ``SOURCE_GROUPS``, by its codes."""
    columns = {}
    for name, codes in groups.items():
        matches = [g for g, ours in SOURCE_GROUPS.items() if tuple(codes) == ours]
        if len(matches) != 1:
            raise BaselineError("a prototype help-source group has unknown codes")
        columns[matches[0]] = f"{SOURCE_GROUP_PREFIX}{name}"
    if set(columns) != set(SOURCE_GROUPS):
        raise BaselineError("the prototype's help-source groups differ")
    return columns


def check_bands(
    prototype: Sequence[Sequence[object]], ours: Sequence[tuple[str, int, int]]
) -> None:
    """The prototype's band bounds equal ours, position by position."""
    bounds = [tuple(band[1:3]) for band in prototype]
    if bounds != [(lo, hi) for _, lo, hi in ours]:
        raise BaselineError("the prototype's severity bands differ")


# --------------------------------------------------------------------------------------
# Subgroups (architecture section 6.2.1 suffixes, with the prototype's masks)
# --------------------------------------------------------------------------------------


def crosstab_cells(d: pd.DataFrame) -> Iterator[tuple[str, pd.Series]]:
    """Suffix and mask of every cell of the prototype's level x gender crosstab.

    Per level the girls, boys and the whole level, then the same for all levels; the
    whole school has no suffix (``""``).
    """
    everyone = pd.Series(True, index=d.index)
    for level in (*LEVELS, None):
        level_mask = d["DQSTUFE"] == level if level else everyone
        prefix = level.lower() if level else ""
        for gender in CROSSTAB_GENDERS:
            suffix = f"{prefix}_{gender.lower()}" if level else gender.lower()
            yield suffix, level_mask & (d["DQSEX"] == gender)
        yield prefix, level_mask


def with_suffix(metric: str, suffix: str) -> str:
    return f"{metric}.{suffix}" if suffix else metric


def _sum(mask: pd.Series) -> int:
    return int(mask.sum())


# --------------------------------------------------------------------------------------
# The numbers, by domain
# --------------------------------------------------------------------------------------


def baseline_values(
    d: pd.DataFrame, flags: Flags, group_columns: Mapping[str, str]
) -> dict[str, dict[str, Any]]:
    """All stored numbers of the prototype's frame ``d``, by dotted key."""
    b = Baseline()
    for part in (
        _demography,
        _symptoms,
        _association,
        _absences,
        _burnout,
        _resilience,
        _stigma,
        _diagnoses,
        _wishes,
    ):
        part(b, d, flags)
    _help(b, d, flags, group_columns)
    return dict(sorted(b.values.items()))


def _demography(b: Baseline, d: pd.DataFrame, _flags: Flags) -> None:
    n = len(d)
    b.count("demography.respondents.count", n)
    languages = d[LANGUAGE].value_counts()
    for code in LANGUAGES:
        b.count(
            f"demography.language.distribution.count.{code}",
            int(languages.get(code, 0)),
        )
    b.distribution(
        "demography.level.distribution",
        {level: _sum(d["DQSTUFE"] == level) for level in LEVELS},
        n,
    )
    b.distribution(
        "demography.gender.distribution",
        {gender: _sum(d["DQSEX"] == gender) for gender in GENDERS},
        n,
    )
    b.distribution(
        "demography.level_gender.distribution",
        {
            f"{level}_{gender}": _sum((d["DQSTUFE"] == level) & (d["DQSEX"] == gender))
            for level in LEVELS
            for gender in GENDERS
        },
        n,
    )
    age = d[AGE]
    b.statistic("demography.age.summary.mean", age.mean(), MEAN_DECIMALS)
    b.statistic("demography.age.summary.median", age.median(), MEAN_DECIMALS)
    b.statistic("demography.age.summary.min", age.min(), 0)
    b.statistic("demography.age.summary.max", age.max(), 0)


def _symptoms(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    n = len(d)
    burdened = flags.burdened
    not_burdened = ~burdened
    is_diagnosed = d[DIAGNOSED]
    for scale, band_column, bands in (
        ("phq9", PHQ_BAND, PHQ9_BANDS),
        ("gad7", GAD_BAND, GAD7_BANDS),
    ):
        positions = d[band_column].cat.codes
        b.distribution(
            f"symptoms.{scale}.severity",
            {code: _sum(positions == i) for i, (code, _, _) in enumerate(bands)},
            n,
        )
    phq10, gad10 = d[PHQ_CUTOFF], d[GAD_CUTOFF]
    b.proportion("symptoms.phq9.cutoff10", phq10.sum(), n)
    b.proportion("symptoms.gad7.cutoff10", gad10.sum(), n)
    b.proportion("symptoms.combined.both", (phq10 & gad10).sum(), n)
    b.proportion("symptoms.combined.burdened", burdened.sum(), n)
    for gender in GENDERS:
        mask = d["DQSEX"] == gender
        suffix = gender.lower()
        b.proportion(f"symptoms.phq9.cutoff10.{suffix}", phq10[mask].sum(), _sum(mask))
        b.proportion(f"symptoms.gad7.cutoff10.{suffix}", gad10[mask].sum(), _sum(mask))
        b.proportion(
            f"symptoms.combined.burdened.{suffix}", burdened[mask].sum(), _sum(mask)
        )
    for suffix, mask in crosstab_cells(d):
        b.proportion(
            with_suffix("symptoms.combined.burdened", suffix),
            burdened[mask].sum(),
            _sum(mask),
        )
    for level in LEVELS:
        mask = (d["DQSTUFE"] == level) & (d["DQSEX"] == "D")
        b.proportion(
            f"symptoms.combined.burdened.{level.lower()}_d",
            burdened[mask].sum(),
            _sum(mask),
        )
    yes, no = d[DIAGNOSIS] == YES, d[DIAGNOSIS] == NO
    b.proportion(
        "symptoms.combined.burdened.diagnosed",
        (is_diagnosed & burdened).sum(),
        is_diagnosed.sum(),
    )
    b.proportion(
        "symptoms.combined.burdened.not_diagnosed_no", (no & burdened).sum(), no.sum()
    )
    if not is_diagnosed.equals(yes):
        raise BaselineError("the prototype's diagnosis flag is not the yes code")
    b.proportion(
        "symptoms.groups.burdened_not_diagnosed", (burdened & ~is_diagnosed).sum(), n
    )
    b.proportion(
        "symptoms.groups.burdened_diagnosed", (burdened & is_diagnosed).sum(), n
    )

    impairment = d[IMPAIRMENT]
    for suffix, group in (
        ("", None),
        ("nonburdened", not_burdened),
        ("burdened", burdened),
    ):
        base = pd.Series(True, index=d.index) if group is None else group
        size = n if group is None else _sum(group)
        b.distribution(
            with_suffix("symptoms.impairment.distribution", suffix),
            {str(i): _sum((impairment == i) & base) for i in ANSWERS_0_3},
            size,
        )
        b.proportion(
            with_suffix("symptoms.impairment.cutoff2", suffix),
            ((impairment >= 2) & base).sum(),
            size,
        )
    # Figure 1: burdened without a reported diagnosis, per gender cell.
    not_diagnosed = burdened & ~is_diagnosed
    for suffix, mask in crosstab_cells(d):
        if suffix.split("_")[-1] in {g.lower() for g in CROSSTAB_GENDERS}:
            b.proportion(
                f"symptoms.groups.burdened_not_diagnosed.{suffix}",
                not_diagnosed[mask].sum(),
                _sum(mask),
            )
    item9 = d[ITEM9]
    b.distribution(
        "symptoms.phq9_item9.distribution",
        {str(i): _sum(item9 == i) for i in ANSWERS_0_3},
        n,
    )
    b.proportion("symptoms.phq9_item9.cutoff1", (item9 >= 1).sum(), n)
    b.proportion("symptoms.phq9_item9.cutoff2", (item9 >= 2).sum(), n)
    for scale, cutoff, option, suffix in (
        ("phq9", phq10, DEPRESSION, "depression_diagnosis"),
        ("gad7", gad10, ANXIETY, "anxiety_diagnosis"),
    ):
        ticked = d[f"DIAGQ1[{option}]"].notna()
        b.proportion(
            f"symptoms.{scale}.cutoff10.{suffix}", (cutoff & ticked).sum(), ticked.sum()
        )


def _association(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    category = flags.category
    b.distribution(
        "association.symptoms.category",
        {c: _sum(category == c) for c in SYMPTOM_CATEGORIES},
        len(d),
    )
    is_diagnosed = d[DIAGNOSIS] == YES
    for code in SYMPTOM_CATEGORIES:
        members = category == code
        diagnosed = _sum(members & is_diagnosed)
        treated = _sum(members & is_diagnosed & flags.treated)
        b.distribution(
            f"association.{code}.diagnosis_status",
            {
                "diagnosed_treated": treated,
                # The prototype prints "diagnosed" and "of them treated".
                "diagnosed_untreated": diagnosed - treated,
                "not_diagnosed": _sum(members & (d[DIAGNOSIS] == NO)),
                "no_answer": _sum(members & (d[DIAGNOSIS] == NO_ANSWER)),
            },
            _sum(members),
            shares=False,
        )


def _absences(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    n = len(d)
    burdened, not_burdened, absent = flags.burdened, ~flags.burdened, flags.absent
    days = d[ABSENCE_DAYS]
    six = days.isin(SIX_PLUS)
    b.proportion("absences.absence.reported", absent.sum(), n)
    b.proportion("absences.days.6plus", six.sum(), n)
    for suffix, group in (("nonburdened", not_burdened), ("burdened", burdened)):
        b.proportion(
            f"absences.absence.reported.{suffix}", (absent & group).sum(), group.sum()
        )
        b.proportion(f"absences.days.6plus.{suffix}", (six & group).sum(), group.sum())
        counts = {"none": _sum(~absent & group)}
        counts.update({c: _sum((days == c) & group) for c in DAY_CODES})
        b.distribution(f"absences.days.distribution.{suffix}", counts, group.sum())
    for suffix, mask in crosstab_cells(d):
        b.proportion(
            with_suffix("absences.absence.reported", suffix),
            absent[mask].sum(),
            _sum(mask),
        )
    b.distribution(
        "absences.days.distribution",
        {c: _sum(days == c) for c in DAY_CODES},
        absent.sum(),
    )


def _burnout(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    burdened = flags.burdened
    for scale, column in SBI_SCALES.items():
        b.summary(f"burnout.sbi.{scale}", d[column], median=True)
        # The prototype's group table: n is the size of the group.
        groups = [(level.lower(), d["DQSTUFE"] == level) for level in LEVELS]
        groups += [(g.lower(), d["DQSEX"] == g) for g in CROSSTAB_GENDERS]
        groups += [("nonburdened", ~burdened), ("burdened", burdened)]
        for suffix, mask in groups:
            b.mean(f"burnout.sbi.{scale}.{suffix}", d.loc[mask, column], _sum(mask))
        for suffix, mask in crosstab_cells(d):
            if suffix:
                b.mean(f"burnout.sbi.{scale}.{suffix}", d.loc[mask, column])
    for position, column in enumerate(SBI_ITEMS, start=1):
        b.summary(f"burnout.sbi.item{position}", d[column], median=False)


def _resilience(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    burdened = flags.burdened
    total = d[RES_TOTAL]
    b.summary("resilience.res.total", total, median=False)
    b.count("resilience.res.total.n_missing", _sum(~d[RES_COMPLETE]))
    for suffix, mask in (
        ("nonburdened", ~burdened),
        ("burdened", burdened),
        ("w", d["DQSEX"] == "W"),
        ("m", d["DQSEX"] == "M"),
    ):
        b.summary(f"resilience.res.total.{suffix}", total[mask], median=False)
    for suffix, mask in crosstab_cells(d):
        b.mean(with_suffix("resilience.res.total", suffix), total[mask])


def _stigma(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    burdened = flags.burdened
    for position, column in enumerate(STIG_ITEMS, start=1):
        metric = f"stigma.stig.item{position}"
        b.summary(metric, d[column], median=True)
        b.summary(f"{metric}.burdened", d.loc[burdened, column], median=True)
        b.summary(f"{metric}.nonburdened", d.loc[~burdened, column], median=True)
    for position in (1, 4, 5):
        column = STIG_ITEMS[position - 1]
        for suffix, mask in crosstab_cells(d):
            b.mean(
                with_suffix(f"stigma.stig.item{position}", suffix), d.loc[mask, column]
            )


def _help(
    b: Baseline, d: pd.DataFrame, flags: Flags, group_columns: Mapping[str, str]
) -> None:
    n = len(d)
    burdened, is_diagnosed = flags.burdened, d[DIAGNOSIS] == YES
    seeker, none = flags.seeker, flags.help_none
    need = d[HELP_NEED]
    everyone = pd.Series(True, index=d.index)
    # The help table (whole groups as denominators) and figure 2.
    for suffix, group in (
        ("", everyone),
        ("nonburdened", ~burdened),
        ("burdened", burdened),
        ("burdened_diagnosed", burdened & is_diagnosed),
        ("burdened_not_diagnosed", burdened & ~is_diagnosed),
    ):
        b.distribution(
            with_suffix("help.need.distribution", suffix),
            {code: _sum((need == code) & group) for code in HELP_CODES},
            n if not suffix else group.sum(),
        )
    not_diagnosed = burdened & ~is_diagnosed
    b.proportion(
        "help.need.none.burdened_not_diagnosed",
        (not_diagnosed & none).sum(),
        not_diagnosed.sum(),
    )
    b.proportion(
        "help.need.sought.burdened_not_diagnosed",
        (not_diagnosed & seeker).sum(),
        not_diagnosed.sum(),
    )
    b.proportion(
        "help.need.sought.diagnosed", (is_diagnosed & seeker).sum(), is_diagnosed.sum()
    )
    for suffix, mask in crosstab_cells(d):
        b.proportion(
            with_suffix("help.need.sought", suffix), seeker[mask].sum(), _sum(mask)
        )

    def source(code: str) -> pd.Series:
        return d[f"{SOURCE_PREFIX}{code}"]

    bases = {
        "seekers": seeker,
        "seekers_burdened": seeker & burdened,
        "seekers_diagnosed": seeker & is_diagnosed,
    }
    for group, codes in SOURCE_GROUPS.items():
        flag = d[group_columns[group]]
        for base, mask in bases.items():
            b.proportion(
                f"help.source_group.{group}.{base}", (mask & flag).sum(), mask.sum()
            )
            # The table lists the single sources of groups with several of them;
            # "nobody" is a group of one source (the same column).
            if len(codes) > 1 or codes == (HELP_NONE,):
                for code in codes:
                    b.proportion(
                        f"help.source.{code.lower()}.{base}",
                        (mask & source(code)).sum(),
                        mask.sum(),
                    )
    # Figure 3: the ten sources by burden among the seekers.
    for base, mask in (
        ("seekers_nonburdened", seeker & ~burdened),
        ("seekers_burdened", seeker & burdened),
    ):
        for code in HELP_OPTIONS:
            b.proportion(
                f"help.source.{code.lower()}.{base}",
                source(code)[mask].sum(),
                _sum(mask),
            )
    school = d[group_columns["school"]]
    b.proportion(
        "help.source_group.school.burdened_all",
        (burdened & school).sum(),
        burdened.sum(),
    )
    b.proportion("help.source_group.school.all", school.sum(), n)
    b.proportion(
        "help.source.schu.burdened_all",
        (burdened & source("SCHU")).sum(),
        burdened.sum(),
    )


def _diagnoses(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    n = len(d)
    b.distribution(
        "diagnoses.diagnosis.distribution",
        {code: _sum(d[DIAGNOSIS] == code) for code in DIAGNOSIS_CODES},
        n,
    )
    is_diagnosed = d[DIAGNOSED]
    b.proportion(
        "diagnoses.treatment.any.diagnosed",
        (is_diagnosed & flags.treated).sum(),
        is_diagnosed.sum(),
    )
    b.proportion(
        "diagnoses.treatment.notrn.diagnosed",
        (is_diagnosed & d[f"DIAGQ3[{TREATMENT_NONE}]"].notna()).sum(),
        is_diagnosed.sum(),
    )
    for code in TREATMENTS:
        # The prototype does not restrict these to the diagnosed.
        b.proportion(
            f"diagnoses.treatment.{code.lower()}.diagnosed",
            d[f"DIAGQ3[{code}]"].notna().sum(),
            is_diagnosed.sum(),
        )
    for code in DIAGNOSIS_TYPES:
        b.proportion(
            f"diagnoses.type.{code.lower()}", d[f"DIAGQ1[{code}]"].notna().sum(), n
        )


def _wishes(b: Baseline, d: pd.DataFrame, flags: Flags) -> None:
    b.proportion("wishes.suggestion.reported", flags.suggestion.sum(), len(d))


# --------------------------------------------------------------------------------------
# Input checks
# --------------------------------------------------------------------------------------


def compare_with_fixture(source: pd.DataFrame, fixture: pd.DataFrame) -> None:
    """The source equals the fixture except for the content of free-text cells.

    Both frames are read as text. Only counts and column codes are reported.
    """
    if list(source.columns) != list(fixture.columns) or source.shape != fixture.shape:
        raise BaselineError("source and fixture have different columns or rows")
    for column in source.columns:
        a, b = source[column], fixture[column]
        if column in FREE_TEXT:
            if not a.isna().equals(b.isna()):
                raise BaselineError(f"{column}: filled cells differ from the fixture")
        elif not a.equals(b):
            raise BaselineError(f"{column}: differs from the fixture")


def read_as_text(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])


# --------------------------------------------------------------------------------------
# Running the prototype
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Prototype:
    data: ModuleType
    printer: ModuleType


def import_prototype(prototype_dir: Path) -> Prototype:
    os.environ.setdefault("MPLBACKEND", "Agg")
    # Read-only: no __pycache__ may be written into the prototype folder.
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(prototype_dir))
    data = importlib.import_module(DATA_MODULE)
    printer = importlib.import_module(PRINT_MODULE)
    return Prototype(data=data, printer=printer)


def load_frame(proto: Prototype, csv: Path) -> pd.DataFrame:
    """The prototype's frame, with English names for the RES columns it adds."""
    d = proto.data.load_data(str(csv))
    renamed = {"resi": RES_TOTAL, "resi_ok": RES_COMPLETE}
    if not set(renamed) <= set(d.columns):
        raise BaselineError("the prototype frame lacks the RES columns")
    return d.rename(columns=renamed)


def prototype_values(proto: Prototype, csv: Path) -> dict[str, dict[str, Any]]:
    check_bands(proto.data.PHQ_BANDS, PHQ9_BANDS)
    check_bands(proto.data.GAD_BANDS, GAD7_BANDS)
    if (
        tuple(proto.data.SBI_EXH) != SBI_EXHAUSTION
        or tuple(proto.data.SBI_CYN) != SBI_CYNICISM
    ):
        raise BaselineError("the prototype's SBI subscales differ")
    d = load_frame(proto, csv)
    raw_columns = list(pd.read_csv(csv, nrows=0).columns)
    flags = derive_flags(d)
    verify_flags(d, raw_columns, flags)
    return baseline_values(d, flags, help_group_columns(proto.data.HELP_GROUPS))


@dataclass
class PrintRecorder:
    """Numbers the number script formats: fractions, counts and statistics."""

    fractions: list[tuple[int, int]] = field(default_factory=list)
    counts: list[int] = field(default_factory=list)
    statistics: list[float] = field(default_factory=list)


def record_printed(proto: Prototype, csv: Path) -> PrintRecorder:
    """Run the number script unchanged, output discarded, recording what it formats.

    Its formatting helpers are wrapped in this process only; the wish assignment is
    replaced by an empty result, so no free text is processed.
    """
    recorder = PrintRecorder()
    printer = proto.printer
    originals = {
        name: getattr(printer, name)
        for name in ("cp", "fmt_pct", "fmt_count", "de", "cell_share")
    }

    def cp(k: object, n: object) -> str:
        recorder.fractions.append((int(k), int(n)))  # type: ignore[call-overload]
        return originals["cp"](k, n)

    def fmt_pct(k: object, n: object) -> str:
        recorder.fractions.append((int(k), int(n)))  # type: ignore[call-overload]
        return originals["fmt_pct"](k, n)

    def fmt_count(k: object) -> str:
        recorder.counts.append(int(k))  # type: ignore[call-overload]
        return originals["fmt_count"](k)

    def de(x: object, nd: int = 1) -> str:
        recorder.statistics.append(float(x))  # type: ignore[arg-type]
        return originals["de"](x, nd)

    def cell_share(d: pd.DataFrame, mask: pd.Series, col: str) -> str:
        sub = d[mask]
        recorder.fractions.append((int(sub[col].sum()), len(sub)))
        return originals["cell_share"](d, mask, col)

    saved_wishes = proto.data.wish_mentions

    def no_wishes(d: pd.DataFrame) -> pd.DataFrame:
        return saved_wishes(d.assign(**{FREE_TEXT[-1]: pd.NA}))

    replacements: dict[str, Callable[..., Any]] = {
        "cp": cp,
        "fmt_pct": fmt_pct,
        "fmt_count": fmt_count,
        "de": de,
        "cell_share": cell_share,
    }
    saved_argv = sys.argv
    try:
        for name, replacement in replacements.items():
            setattr(printer, name, replacement)
        proto.data.wish_mentions = no_wishes
        sys.argv = [PRINT_MODULE, "--data", str(csv)]
        with contextlib.redirect_stdout(io.StringIO()):
            printer.main()
    finally:
        for name, original in originals.items():
            setattr(printer, name, original)
        proto.data.wish_mentions = saved_wishes
        sys.argv = saved_argv
    return recorder


def unmatched_printed(
    recorder: PrintRecorder, values: Mapping[str, Mapping[str, Any]]
) -> tuple[list[tuple[int, int]], list[int], list[float]]:
    """Formatted numbers that no stored entry holds (numbers only, no texts)."""
    fractions = {
        (e["numerator"], e["denominator"])
        for e in values.values()
        if e["kind"] == KIND_PERCENT
    }
    counts = {e["value"] for e in values.values() if e["kind"] == KIND_COUNT}
    counts |= {k for k, _ in fractions}
    statistics = [
        e["unrounded"]
        for e in values.values()
        if e["kind"] == KIND_STATISTIC and e["unrounded"] is not None
    ]

    def known(x: float) -> bool:
        return any(math.isclose(x, s, rel_tol=1e-12, abs_tol=1e-12) for s in statistics)

    return (
        sorted({f for f in recorder.fractions if f not in fractions}),
        sorted({c for c in recorder.counts if c not in counts}),
        sorted({round(x, 6) for x in recorder.statistics if not known(x)}),
    )


# --------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------


def git_commit(directory: Path) -> str:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(directory), *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    try:
        sha = git("rev-parse", "--short", "HEAD")
        dirty = bool(git("status", "--porcelain", "--untracked-files=no", "."))
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{sha} (uncommitted changes)" if dirty else sha


def file_hashes(prototype_dir: Path) -> dict[str, str]:
    return {
        name: hashlib.sha256((prototype_dir / name).read_bytes()).hexdigest()[:16]
        for name in PROTOTYPE_FILES
    }


def environment_versions() -> str:
    versions = [f"Python {platform.python_version()}"]
    for package in ("pandas", "numpy", "matplotlib"):
        module = importlib.import_module(package)
        versions.append(f"{package} {module.__version__}")
    return ", ".join(versions)


def header(commit: str, hashes: Mapping[str, str], environment: str) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "dataset": DATASET,
        "source": f"{DATASET}.csv",
        "generated_by": f"prototype scripts, content pack commit {commit}",
        "generator": GENERATOR,
        "prototype_sha256": dict(hashes),
        "input": (
            "the synthetic source CSV the fixture was imported from; equal to the "
            "fixture except for the free-text cells (checked)"
        ),
        "environment": environment,
        "rounding": {
            "percent": (
                "value: percentage of numerator/denominator rounded half-up "
                "(decimal.Decimal) to `decimals`; unrounded: exact percentage; "
                "denominator 0: value 0, unrounded null"
            ),
            "statistic": (
                "value: unrounded rounded half-up (decimal.Decimal of the shortest "
                "representation) to `decimals`, as the prototype shows it; value "
                "null: undefined"
            ),
            "count": "exact integer",
        },
        "excluded": dict(sorted(EXCLUDED.items())),
    }


def render(document: Mapping[str, Any]) -> str:
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prototype_dir", type=Path, help="folder of the two scripts")
    parser.add_argument("source_csv", type=Path, help="synthetic source CSV")
    parser.add_argument("output_dir", type=Path, help="usually tests/fixtures/expected")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument(
        "--check", action="store_true", help="compare instead of writing"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="also run the number script and list formatted numbers not stored",
    )
    args = parser.parse_args(argv)

    prototype_dir = args.prototype_dir.resolve()
    csv = args.source_csv.resolve()
    compare_with_fixture(read_as_text(csv), read_as_text(args.fixture.resolve()))
    proto = import_prototype(prototype_dir)
    values = prototype_values(proto, csv)

    if args.verify:
        fractions, counts, statistics = unmatched_printed(
            record_printed(proto, csv), values
        )
        print(f"formatted fractions not stored: {fractions}")
        print(f"formatted counts not stored: {counts}")
        print(f"formatted statistics not stored: {statistics}")

    document = {
        "header": header(
            git_commit(prototype_dir),
            file_hashes(prototype_dir),
            environment_versions(),
        ),
        "values": values,
    }
    target = args.output_dir.resolve() / f"{DATASET}.json"
    text = render(document)
    if args.check:
        if not target.is_file() or target.read_text(encoding="utf-8") != text:
            print(f"Out of date: {target.name}", file=sys.stderr)
            return 1
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(f"{target.name}: {len(values)} values")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
