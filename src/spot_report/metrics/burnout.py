"""Burnout metrics (School Burnout Inventory, SBI): subscales, total and items.

Everything is read from the feature table (architecture section 6.5) or from the item
scores of :func:`features.scored_items`: the per-person sums ``sbi_<subscale>_sum`` of
every subscale in the questionnaire spec (subscale name in lowercase) and
``sbi_total_sum`` over all items of the scale. The subscales and their items are those
of the spec; no subscale name or column code is hard-coded here.

Scoring (ADR 0005 §3.8, Q7)
---------------------------
All numbers are on the scored basis of the spec: for questionnaire 2026.1 (answers 0-5)
the scale has ``item_offset`` 1, so every sum and every item score is on the 1-6 basis
of questionnaire 2026.2. The item summaries use :func:`features.scored_items`; this
module applies no offset itself and never reads a raw answer for a score.

Populations (decision D12, architecture section 6.2.1)
------------------------------------------------------
Membership comes from :mod:`spot_report.metrics.subgroups`:

* *all respondents*: respondents whose sum could be computed, i.e. who answered every
  item of the subscale (or of the scale for the total); for an item metric, who
  answered the item. The others are counted in ``n_missing``, so ``n + n_missing`` is
  the number of respondents. The previous program summed the answered items of a person
  and only treated a person as missing when all items were empty; a partial sum is not
  computed here (D12). Complete data gives identical numbers.
* a subgroup: its members. Respondents outside it, and respondents whose membership is
  undeterminable (empty ``DQSEX`` or ``DQSTUFE``, ``burdened`` ``NA``), are not part of
  it and are not counted as missing. Within the group, a missing sum counts in
  ``n_missing``.

Statistics are those of :meth:`Summary.from_values`: mean and SD of the per-person
values, SD with ``ddof=1`` (``None`` for a single value; the previous program showed
0.00), quartiles linear.

The scatter plot of burnout against the ``RES`` sum in the previous report is a chart
of person-level values (architecture section 10), not a metric: the chart reads the
features ``sbi_total_sum`` and ``res_sum`` itself, nothing is computed here for it.

Metric ids (a stored contract), ``<subscale>`` = subscale name of the spec in lowercase
(for 2026.1 and 2026.2: ``exhaustion``, ``cynicism``), ``N`` = 1 to the number of items
----------------------------------------------------------------------------------
``burnout.sbi.<subscale>``
    ``Summary`` of the subscale sum over the respondents who answered all its items.
``burnout.sbi.<subscale>.<sub>``
    The same for the level subgroups (``gym1`` to ``gym4``, from the spec's ``DQSTUFE``
    codes) and ``burdened`` / ``nonburdened``.
``burnout.sbi.total``
    ``Summary`` of the sum over all items of the scale.
``burnout.sbi.total.<sub>``
    The same for the crosstab set (gender ``w m d``, level ``gym1`` to ``gym4``, level
    x gender ``gym1_w`` to ``gym4_d``) and ``burdened`` / ``nonburdened``.
``burnout.sbi.itemN``
    ``Summary`` of the scored item at position ``N`` (the order of the scale's columns
    in the spec) over all respondents who answered it. No subgroups.

Nothing is suppressed here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from spot_report.features import SBI_SCALE, sbi_subscale_column, scored_items
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet

if TYPE_CHECKING:
    import pandas as pd

    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "TOTAL_SEGMENT",
    "compute",
    "definitions",
    "item_id",
    "subscale_id",
    "subscale_suffixes",
    "total_suffixes",
]

DOMAIN = "burnout"
SINCE = "2026.1"

#: Last id segment of the total score.
TOTAL_SEGMENT = "total"


def subscale_id(subscale: str, suffix: str | None = None) -> str:
    """Metric id of an SBI subscale (its spec name) or of the total (``"total"``).

    With ``suffix``, the id of the subgroup.
    """
    base = f"{DOMAIN}.sbi.{subscale.lower()}"
    return base if suffix is None else subgroups.subgroup_id(base, suffix)


def item_id(position: int) -> str:
    """Metric id of the SBI item at ``position`` (1-based, spec column order)."""
    return f"{DOMAIN}.sbi.item{position}"


def subscale_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The subgroup suffixes of a subscale: the levels and the burden groups."""
    return (*subgroups.level_suffixes(spec), *subgroups.burden_suffixes(spec))


def total_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The subgroup suffixes of the total: the crosstab set and the burden groups."""
    return (*subgroups.crosstab_suffixes(spec), *subgroups.burden_suffixes(spec))


def _sum_metrics(
    spec: QuestionnaireSpec,
) -> tuple[tuple[str, str, tuple[str, ...], tuple[str, ...]], ...]:
    """``(segment, feature column, items, suffixes)`` of every sum, subscales first."""
    sbi = spec.scale(SBI_SCALE)
    return (
        *(
            (
                sub.name.lower(),
                sbi_subscale_column(sub.name),
                sub.columns,
                subscale_suffixes(spec),
            )
            for sub in sbi.subscales
        ),
        (TOTAL_SEGMENT, "sbi_total_sum", sbi.columns, total_suffixes(spec)),
    )


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec``."""
    sums = tuple(
        MetricDefinition(
            subscale_id(segment, suffix),
            "summary",
            DOMAIN,
            (
                *items,
                *(() if suffix is None else subgroups.subgroup_items(spec, suffix)),
            ),
            SINCE,
        )
        for segment, _, items, suffixes in _sum_metrics(spec)
        for suffix in (None, *suffixes)
    )
    items = tuple(
        MetricDefinition(item_id(position), "summary", DOMAIN, (code,), SINCE)
        for position, code in enumerate(spec.scale(SBI_SCALE).columns, start=1)
    )
    return (*sums, *items)


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The burnout metrics of one wave; see the module docstring for the ids."""
    populations: dict[str, pd.Series] = {}
    metrics: dict[str, Metric] = {}
    for segment, column, _, suffixes in _sum_metrics(spec):
        sums = features[column]
        metrics[subscale_id(segment)] = subgroups.summary(sums)
        for suffix in suffixes:
            if suffix not in populations:
                populations[suffix] = subgroups.membership(
                    responses, features, spec, suffix
                )
            metrics[subscale_id(segment, suffix)] = subgroups.summary(
                sums, populations[suffix]
            )
    scores = scored_items(responses, spec.scale(SBI_SCALE))
    for position, code in enumerate(scores.columns, start=1):
        metrics[item_id(position)] = subgroups.summary(scores[code])
    return MetricSet(metrics)
