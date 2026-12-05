"""Demography metrics: number of respondents, gender and school level.

The number of respondents is the number of response rows (a
:class:`~spot_report.metrics.types.Count`). It is the most important number of the
report, used in the methods section and by the privacy rules, so it has a metric of
its own (ADR 0004) instead of being read from a question.

Every other metric is a :class:`~spot_report.metrics.types.Distribution` over the
answer codes of the questionnaire spec, in spec order. Following decision D12, a
respondent who left the question empty is not counted in the distribution (``n``) but
in ``n_missing``; ``n + n_missing`` is always the number of respondents.

Metric ids (a stored contract)
------------------------------
``demography.respondents.count``
    ``Count``: the number of response rows.
``demography.gender.distribution``
    ``DQSEX`` over the spec's answer codes.
``demography.level.distribution``
    ``DQSTUFE`` over the spec's answer codes.

Shares and percentages are derived by the presentation stage, not stored here.
Nothing is suppressed here: the minimum group size rule lives in ``present/privacy.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Count, Distribution, MetricSet

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["compute", "definitions"]

DOMAIN = "demography"
SINCE = "2026.1"

GENDER_COLUMN = "DQSEX"
LEVEL_COLUMN = "DQSTUFE"

RESPONDENTS_ID = "demography.respondents.count"
GENDER_ID = "demography.gender.distribution"
LEVEL_ID = "demography.level.distribution"


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain."""
    return (
        MetricDefinition(RESPONDENTS_ID, "count", DOMAIN, (spec.response_id,), SINCE),
        MetricDefinition(GENDER_ID, "distribution", DOMAIN, (GENDER_COLUMN,), SINCE),
        MetricDefinition(LEVEL_ID, "distribution", DOMAIN, (LEVEL_COLUMN,), SINCE),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The demography metrics of one wave; see the module docstring for the ids."""
    return MetricSet(
        {
            RESPONDENTS_ID: Count(len(responses)),
            GENDER_ID: _distribution(
                responses, GENDER_COLUMN, spec.question(GENDER_COLUMN).codes
            ),
            LEVEL_ID: _distribution(
                responses, LEVEL_COLUMN, spec.question(LEVEL_COLUMN).codes
            ),
        }
    )


def _distribution(
    responses: pd.DataFrame, column: str, categories: tuple[str, ...]
) -> Distribution:
    """Count the answers of ``column``; empty answers go to ``n_missing`` (D12)."""
    answers = responses[column]
    answered = answers.notna()
    return Distribution.from_values(
        answers[answered], categories, n_missing=int((~answered).sum())
    )
