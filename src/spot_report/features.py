"""Per-person derived features (architecture sections 4 and 6.5).

:func:`compute_features` turns the normalised responses (``ingest/readers.py``) into
one row of derived values per respondent, with the same index as the input. It is a
pure function: no I/O, no logging, no warnings, no plotting, no aggregates. All column
and answer codes come from the questionnaire spec; this module only names the scales
and questions it uses (``PHQ9``, ``DIAGQ0``, ...).

Missing values (decision D12)
-----------------------------
Empty cells are never an error, a warning or a log message. Every feature uses
nullable dtypes so that "missing" is an explicit ``NA``, never ``False`` or ``0``:

* a scale score is the sum of its items only if **all** items of that (sub)scale are
  present; otherwise it is ``NA`` for that respondent;
* a value derived from a score (severity, cut-off) is ``NA`` when the score is;
* a single-choice or numeric question that is empty was not shown: ``NA``, so the
  respondent is left out of that question's denominator;
* a multi-select option that is empty was not selected: ``False``, the respondent
  stays in the denominator.

Display conditions are not modelled: for example ``treatment_any`` is computed for
every respondent, whether or not they reported a diagnosis. Restricting a denominator
to a subgroup is a decision of the metric that uses the feature.

Feature columns (a contract for the metric domains)
---------------------------------------------------
``phq9_sum``, ``gad7_sum`` (``Int64``)
    PHQ-9 sum (0-27) and GAD-7 sum (0-21).
``phq9_severity``, ``gad7_severity`` (ordered ``category``)
    Standard severity bands of the sum, categories :data:`PHQ9_SEVERITY_CATEGORIES`
    (0-4, 5-9, 10-14, 15-19, 20-27) and :data:`GAD7_SEVERITY_CATEGORIES`
    (0-4, 5-9, 10-14, 15-21).
``phq9_cutoff``, ``gad7_cutoff`` (``boolean``)
    Sum at or above :data:`PHQ9_CUTOFF` / :data:`GAD7_CUTOFF` (10).
``burdened`` (``boolean``)
    PHQ-9 or GAD-7 at or above its cut-off, in three-valued (Kleene) logic: ``True``
    if at least one score is at or above its cut-off (even if the other is missing);
    ``False`` only if both scores are present and below their cut-offs; ``NA``
    otherwise (one score below its cut-off and the other missing, or both missing),
    because then it cannot be determined.
``symptom_category`` (ordered ``category``)
    Combined symptom load, categories :data:`SYMPTOM_CATEGORIES` ``mildnone`` <
    ``medium`` < ``severe``, from the two sums in three-valued logic: ``severe`` if
    at least one score is at or above 10 (``burdened`` is ``True``, even if the other
    score is missing); otherwise, if both scores are present, ``medium`` if at least
    one is at or above :data:`SYMPTOM_MEDIUM_FROM` (5) and ``mildnone`` if both are
    below it; ``NA`` when ``burdened`` is ``NA``, because a missing score could be 10
    or more. (``medium`` is the previous program's ``moderate``, renamed so that it
    cannot be mistaken for the PHQ-9/GAD-7 band ``moderate``, 10-14; ADR 0004.)
``phq9_item9`` (``Int64``)
    The ninth PHQ-9 item (the ninth column of the scale in the spec), passed through.
``impairment`` (``Int64``)
    The impairment question ``SIPHQ``, passed through.
``diagnosis`` (``boolean``)
    ``DIAGQ0`` equals the spec's yes code; ``False`` for the other answers, also for
    "prefer not to answer" (``no_answer_code``, ADR 0005 §2.2); ``NA`` when empty.
``burden_group`` (``category``, three categories in this order)
    :data:`BURDEN_GROUPS` ``nonburdened`` (``burdened`` is ``False``),
    ``burdened_diagnosed`` (``burdened`` and ``diagnosis`` are ``True``) and
    ``burdened_not_diagnosed`` (``burdened`` is ``True``, ``diagnosis`` is ``False``,
    i.e. ``DIAGQ0`` no or prefer not to answer). ``NA`` when ``burdened`` or
    ``diagnosis`` is ``NA``, so a not burdened respondent with an empty ``DIAGQ0`` is
    ``NA`` too. The spellings are a fixed contract (ADR 0005 §2.2).
``help_sought`` (``boolean``)
    ``HELPNEED`` equals the spec's yes code (``HJA``); ``False`` for the no code and
    for "prefer not to answer"; ``NA`` when empty. For a spec without ``HELPNEED``
    (2026.1: the question was not asked) the column exists and is ``NA`` for everyone,
    so that the schema is the same for every questionnaire version.
``treatment_any`` (``boolean``, never ``NA``)
    At least one ``DIAGQ3`` option other than the spec's ``none_option`` is selected,
    or the "other" text of ``DIAGQ3`` is filled (ADR 0004).
``res_sum`` (``Int64``)
    RES sum (0-40).
``sbi_<subscale>_sum`` (``Int64``)
    One column per SBI subscale of the spec, the subscale name in lowercase (for
    2026.1: ``sbi_exhaustion_sum``, ``sbi_cynicism_sum``).
``sbi_total_sum`` (``Int64``)
    SBI sum over all items.

Scored items (ADR 0005 §2.5, §3.8)
----------------------------------
Every scale sum is the sum of the *scored* items, from :func:`scored_items`: the
answer, or ``min + max - answer`` for an item in the scale's ``reverse``, plus the
scale's ``item_offset``. For SBI in spec 2026.1 (answers 0-5, ``item_offset`` 1) the
sums are on the 1-6 basis of 2026.2: subscales plus 4 and plus 5, total plus 9 (so
the total is 9-54). Metrics that need per-item scores (the STIG items 1 and 3 are
reversed, SBI item means) reuse :func:`scored_items`; they do not apply ``reverse``
or ``item_offset`` themselves.

Intentional differences from the previous program
-------------------------------------------------
* Sums need all items (the previous program summed with ``min_count=1``, so a single
  answered item gave a score).
* Severity is ``NA`` instead of the category ``"missing"``; the code
  ``moderately_severe`` replaces ``mod_severe``.
* Cut-offs and ``burdened`` are ``NA`` when undeterminable (the previous program used
  ``False``; it kept a separate ``any_valid_symptoms`` flag as denominator).
* ``symptom_category`` is ``NA`` unless the present scores determine it; the previous
  program put every respondent with at least one valid score into a category (a
  respondent with one score below 5 and the other missing counted as ``mildnone``).
* ``diagnosis`` compares with the spec's yes code only (the previous program accepted
  several spellings of yes) and is ``NA`` when empty (previously ``False``).
* SBI sums are on the scored basis (``item_offset``); the previous program summed the
  raw answers 0-5 (ADR 0005 §3.8, recorded in ``known_deviations.yaml``).
* No warnings are returned for absent columns: required columns are guaranteed by
  validation, absent optional multi-select options count as not selected.
* A filled "other" text counts as a chosen option (ADR 0004); the previous program
  ignored it for ``treatment_any``. Only whether the text is filled is used, never
  the text itself (D14).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import pandas as pd

from spot_report.questionnaire import Question, QuestionnaireSpec, Scale

__all__ = [
    "BOOLEAN_FEATURES",
    "BURDEN_GROUPS",
    "BURDEN_GROUP_DTYPE",
    "CATEGORY_FEATURES",
    "GAD7_CUTOFF",
    "GAD7_SEVERITY_CATEGORIES",
    "GAD7_SEVERITY_DTYPE",
    "PHQ9_CUTOFF",
    "PHQ9_SEVERITY_CATEGORIES",
    "PHQ9_SEVERITY_DTYPE",
    "SYMPTOM_CATEGORIES",
    "SYMPTOM_CATEGORY_DTYPE",
    "SYMPTOM_MEDIUM_FROM",
    "FeatureInputError",
    "any_selected",
    "burden_group",
    "compute_features",
    "feature_columns",
    "help_sought",
    "integer_features",
    "option_selected",
    "other_given",
    "sbi_subscale_column",
    "scale_sum",
    "scored_items",
    "severity",
    "symptom_category",
    "yes_no",
]

# --- scales and questions used, by their spec names -----------------------------------

PHQ9_SCALE = "PHQ9"
GAD7_SCALE = "GAD7"
RES_SCALE = "RES"
SBI_SCALE = "SBI"
PHQ9_ITEM9_POSITION = 9  # 1-based position of the item within the PHQ-9 scale
IMPAIRMENT_QUESTION = "SIPHQ"
DIAGNOSIS_QUESTION = "DIAGQ0"
TREATMENT_QUESTION = "DIAGQ3"
HELP_NEED_QUESTION = "HELPNEED"

# --- published scoring rules of PHQ-9 and GAD-7 ---------------------------------------

PHQ9_CUTOFF = 10
GAD7_CUTOFF = 10

#: Lowest score of the "mild" band of both scales (5-9); the lower bound of the
#: ``medium`` symptom category.
SYMPTOM_MEDIUM_FROM = 5

#: Severity bands as (category code, lowest score of the band), in ascending order.
#: The codes are stored as ``Distribution`` categories; never rename them.
PHQ9_SEVERITY_BANDS: tuple[tuple[str, int], ...] = (
    ("minimal", 0),  # 0-4
    ("mild", 5),  # 5-9
    ("moderate", 10),  # 10-14
    ("moderately_severe", 15),  # 15-19
    ("severe", 20),  # 20-27
)
GAD7_SEVERITY_BANDS: tuple[tuple[str, int], ...] = (
    ("minimal", 0),  # 0-4
    ("mild", 5),  # 5-9
    ("moderate", 10),  # 10-14
    ("severe", 15),  # 15-21
)

PHQ9_SEVERITY_CATEGORIES: tuple[str, ...] = tuple(c for c, _ in PHQ9_SEVERITY_BANDS)
GAD7_SEVERITY_CATEGORIES: tuple[str, ...] = tuple(c for c, _ in GAD7_SEVERITY_BANDS)
#: Categories of ``symptom_category``, lowest load first. Stored (metric ids and
#: ``Distribution`` categories of the association domain); never rename them.
SYMPTOM_CATEGORIES: tuple[str, ...] = ("mildnone", "medium", "severe")
SYMPTOM_CATEGORY_DTYPE = pd.CategoricalDtype(list(SYMPTOM_CATEGORIES), ordered=True)
#: Categories of ``burden_group``. The spellings are fixed (ADR 0005 §2.2) and are the
#: suffixes of the metric ids; never rename them.
BURDEN_GROUPS: tuple[str, ...] = (
    "nonburdened",
    "burdened_diagnosed",
    "burdened_not_diagnosed",
)
BURDEN_GROUP_DTYPE = pd.CategoricalDtype(list(BURDEN_GROUPS))
PHQ9_SEVERITY_DTYPE = pd.CategoricalDtype(list(PHQ9_SEVERITY_CATEGORIES), ordered=True)
GAD7_SEVERITY_DTYPE = pd.CategoricalDtype(list(GAD7_SEVERITY_CATEGORIES), ordered=True)

# --- column contract ------------------------------------------------------------------

BOOLEAN_FEATURES: tuple[str, ...] = (
    "phq9_cutoff",
    "gad7_cutoff",
    "burdened",
    "diagnosis",
    "treatment_any",
    "help_sought",
)
CATEGORY_FEATURES: tuple[str, ...] = (
    "phq9_severity",
    "gad7_severity",
    "symptom_category",
    "burden_group",
)


class FeatureInputError(ValueError):
    """The responses lack a required column or have an unexpected dtype.

    Validation (``ingest/validate.py``) rules this out; the message names the column
    code only, never a value.
    """


def sbi_subscale_column(subscale: str) -> str:
    """Feature column of an SBI subscale sum, e.g. ``sbi_exhaustion_sum``."""
    return f"sbi_{subscale.lower()}_sum"


def _sbi_subscale_columns(spec: QuestionnaireSpec) -> tuple[str, ...]:
    return tuple(sbi_subscale_column(s.name) for s in spec.scale(SBI_SCALE).subscales)


def integer_features(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The ``Int64`` feature columns for a questionnaire version."""
    return (
        "phq9_sum",
        "gad7_sum",
        "phq9_item9",
        "impairment",
        "res_sum",
        *_sbi_subscale_columns(spec),
        "sbi_total_sum",
    )


