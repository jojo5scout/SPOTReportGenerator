"""Resilience metrics (``RES``): the sum score overall, by symptom load.

Questions used: the items of the scale ``RES`` in the questionnaire spec. The per-person
sum ``res_sum`` and the flag ``burdened`` come from the feature table (architecture
section 6.5). No column code is hard-coded here.

Populations (decision D12)
--------------------------
The sum is computed only if every item was answered; the others have no sum.

* *all respondents*: respondents with a sum; the others are counted in ``n_missing``, so
  ``n + n_missing`` is the number of respondents. The previous program summed the
  answered items of a person and only treated a person as missing when all items were
  empty; a partial sum is not computed here (D12). Complete data gives identical
  numbers.
* *burdened*: respondents with ``burdened == True`` (PHQ-9 or GAD-7 at or above 10).
  Respondents with ``burdened`` ``False`` or ``NA`` are not part of the group and are
  not counted as missing. Within the group, a missing sum is counted in ``n_missing``.
* *non-burdened*: respondents with ``burdened == False``, i.e. both symptom scores
  present and below their cut-offs (ADR 0004). Respondents with ``burdened`` ``NA`` (one
  score below its cut-off and the other missing, which could be 10 or more) are in
  neither group and not counted as missing. The previous program also counted them as
  non-burdened; with complete symptom data the two definitions agree. Within the group,
  a missing sum is counted in ``n_missing``.

Statistics are those of :meth:`Summary.from_values`: SD with ``ddof=1`` (``None`` for a
single value; the previous program showed 0.00), quartiles linear.

Metric ids (a stored contract)
------------------------------
``resilience.res.total``
    ``Summary`` of the sum over the respondents with a sum.
``resilience.res.total.burdened``
    The same among the burdened respondents.
``resilience.res.total.nonburdened``
    The same among the non-burdened respondents (definition above).
``resilience.res.total.<sub>``
    The same for the crosstab set of ADR 0005 appendix A.1 / A.2 (architecture section
    6.2.1): gender (``w m d``), level (``gym1`` ...) and level x gender (``gym1_w``
    ...), the suffixes taken from the spec in spec order.

Membership and the counting of ``n`` / ``n_missing`` come from
:mod:`spot_report.metrics.subgroups`. A respondent whose gender or level is empty
belongs to no population defined by that column and is not counted as missing; inside
a population, a respondent without a sum is ``n_missing`` (D12), whatever the reason;
the language of the response plays no part. All ids exist for every spec, since ``RES``,
``DQSEX`` and ``DQSTUFE`` are in 2026.1 as well.

Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.features import RES_SCALE
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "BURDENED_SUBGROUP",
    "NONBURDENED_SUBGROUP",
    "TOTAL_ID",
    "compute",
    "definitions",
    "total_id",
]

DOMAIN = "resilience"
SINCE = "2026.1"

BURDENED_SUBGROUP = "burdened"
NONBURDENED_SUBGROUP = "nonburdened"
TOTAL_ID = f"{DOMAIN}.res.total"


def total_id(subgroup: str | None = None) -> str:
    """Metric id of the sum summary, optionally for a subgroup."""
    return TOTAL_ID if subgroup is None else subgroups.subgroup_id(TOTAL_ID, subgroup)


def _suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The subgroup suffixes of the sum: burden groups, then the crosstab set."""
    return (
        BURDENED_SUBGROUP,
        NONBURDENED_SUBGROUP,
        *subgroups.crosstab_suffixes(spec),
    )


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec``."""
    columns = spec.scale(RES_SCALE).columns
    return (
        MetricDefinition(TOTAL_ID, "summary", DOMAIN, columns, SINCE),
        *(
            MetricDefinition(
                total_id(suffix),
                "summary",
                DOMAIN,
                (*columns, *subgroups.subgroup_items(spec, suffix)),
                SINCE,
            )
            for suffix in _suffixes(spec)
        ),
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The resilience metrics of one wave; see the module docstring for the ids."""
    sums = features["res_sum"]
    metrics: dict[str, Metric] = {TOTAL_ID: subgroups.summary(sums)}
    for suffix in _suffixes(spec):
        population = subgroups.membership(responses, features, spec, suffix)
        metrics[total_id(suffix)] = subgroups.summary(sums, population)
    return MetricSet(metrics)
