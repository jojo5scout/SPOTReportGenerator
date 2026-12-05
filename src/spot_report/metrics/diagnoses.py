"""Diagnosis, diagnosis-type and treatment metrics.

Questions used: ``DIAGQ0`` (diagnosis yes/no, as the feature ``diagnosis``) and the
multi-select questions ``DIAGQ1`` (type of diagnosis) and ``DIAGQ3`` (treatment).
Option codes and the selected marker come from the questionnaire spec. Both questions
also have an "other" choice without an option column: a pupil who chooses it has to
type a text, so a filled "other" text column counts as the option ``other``, after the
options of the spec (ADR 0004). Only whether the column is filled is used, never the
text (D14).

Populations
-----------
* *diagnosis*: all respondents who answered ``DIAGQ0`` (``n``); an empty answer is
  ``n_missing``. Report v3 (ADR 0005 appendix A.1).
* *treatment, any option*: like the treatment options below, from the feature
  ``treatment_any``.

The definitions of the previous program, confirmed in ADR 0004, for the rest:

* *type of diagnosis*: all respondents are the denominator (``n``); a respondent counts
  for a type if they reported a diagnosis and ticked the type. An empty option is not
  selected, the respondent stays in ``n`` (D12). ``n_missing`` is 0.
* *treatment*: respondents who reported a diagnosis (``diagnosed``). A respondent whose
  ``DIAGQ0`` is empty cannot be assigned and is counted in ``n_missing`` (not in
  ``n``); respondents without a diagnosis are simply not part of the group. Inside the
  group an empty option is not selected and the respondent stays in ``n`` (D12).

Metric ids (a stored contract)
------------------------------
``diagnoses.diagnosis.distribution``
    ``Distribution`` of ``DIAGQ0`` over the answer codes of the spec, in spec order
    (2026.1: ``Ja Nein``; 2026.2: ``Ja Nein NOANS``). Replaces
    ``diagnoses.diagnosis.reported`` (ADR 0005 appendix A.1).
``diagnoses.treatment.any.diagnosed``
    ``Proportion``: at least one treatment (the feature ``treatment_any``: any option
    other than the spec's ``none_option``, or a filled "other"), of the diagnosed.

In the ids ``<option>`` is the option code of the spec in lowercase, followed by
``other`` (for 2026.1: ``DIAGQ1`` ``depr angs esst adhs ptbs bipo psyc bord other``,
``DIAGQ3`` ``not medi ther stat other``; for 2026.2: ``DIAGQ3`` ``notrn medi ther
other``). Options that are optional in the spec and
absent from the responses count as not selected, so the ids do not depend on the file.

``diagnoses.type.<option>``
    ``Proportion``: diagnosis type ticked by a diagnosed respondent, of all respondents.
``diagnoses.treatment.<option>.diagnosed``
    ``Proportion``: treatment option ticked (``not`` included), of the diagnosed.

Shares are derived by the presentation stage. Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import option_selected, other_given
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet, Proportion
from spot_report.questionnaire import Question, QuestionKind

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["compute", "definitions"]

DOMAIN = "diagnoses"
SINCE = "2026.1"

DIAGNOSIS_QUESTION = "DIAGQ0"
DIAGNOSIS_FEATURE = "diagnosis"
TYPE_GROUP = "DIAGQ1"
TREATMENT_GROUP = "DIAGQ3"
TREATMENT_ANY_FEATURE = "treatment_any"

DISTRIBUTION_ID = "diagnoses.diagnosis.distribution"
TREATMENT_ANY_ID = "diagnoses.treatment.any.diagnosed"


def type_id(option: str) -> str:
    return f"diagnoses.type.{option.lower()}"


def treatment_id(option: str) -> str:
    return f"diagnoses.treatment.{option.lower()}.diagnosed"


def option_name(group: str, question: Question) -> str:
    """The option code of a multi-select column, e.g. ``MEDI`` for ``DIAGQ3[MEDI]``."""
    return question.code.removeprefix(f"{group}[").removesuffix("]")


def choices(spec: QuestionnaireSpec, group: str) -> tuple[Question, ...]:
    """The option columns of a question in spec order, then its "other" text column."""
    other = spec.other_text(group)
    return (*spec.multi_select_options(group), *(() if other is None else (other,)))


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for the options of ``spec``."""

    def definition(metric_id: str, kind: str, *items: str) -> MetricDefinition:
        return MetricDefinition(
            metric_id, kind, DOMAIN, (DIAGNOSIS_QUESTION, *items), SINCE
        )

    types = choices(spec, TYPE_GROUP)
    treatments = choices(spec, TREATMENT_GROUP)
    return (
        definition(DISTRIBUTION_ID, "distribution"),
        *(
            definition(type_id(option_name(TYPE_GROUP, q)), "proportion", q.code)
            for q in types
        ),
        *(
            definition(
                treatment_id(option_name(TREATMENT_GROUP, q)), "proportion", q.code
            )
            for q in treatments
        ),
        definition(TREATMENT_ANY_ID, "proportion", *(q.code for q in treatments)),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The diagnosis, diagnosis-type and treatment metrics; see the module docstring."""
    diagnosis = features[DIAGNOSIS_FEATURE]
    answered = diagnosis.notna()
    diagnosed = diagnosis.fillna(False).astype(bool)
    left_out = int((~answered).sum())

    metrics: dict[str, Metric] = {
        DISTRIBUTION_ID: subgroups.distribution(
            responses[DIAGNOSIS_QUESTION], spec.question(DIAGNOSIS_QUESTION).codes
        )
    }

    for question in choices(spec, TYPE_GROUP):
        ticked = _ticked(responses, question)
        metrics[type_id(option_name(TYPE_GROUP, question))] = Proportion.from_mask(
            ticked & diagnosed
        )

    # Everything below is about the diagnosed respondents only.
    for question in choices(spec, TREATMENT_GROUP):
        metrics[treatment_id(option_name(TREATMENT_GROUP, question))] = (
            _among_diagnosed(_ticked(responses, question), diagnosed, left_out)
        )
    metrics[TREATMENT_ANY_ID] = _among_diagnosed(
        features[TREATMENT_ANY_FEATURE].astype(bool), diagnosed, left_out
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
