"""Diagnosis, help-source and treatment metrics.

Questions used: ``DIAGQ0`` (diagnosis yes/no, as the feature ``diagnosis``) and the
multi-select questions ``DIAGQ1`` (type of diagnosis), ``DIAGQ2`` (help sources) and
``DIAGQ3`` (treatment). Option codes, the "nobody" option of ``DIAGQ2`` and the
selected marker come from the questionnaire spec. Each of the three questions also
has an "other" choice without an option column: a pupil who chooses it has to type a
text, so a filled "other" text column counts as the option ``other``, after the
options of the spec (ADR 0004). Only whether the column is filled is used, never the
text (D14).

Populations
-----------
The definitions of the previous program, confirmed in ADR 0004:

* *diagnosis reported*: respondents with an answer to ``DIAGQ0``; an empty answer is
  not shown and counted in ``n_missing`` (D12).
* *type of diagnosis*: all respondents are the denominator (``n``); a respondent counts
  for a type if they reported a diagnosis and ticked the type. An empty option is not
  selected, the respondent stays in ``n`` (D12). ``n_missing`` is 0.
* *help source, help usage, help combinations, treatment*: respondents who reported a
  diagnosis (``diagnosed``). A respondent whose ``DIAGQ0`` is empty cannot be assigned
  and is counted in ``n_missing`` (not in ``n``); respondents without a diagnosis are
  simply not part of the group. Inside the group an empty option is not selected and
  the respondent stays in ``n`` (D12).

The ticked "nobody" option of ``DIAGQ2`` overrides the other help sources, as in the
previous program: such a respondent uses no help source (usage 0, empty combination).
This also holds for the optional clinic option and for a filled "other" (ADR 0004).
The raw tick of every option, "nobody" and "other" included, is still counted in
``diagnoses.help.<option>.diagnosed``.

"Other" counts like any option of its question (ADR 0004). The previous program counted
it per question but left it out of the number of help sources, of the help
combinations and of ``treatment_any``, so a pupil with only an "other" help source
counted as using no help.

Metric ids (a stored contract)
------------------------------
In the ids ``<option>`` is the option code of the spec in lowercase, followed by
``other`` (for 2026.1: ``DIAGQ1`` ``depr angs esst adhs ptbs bipo psyc bord other``,
``DIAGQ2`` ``niem haus kind schu psyo psya selb bera klin other``, ``DIAGQ3`` ``not medi
ther stat other``). Options that are optional in the spec and absent from the
responses count as not selected, so the ids do not depend on the file. The help ids
(``diagnoses.help.*``, ``help_usage``, ``help_patterns``) exist only for a spec with
``DIAGQ2``; spec 2026.2 has none, so they are neither registered nor computed for it
(roadmap R81 deletes them, ADR 0005 §3.15).

``diagnoses.diagnosis.reported``
    ``Proportion``: respondents who reported a diagnosis of those who answered.
``diagnoses.type.<option>``
    ``Proportion``: diagnosis type ticked by a diagnosed respondent, of all respondents.
``diagnoses.help.<option>.diagnosed``
    ``Proportion``: help source ticked, of the diagnosed.
``diagnoses.help_usage.sources.diagnosed``
    ``Distribution`` of the number of help sources per diagnosed respondent (the
    options of ``DIAGQ2`` except "nobody", and "other"), categories ``0 1 2 3 4plus``.
``diagnoses.help_patterns.combinations.diagnosed``
    ``PatternCounts``: respondents per exact combination of help sources (options of
    ``DIAGQ2`` except "nobody" in spec order, then ``other``; the empty combination is
    stored). The help-source chart picks its columns from it with ``top_patterns``.
``diagnoses.treatment.<option>.diagnosed``
    ``Proportion``: treatment option ticked (``not`` included), of the diagnosed.

Shares are derived by the presentation stage. Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import option_selected, other_given
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import (
    Distribution,
    Metric,
    MetricSet,
    PatternCounts,
    Proportion,
)
from spot_report.questionnaire import Question, QuestionKind

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["USAGE_CATEGORIES", "compute", "definitions"]

DOMAIN = "diagnoses"
SINCE = "2026.1"

DIAGNOSIS_QUESTION = "DIAGQ0"
DIAGNOSIS_FEATURE = "diagnosis"
TYPE_GROUP = "DIAGQ1"
HELP_GROUP = "DIAGQ2"
TREATMENT_GROUP = "DIAGQ3"

REPORTED_ID = "diagnoses.diagnosis.reported"
USAGE_ID = "diagnoses.help_usage.sources.diagnosed"
PATTERNS_ID = "diagnoses.help_patterns.combinations.diagnosed"

#: Categories of the help-source count; "4plus" is four or more. Stored, never rename.
USAGE_CATEGORIES: tuple[str, ...] = ("0", "1", "2", "3", "4plus")
_USAGE_TOP = len(USAGE_CATEGORIES) - 1


def type_id(option: str) -> str:
    return f"diagnoses.type.{option.lower()}"


def help_id(option: str) -> str:
    return f"diagnoses.help.{option.lower()}.diagnosed"


def treatment_id(option: str) -> str:
    return f"diagnoses.treatment.{option.lower()}.diagnosed"


def option_name(group: str, question: Question) -> str:
    """The option code of a multi-select column, e.g. ``SCHU`` for ``DIAGQ2[SCHU]``."""
    return question.code.removeprefix(f"{group}[").removesuffix("]")


def choices(spec: QuestionnaireSpec, group: str) -> tuple[Question, ...]:
    """The option columns of a question in spec order, then its "other" text column."""
    other = spec.other_text(group)
    return (*spec.multi_select_options(group), *(() if other is None else (other,)))


def _help_choices(spec: QuestionnaireSpec) -> tuple[Question, ...]:
    """The choices of ``DIAGQ2``, or none for a spec without it (2026.2).

    ``DIAGQ2`` was removed with questionnaire 2026.2 (help sources come from
    ``HELPALL``), so its ids are registered and computed only for specs that have it.
    Roadmap R81 deletes these ids altogether (ADR 0005 §3.15).
    """
    if HELP_GROUP not in spec.multi_select_groups:
        return ()
    return choices(spec, HELP_GROUP)


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for the options of ``spec``."""

    def definition(metric_id: str, kind: str, *items: str) -> MetricDefinition:
        return MetricDefinition(
            metric_id, kind, DOMAIN, (DIAGNOSIS_QUESTION, *items), SINCE
        )

    types = choices(spec, TYPE_GROUP)
    help_sources = _help_choices(spec)
    treatments = choices(spec, TREATMENT_GROUP)
    help_items = tuple(q.code for q in help_sources)
    help_definitions = (
        (
            *(
                definition(help_id(option_name(HELP_GROUP, q)), "proportion", q.code)
                for q in help_sources
            ),
            definition(USAGE_ID, "distribution", *help_items),
            definition(PATTERNS_ID, "pattern_counts", *help_items),
        )
        if help_sources
        else ()
    )
    return (
        MetricDefinition(
            REPORTED_ID, "proportion", DOMAIN, (DIAGNOSIS_QUESTION,), SINCE
        ),
        *(
            definition(type_id(option_name(TYPE_GROUP, q)), "proportion", q.code)
            for q in types
        ),
        *help_definitions,
        *(
            definition(
                treatment_id(option_name(TREATMENT_GROUP, q)), "proportion", q.code
            )
            for q in treatments
        ),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The diagnosis, help-source and treatment metrics; see the module docstring."""
    diagnosis = features[DIAGNOSIS_FEATURE]
    answered = diagnosis.notna()
    diagnosed = diagnosis.fillna(False).astype(bool)
    left_out = int((~answered).sum())

    metrics: dict[str, Metric] = {
        REPORTED_ID: Proportion.from_mask(diagnosed[answered], n_missing=left_out),
    }

    for question in choices(spec, TYPE_GROUP):
        ticked = _ticked(responses, question)
        metrics[type_id(option_name(TYPE_GROUP, question))] = Proportion.from_mask(
            ticked & diagnosed
        )

    # Everything below is about the diagnosed respondents only.
    help_sources = _help_choices(spec)
    if help_sources:
        for question in help_sources:
            metrics[help_id(option_name(HELP_GROUP, question))] = _among_diagnosed(
                _ticked(responses, question), diagnosed, left_out
            )

        effective = _effective_help(responses, help_sources, diagnosed)
        usage = effective.sum(axis=1).map(
            lambda k: USAGE_CATEGORIES[min(k, _USAGE_TOP)]
        )
        metrics[USAGE_ID] = Distribution.from_values(
            usage, USAGE_CATEGORIES, n_missing=left_out
        )
        metrics[PATTERNS_ID] = PatternCounts.from_selections(
            effective, n_missing=left_out
        )

    for question in choices(spec, TREATMENT_GROUP):
        metrics[treatment_id(option_name(TREATMENT_GROUP, question))] = (
            _among_diagnosed(_ticked(responses, question), diagnosed, left_out)
        )
    return MetricSet(metrics)


def _ticked(responses: pd.DataFrame, question: Question) -> pd.Series:
    """Plain boolean Series: option ticked or "other" text filled (empty or absent
    column: not selected)."""
    if question.kind is QuestionKind.FREE_TEXT:
        return other_given(responses, question).astype(bool)
    return option_selected(responses, question).astype(bool)


def _among_diagnosed(
    ticked: pd.Series, diagnosed: pd.Series, n_missing: int
) -> Proportion:
    return Proportion.from_mask(ticked[diagnosed], n_missing=n_missing)


def _effective_help(
    responses: pd.DataFrame,
    help_sources: tuple[Question, ...],
    diagnosed: pd.Series,
) -> pd.DataFrame:
    """Help sources the diagnosed use: one boolean column per option except "nobody".

    Columns are named by option code, in spec order, then ``other``. The "nobody"
    option, if ticked, clears all other options of that respondent, "other" included.
    """
    nobody = pd.Series(False, index=responses.index)
    chosen: dict[str, pd.Series] = {}
    for question in help_sources:
        ticked = _ticked(responses, question)
        if question.none_option:
            nobody |= ticked
        else:
            chosen[option_name(HELP_GROUP, question)] = ticked
    table = pd.DataFrame(chosen, index=responses.index).loc[diagnosed]
    table.loc[nobody[diagnosed], :] = False
    return table
