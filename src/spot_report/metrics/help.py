"""Help-seeking metrics (``help.*``): ``HELPNEED`` and the help sources ``HELPALL``.

Architecture section 6.2.1, "Report v3 additions". Empty for now: the module exists and
is listed in ``DOMAINS`` so that the task that adds its metrics (roadmap R61) does not
touch ``metrics/domains.py``. Populations and ``n_missing`` come from
:mod:`spot_report.metrics.subgroups`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.metrics.types import MetricSet

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.metrics.registry import MetricDefinition
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["compute", "definitions"]

DOMAIN = "help"


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec`` (none yet)."""
    return ()


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The help-seeking metrics of one wave (none yet)."""
    return MetricSet()