def feature_columns(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """All feature columns, in the order :func:`compute_features` returns them."""
    return (
        "phq9_sum",
        "gad7_sum",
        "phq9_severity",
        "gad7_severity",
        "phq9_cutoff",
        "gad7_cutoff",
        "burdened",
        "symptom_category",
        "burden_group",
        "phq9_item9",
        "impairment",
        "diagnosis",
        "treatment_any",
        "help_sought",
        "res_sum",
        *_sbi_subscale_columns(spec),
        "sbi_total_sum",
    )


def compute_features(df: pd.DataFrame, spec: QuestionnaireSpec) -> pd.DataFrame:
    """Derive the per-person feature table from validated, normalised responses.

    ``df`` is the reader's DataFrame (numeric columns ``Int64``, codes ``string``)
    and must have passed validation. The result has the same index as ``df``, one
    row per respondent and the columns of :func:`feature_columns`; dtypes are
    described in the module docstring.
    """
    phq9 = spec.scale(PHQ9_SCALE)
    phq9_sum = scale_sum(df, phq9)
    gad7_sum = scale_sum(df, spec.scale(GAD7_SCALE))
    phq9_cutoff = phq9_sum.ge(PHQ9_CUTOFF)
    gad7_cutoff = gad7_sum.ge(GAD7_CUTOFF)
    # Kleene OR: True | NA is True, False | NA is NA.
    burdened = phq9_cutoff | gad7_cutoff

    sbi = spec.scale(SBI_SCALE)
    sbi_subscales = {
        sbi_subscale_column(sub.name): scale_sum(df, sbi, sub.columns)
        for sub in sbi.subscales
    }
    diagnosis = yes_no(df, spec, DIAGNOSIS_QUESTION)

    features = {
        "phq9_sum": phq9_sum,
        "gad7_sum": gad7_sum,
        "phq9_severity": severity(phq9_sum, PHQ9_SEVERITY_BANDS, PHQ9_SEVERITY_DTYPE),
        "gad7_severity": severity(gad7_sum, GAD7_SEVERITY_BANDS, GAD7_SEVERITY_DTYPE),
        "phq9_cutoff": phq9_cutoff,
        "gad7_cutoff": gad7_cutoff,
        "burdened": burdened,
        "symptom_category": symptom_category(phq9_sum, gad7_sum, burdened),
        "burden_group": burden_group(burdened, diagnosis),
        "phq9_item9": _integer_column(df, phq9.columns[PHQ9_ITEM9_POSITION - 1]),
        "impairment": _integer_column(df, spec.question(IMPAIRMENT_QUESTION).code),
        "diagnosis": diagnosis,
        "treatment_any": any_selected(df, spec, TREATMENT_QUESTION),
        "help_sought": help_sought(df, spec),
        "res_sum": scale_sum(df, spec.scale(RES_SCALE)),
        **sbi_subscales,
        "sbi_total_sum": scale_sum(df, sbi),
    }
    return pd.DataFrame(features, index=df.index, columns=feature_columns(spec))


# --- building blocks ------------------------------------------------------------------


def scored_items(
    df: pd.DataFrame, scale: Scale, columns: Sequence[str] | None = None
) -> pd.DataFrame:
    """The scored item columns of a scale, one column per item, ``Int64``.

    The score of an item is its answer, or ``min + max - answer`` for an item listed
    in ``scale.reverse``, plus ``scale.item_offset`` (ADR 0005 §2.5, §3.8). An empty
    answer stays ``NA``. ``columns`` restricts the result to some items of the scale
    (e.g. a subscale); the default is all items, in the order of the spec. Metrics
    that need item scores (per-item means, reversed STIG items) use this function
    instead of reading the raw answers.
    """
    codes = tuple(scale.columns if columns is None else columns)
    outside = [code for code in codes if code not in scale.columns]
    if outside:
        raise ValueError(f"Columns outside scale {scale.name}: {outside}")
    reversed_total = scale.min_value + scale.max_value
    scored = {}
    for code in codes:
        answers = _integer_column(df, code)
        if code in scale.reverse:
            answers = reversed_total - answers
        scored[code] = (answers + scale.item_offset).astype(pd.Int64Dtype())
    return pd.DataFrame(scored, index=df.index, columns=list(codes))


def scale_sum(
    df: pd.DataFrame, scale: Scale, columns: Sequence[str] | None = None
) -> pd.Series:
    """Row sum of the scored items; ``NA`` unless every item is present (D12).

    ``columns`` selects a subset of the scale's items (a subscale); see
    :func:`scored_items` for the scoring.
    """
    items = scored_items(df, scale, columns)
    return items.sum(axis=1, skipna=False).astype(pd.Int64Dtype())


def severity(
    scores: pd.Series,
    bands: Sequence[tuple[str, int]],
    dtype: pd.CategoricalDtype,
) -> pd.Series:
    """The band each score falls into; ``NA`` where the score is ``NA``."""
    lower_bounds = [low for _, low in bands]
    buckets = pd.cut(
        scores,
        bins=[*lower_bounds, math.inf],
        right=False,
        labels=[code for code, _ in bands],
    )
    return buckets.astype(dtype)


def symptom_category(
    phq9_sum: pd.Series, gad7_sum: pd.Series, burdened: pd.Series
) -> pd.Series:
    """The symptom category of each respondent; ``NA`` where the scores do not decide.

    ``severe`` where ``burdened`` is ``True``. Where it is ``False`` both scores are
    present and below 10, so ``medium`` (a score of 5 or more) and ``mildnone`` are
    exact. Where it is ``NA`` a missing score could still be 10 or more: ``NA``.
    """
    determined = burdened.notna()
    severe = burdened.fillna(False).astype(bool)
    raised = (
        (phq9_sum.ge(SYMPTOM_MEDIUM_FROM) | gad7_sum.ge(SYMPTOM_MEDIUM_FROM))
        .fillna(False)
        .astype(bool)
    )
    labels = pd.Series(pd.NA, index=burdened.index, dtype=object)
    labels[determined] = "mildnone"
    labels[determined & raised] = "medium"
    labels[severe] = "severe"
    return labels.astype(SYMPTOM_CATEGORY_DTYPE)


def burden_group(burdened: pd.Series, diagnosis: pd.Series) -> pd.Series:
    """The burden group of each respondent; ``NA`` unless both inputs are present.

    ``nonburdened`` where ``burdened`` is ``False``, ``burdened_diagnosed`` where it is
    ``True`` and ``diagnosis`` is ``True``, ``burdened_not_diagnosed`` where it is
    ``True`` and ``diagnosis`` is ``False`` (``DIAGQ0`` no or prefer not to answer).
    ``NA`` where ``burdened`` or ``diagnosis`` is ``NA``.
    """
    determined = burdened.notna() & diagnosis.notna()
    burdened_now = burdened.fillna(False).astype(bool)
    diagnosed = diagnosis.fillna(False).astype(bool)
    labels = pd.Series(pd.NA, index=burdened.index, dtype=object)
    labels[determined & ~burdened_now] = "nonburdened"
    labels[determined & burdened_now & diagnosed] = "burdened_diagnosed"
    labels[determined & burdened_now & ~diagnosed] = "burdened_not_diagnosed"
    return labels.astype(BURDEN_GROUP_DTYPE)


def help_sought(df: pd.DataFrame, spec: QuestionnaireSpec) -> pd.Series:
    """Whether the respondent said they wanted help: ``HELPNEED`` is the yes code.

    ``False`` for the no code and for "prefer not to answer", ``NA`` when empty. A
    spec without ``HELPNEED`` (2026.1) or a file without the optional column did not
    ask the question: ``NA`` for everyone, the column exists in every version.
    """
    try:
        question = spec.question(HELP_NEED_QUESTION)
    except KeyError:
        return pd.Series(pd.NA, index=df.index, dtype=pd.BooleanDtype())
    if question.code not in df.columns and not question.required:
        return pd.Series(pd.NA, index=df.index, dtype=pd.BooleanDtype())
    return yes_no(df, spec, HELP_NEED_QUESTION)


def yes_no(df: pd.DataFrame, spec: QuestionnaireSpec, code: str) -> pd.Series:
    """``True`` for the yes code, ``False`` for any other code, ``NA`` if empty.

    Other codes are the no code and, where the spec has one, "prefer not to answer".
    """
    yes = spec.yes_code(code)
    return _string_column(df, code).eq(yes).astype(pd.BooleanDtype())


def any_selected(df: pd.DataFrame, spec: QuestionnaireSpec, group: str) -> pd.Series:
    """Whether any option of a multi-select question is selected; never ``NA``.

    The question's ``none_option`` (if the spec names one) does not count; a filled
    "other" text of the question counts as a selected option (:func:`other_given`).
    Empty option cells are not selected (D12). An optional option column absent from
    the responses counts as not selected for everyone; an absent required option is an
    input error.
    """
    selected = pd.Series(False, index=df.index, dtype=pd.BooleanDtype())
    for option in spec.multi_select_options(group):
        if option.none_option:
            continue
        selected = selected | option_selected(df, option)
    other = spec.other_text(group)
    if other is not None:
        selected = selected | other_given(df, other)
    return selected


def option_selected(df: pd.DataFrame, option: Question) -> pd.Series:
    """Whether one multi-select option is ticked; ``True`` or ``False``, never ``NA``.

    An empty cell is not selected (D12). An optional option column that is absent from
    the responses counts as not selected for everyone; an absent required option is an
    input error.
    """
    if option.code not in df.columns and not option.required:
        return pd.Series(False, index=df.index, dtype=pd.BooleanDtype())
    ticked = _string_column(df, option.code).eq(option.selected).fillna(False)
    return ticked.astype(pd.BooleanDtype())


def other_given(df: pd.DataFrame, column: Question) -> pd.Series:
    """Whether a free-text "other" column is filled: ``True`` or ``False``, not ``NA``.

    The survey has no option column for "other": a pupil who chooses it has to type a
    text, so a filled column means "other" was chosen (ADR 0004). Only whether the
    cell holds more than whitespace is used, never the text (D14). An optional column
    absent from the responses counts as not filled.
    """
    if column.code not in df.columns and not column.required:
        return pd.Series(False, index=df.index, dtype=pd.BooleanDtype())
    filled = _string_column(df, column.code).str.strip().ne("").fillna(False)
    return filled.astype(pd.BooleanDtype())


# --- input access ---------------------------------------------------------------------


def _column(df: pd.DataFrame, code: str) -> pd.Series:
    if code not in df.columns:
        raise FeatureInputError(f"Column {code} is missing; validate the responses")
    return df[code]


def _integer_column(df: pd.DataFrame, code: str) -> pd.Series:
    column = _column(df, code)
    if column.dtype != pd.Int64Dtype():
        raise FeatureInputError(
            f"Column {code} is not Int64; validate the responses first"
        )
    return column


def _string_column(df: pd.DataFrame, code: str) -> pd.Series:
    column = _column(df, code)
    # The reader's string dtype keeps empty cells as pd.NA; pandas' default ``str``
    # dtype would turn them into NaN and comparisons into False.
    if not isinstance(column.dtype, pd.StringDtype) or column.dtype.na_value is not (
        pd.NA
    ):
        raise FeatureInputError(
            f"Column {code} is not a string column; validate the responses first"
        )
    return column
