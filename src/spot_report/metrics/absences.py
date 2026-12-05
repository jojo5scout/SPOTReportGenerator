"""Absence metrics: whether students missed school and for how long.

Questions used: ``FEHLTAGQ0`` (yes/no: any absence) and ``FEHLTAGQ1`` (the follow-up
question: amount of absence, answer buckets in the order of the questionnaire spec).
The yes code of ``FEHLTAGQ0`` and the bucket codes come from the spec.

Populations (decision D12, display conditions are not modelled)
---------------------------------------------------------------
* *any absence*: respondents with an answer to ``FEHLTAGQ0``; an empty answer counts
  in ``n_missing``.
* *absence buckets*: respondents with an answer to ``FEHLTAGQ1``; an empty answer
  counts in ``n_missing`` (so ``n + n_missing`` is the number of respondents, and
  respondents who were not shown the follow-up question are among the missing).
  The population is "answered the question", not "answered yes to ``FEHLTAGQ0``".

The previous program differs in both denominators: it divided the "any absence" count
by all respondents (an empty ``FEHLTAGQ0`` counted as no) and restricted the buckets to
respondents with the yes answer, dividing by all of them (an empty ``FEHLTAGQ1`` stayed
in the denominator). On clean data (every yes answer has a bucket, no bucket without a
yes answer) the numbers are identical.

Metric ids (a stored contract)
------------------------------
``absences.absence.reported``
    ``Proportion``: respondents who reported an absence, of those who answered.
``absences.days.distribution``
    ``Distribution`` of the answers to ``FEHLTAGQ1`` over the spec's codes, in spec
    order (``FE01 FE05 FE10 FE20`` for 2026.1).

``absences.absence.reported.<sub>``
    ``Proportion`` for a subgroup (ADR 0005 appendix A.1): the crosstab set of
    :func:`~spot_report.metrics.subgroups.crosstab_suffixes` (``w m d``, ``gym1`` ...,
    ``gym1_w`` ...) and ``burdened nonburdened burdened_diagnosed
    burdened_not_diagnosed``. ``n`` = members who answered ``FEHLTAGQ0``.
``absences.days.distribution.{burdened,nonburdened}``
    ``Distribution`` of ``FEHLTAGQ1`` among the group members who answered it.
``absences.days.6plus.burdened_not_diagnosed``
    ``Proportion``: ``k`` = members whose ``FEHLTAGQ1`` is in the spec's code group
    ``6plus`` ("6 days or more"), ``n`` = members who answered ``FEHLTAGQ0``. This is
    the documented exception to D12 of architecture 6.2.1: a "no" to ``FEHLTAGQ0``
    counts as fewer than 6 days (the display condition of ``FEHLTAGQ1`` is used), and a
    member with an empty ``FEHLTAGQ0`` is ``n_missing``. Only for a spec that defines
    the code group (2026.2).

A suffix whose question the spec lacks is not offered by ``subgroups`` and its id is
neither registered nor computed. Every id has ``comparable_since="2026.2"``: the two
questions changed meaning with 2026.2 (ADR 0005 section 3.8), so numbers of 2026.1 are
not comparable with later ones.

Shares are derived by the presentation stage. Nothing is suppressed here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import yes_no
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["compute", "definitions"]

DOMAIN = "absences"
SINCE = "2026.1"
#: The questions changed meaning with 2026.2 (ADR 0005 section 3.8, Q8).
COMPARABLE_SINCE = "2026.2"

ANY_QUESTION = "FEHLTAGQ0"
DAYS_QUESTION = "FEHLTAGQ1"
#: Name of the code group of ``FEHLTAGQ1`` that means "6 days or more".
SIX_PLUS_GROUP = "6plus"

REPORTED_ID = "absences.absence.reported"
DAYS_ID = "absences.days.distribution"
SIX_PLUS_ID = "absences.days.6plus"

_DAYS_SUFFIXES = (subgroups.BURDENED, subgroups.NONBURDENED)
_SIX_PLUS_SUFFIXES = (subgroups.BURDENED_NOT_DIAGNOSED,)


@dataclass(frozen=True)
class _Inputs:
    """What every metric of one wave reads."""

    responses: pd.DataFrame
    features: pd.DataFrame


@dataclass(frozen=True)
class _Planned:
    """One metric of the spec: its registry entry and how it is computed."""

    definition: MetricDefinition
    compute: Callable[[_Inputs], Metric]


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec`` (module docstring)."""
    return tuple(planned.definition for planned in _plan(spec))


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The absence metrics of one wave; see the module docstring for the ids."""
    inputs = _Inputs(responses, features)
    return MetricSet(
        {planned.definition.id: planned.compute(inputs) for planned in _plan(spec)}
    )


# --- plan ----------------------------------------------------------------------------


def _plan(spec: QuestionnaireSpec) -> tuple[_Planned, ...]:
    categories = spec.question(DAYS_QUESTION).codes
    planned: list[_Planned] = []

    def add(
        base: str,
        kind: str,
        items: tuple[str, ...],
        suffix: str | None,
        run: Callable[[_Inputs, pd.Series | None], Metric],
    ) -> None:
        if suffix is None:
            metric_id, population_items = base, ()
        else:
            metric_id = subgroups.subgroup_id(base, suffix)
            population_items = subgroups.subgroup_items(spec, suffix)

        def compute_one(inputs: _Inputs) -> Metric:
            population = (
                None
                if suffix is None
                else subgroups.membership(
                    inputs.responses, inputs.features, spec, suffix
                )
            )
            return run(inputs, population)

        planned.append(
            _Planned(
                MetricDefinition(
                    metric_id,
                    kind,
                    DOMAIN,
                    (*items, *population_items),
                    SINCE,
                    COMPARABLE_SINCE,
                ),
                compute_one,
            )
        )

    def reported(inputs: _Inputs, population: pd.Series | None) -> Metric:
        return subgroups.proportion(
            yes_no(inputs.responses, spec, ANY_QUESTION), population
        )

    def days(inputs: _Inputs, population: pd.Series | None) -> Metric:
        return subgroups.distribution(
            inputs.responses[DAYS_QUESTION], categories, population
        )

    reported_suffixes = (
        None,
        *subgroups.crosstab_suffixes(spec),
        *subgroups.burden_suffixes(spec),
        *subgroups.burden_group_suffixes(spec),
    )
    for suffix in reported_suffixes:
        add(REPORTED_ID, "proportion", (ANY_QUESTION,), suffix, reported)
    add(DAYS_ID, "distribution", (DAYS_QUESTION,), None, days)
    for suffix in _offered(spec, _DAYS_SUFFIXES):
        add(DAYS_ID, "distribution", (DAYS_QUESTION,), suffix, days)

    six_plus = _six_plus_codes(spec)
    if six_plus:

        def long_absence(inputs: _Inputs, population: pd.Series | None) -> Metric:
            return subgroups.proportion(
                _long_absence(inputs.responses, spec, six_plus), population
            )

        for suffix in _offered(spec, _SIX_PLUS_SUFFIXES):
            add(
                SIX_PLUS_ID,
                "proportion",
                (ANY_QUESTION, DAYS_QUESTION),
                suffix,
                long_absence,
            )
    return tuple(planned)


def _offered(spec: QuestionnaireSpec, suffixes: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(s for s in suffixes if subgroups.is_available(spec, s))


def _six_plus_codes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """The codes of the "6 days or more" group of ``FEHLTAGQ1`` (empty: no group)."""
    for group in spec.groups_of(DAYS_QUESTION):
        if group.name == SIX_PLUS_GROUP:
            return group.codes
    return ()


def _long_absence(
    responses: pd.DataFrame, spec: QuestionnaireSpec, codes: tuple[str, ...]
) -> pd.Series:
    """``FEHLTAGQ1`` in the group; ``NA`` where ``FEHLTAGQ0`` is empty (D12 exception).

    A respondent who answered ``FEHLTAGQ0`` but not ``FEHLTAGQ1`` (typically "no") is
    in the denominator and counts as fewer than 6 days.
    """
    answered_any = yes_no(responses, spec, ANY_QUESTION).notna()
    in_group = (
        responses[DAYS_QUESTION]
        .astype(pd.StringDtype())
        .isin(codes)
        .astype(pd.BooleanDtype())
    )
    in_group = in_group.fillna(False).astype(pd.BooleanDtype())
    return in_group.where(answered_any, pd.NA)
