"""Stigma metrics (``STIG``): one summary per item, for everybody and for subgroups.

Questions used: the five single-item columns of the scale ``STIG`` in the
questionnaire spec, in spec order (``item1`` to ``item5`` are the first to the fifth
column). The items are not combined into a score; each item stands for itself and is
reported by position only.

Scoring (ADR 0005 §2.5, §3.6, §3.8)
-----------------------------------
Every statistic is computed from the item scores of :func:`features.scored_items`, never
from the raw answers: an item listed under ``reverse`` in the spec (items 1 and 3) is
scored ``min + max - answer``, so that a higher value is more favourable for every
item. This module reverses nothing itself.

Populations (decision D12, architecture section 6.2.1)
------------------------------------------------------
Membership comes from :mod:`spot_report.metrics.subgroups`:

* *all respondents*: respondents who answered the item; an empty answer counts in
  ``n_missing``, so ``n + n_missing`` is the number of respondents.
* a subgroup: its members. Respondents outside it, and respondents whose membership is
  undeterminable (empty ``DQSEX`` or ``DQSTUFE``, ``burdened`` ``NA``), are not part of
  it and are not counted as missing. Within the group, an empty item answer counts in
  ``n_missing``.

Statistics are those of :meth:`Summary.from_values`: SD with ``ddof=1`` (``None`` for
a single value), quartiles linear. The previous program printed the SD of a single value
as "nan"; here it is ``None``.

Metric ids (a stored contract), ``N`` = 1 to 5
----------------------------------------------
``stigma.stig.itemN``
    ``Summary`` of item ``N`` over all respondents who answered it.
``stigma.stig.itemN.burdened``, ``stigma.stig.itemN.nonburdened``
    The same among the respondents with ``burdened`` ``True`` or ``False``.
``stigma.stig.item1.<sub>``, ``stigma.stig.item5.<sub>``
    The same for the crosstab set of ``<sub>``: gender (``w m d``), level (``gym1`` to
    ``gym4``) and level x gender (``gym1_w`` to ``gym4_d``), each in spec order.

Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.features import scored_items
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "BURDENED_SUBGROUP",
    "CROSSTAB_POSITIONS",
    "compute",
    "definitions",
    "item_id",
    "item_suffixes",
]

DOMAIN = "stigma"
SINCE = "2026.1"

#: Name of the scale in the questionnaire spec (the neutral alias of the instrument).
STIG_SCALE = "STIG"
BURDENED_SUBGROUP = subgroups.BURDENED
#: Positions (1-based) of the items that also have the crosstab set (ADR 0005 A.1).
CROSSTAB_POSITIONS = (1, 5)


def item_id(position: int, subgroup: str | None = None) -> str:
    """Metric id of the item at ``position`` (1-based), optionally for a subgroup."""
    base = f"{DOMAIN}.stig.item{position}"
    return base if subgroup is None else subgroups.subgroup_id(base, subgroup)


def item_suffixes(spec: QuestionnaireSpec, position: int) -> tuple[str, ...]:
    """The subgroup suffixes the item at ``position`` has for ``spec``.

    Burden groups for every item; the crosstab set for the items of
    :data:`CROSSTAB_POSITIONS`.
    """
    suffixes = subgroups.burden_suffixes(spec)
    if position in CROSSTAB_POSITIONS:
        suffixes += subgroups.crosstab_suffixes(spec)
    return suffixes


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec``."""
    columns = spec.scale(STIG_SCALE).columns
    return tuple(
        MetricDefinition(
            item_id(position, suffix),
            "summary",
            DOMAIN,
            (code, *(() if suffix is None else subgroups.subgroup_items(spec, suffix))),
            SINCE,
        )
        for position, code in enumerate(columns, start=1)
        for suffix in (None, *item_suffixes(spec, position))
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The stigma metrics of one wave; see the module docstring for the ids."""
    scores = scored_items(responses, spec.scale(STIG_SCALE))
    populations: dict[str, pd.Series] = {}
    metrics: dict[str, Metric] = {}
    for position, code in enumerate(scores.columns, start=1):
        metrics[item_id(position)] = subgroups.summary(scores[code])
        for suffix in item_suffixes(spec, position):
            if suffix not in populations:
                populations[suffix] = subgroups.membership(
                    responses, features, spec, suffix
                )
            metrics[item_id(position, suffix)] = subgroups.summary(
                scores[code], populations[suffix]
            )
    return MetricSet(metrics)
