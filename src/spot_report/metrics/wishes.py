"""Wishes metrics (``wishes.*``): the yes/no question ``ANGE1``.

Architecture section 6.2.1, "Report v3 additions"; the id is that of ADR 0005
appendix A.1.

``wishes.suggestion.reported``
    ``Proportion`` of the yes code of ``ANGE1`` (``yes_code`` of the spec) among the
    respondents who answered it. An empty ``ANGE1`` means the question was not shown
    and is ``n_missing`` (D12). The whole school only; the id has no subgroups.

A spec without a yes/no question ``ANGE1`` (2026.1) gets no id. The free text
``ANGE2`` is never read, not even whether it is filled, and no wish categories are
computed here: they come from the wishes file of the input bundle (ADR 0005 §3.17).
Nothing is suppressed here; populations and counts come from
:mod:`spot_report.metrics.subgroups`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.features import yes_no
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import MetricSet
from spot_report.questionnaire import QuestionKind

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["SUGGESTION_ID", "SUGGESTION_QUESTION", "compute", "definitions"]

DOMAIN = "wishes"
SINCE = "2026.2"

SUGGESTION_QUESTION = "ANGE1"
SUGGESTION_ID = "wishes.suggestion.reported"


def _has_suggestion_question(spec: QuestionnaireSpec) -> bool:
    if SUGGESTION_QUESTION not in spec.known_columns:
        return False
    question = spec.question(SUGGESTION_QUESTION)
    return question.kind is QuestionKind.SINGLE_CHOICE and question.yes_code is not None


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec`` (module docstring)."""
    if not _has_suggestion_question(spec):
        return ()
    return (
        MetricDefinition(
            SUGGESTION_ID, "proportion", DOMAIN, (SUGGESTION_QUESTION,), SINCE
        ),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The wishes metrics of one wave; see the module docstring."""
    if not _has_suggestion_question(spec):
        return MetricSet()
    return MetricSet(
        {
            SUGGESTION_ID: subgroups.proportion(
                yes_no(responses, spec, SUGGESTION_QUESTION)
            )
        }
    )
