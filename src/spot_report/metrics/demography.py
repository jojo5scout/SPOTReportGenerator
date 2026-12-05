"""Demography metrics: respondents, gender, level, age, language.

The number of respondents is the number of response rows (a
:class:`~spot_report.metrics.types.Count`). It is the most important number of the
report, used in the methods section and by the privacy rules, so it has a metric of
its own (ADR 0004) instead of being read from a question.

Every other metric is a :class:`~spot_report.metrics.types.Distribution` over the
answer codes of the questionnaire spec, in spec order, except the age
(:class:`~spot_report.metrics.types.Summary`) and one
:class:`~spot_report.metrics.types.Proportion`. Following decision D12, a respondent
who left the question empty is not counted in the distribution (``n``) but in
``n_missing``; ``n + n_missing`` is always the number of respondents. Membership and
the counting inside a group come from :mod:`spot_report.metrics.subgroups`.

Metric ids (a stored contract)
------------------------------
``demography.respondents.count``
    ``Count``: the number of response rows.
``demography.gender.distribution``
    ``DQSEX`` over the spec's answer codes.
``demography.level.distribution``
    ``DQSTUFE`` over the spec's answer codes.
``demography.age.summary``
    ``Summary`` of ``DQAGE``; an empty age is ``n_missing``.
``demography.level_gender.distribution``
    ``Distribution`` over the categories ``<level>_<gender>`` (``Gym1_M``,
    ``Gym1_W``, ...): the spec's codes, levels outer, genders inner, both in spec
    order. ``n_missing`` are the respondents with an empty level or an empty gender.
``demography.language.distribution``
    ``Distribution`` of the language column the spec names (``language`` entry,
    ADR 0005 §3.6) over its codes. Only registered for a spec that has the entry
    (2026.2, not 2026.1).
``demography.gender.female.burdened_not_diagnosed``
    ``Proportion``: ``k`` are the respondents with the female code
    (:data:`FEMALE_CODE`) among the members of the group ``burdened_not_diagnosed``
    (architecture §6.2.1), ``n`` the members who answered ``DQSEX``, ``n_missing``
    the members who did not. Members of the group whose gender is empty are in
    ``n_missing``; respondents whose group membership cannot be determined are not
    part of the group.

Shares and percentages are derived by the presentation stage, not stored here.
Nothing is suppressed here: the minimum group size rule lives in ``present/privacy.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd

from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import (
    Count,
    Metric,
    MetricSet,
    Proportion,
    Summary,
)
from spot_report.questionnaire import QuestionKind

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["compute", "definitions"]

DOMAIN = "demography"
SINCE = "2026.1"
#: First version with a language column (ADR 0005 §3.6).
LANGUAGE_SINCE = "2026.2"

GENDER_COLUMN = subgroups.GENDER_QUESTION
LEVEL_COLUMN = subgroups.LEVEL_QUESTION
AGE_COLUMN = "DQAGE"

#: The ``DQSEX`` code that means female. A fact about the questionnaire's content that
#: the spec does not record (like the diagnosis option codes in ``subgroups``), so it
#: is a constant here; the column code comes from the spec.
FEMALE_CODE = "W"
#: The group the female share is reported for (a suffix of ``subgroups``).
FEMALE_GROUP = subgroups.BURDENED_NOT_DIAGNOSED

RESPONDENTS_ID = "demography.respondents.count"
GENDER_ID = "demography.gender.distribution"
LEVEL_ID = "demography.level.distribution"
AGE_ID = "demography.age.summary"
LEVEL_GENDER_ID = "demography.level_gender.distribution"
LANGUAGE_ID = "demography.language.distribution"
FEMALE_ID = subgroups.subgroup_id("demography.gender.female", FEMALE_GROUP)


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec``.

    An id whose question is missing from ``spec`` is not registered.
    """
    found = [
        MetricDefinition(RESPONDENTS_ID, "count", DOMAIN, (spec.response_id,), SINCE),
        MetricDefinition(GENDER_ID, "distribution", DOMAIN, (GENDER_COLUMN,), SINCE),
        MetricDefinition(LEVEL_ID, "distribution", DOMAIN, (LEVEL_COLUMN,), SINCE),
    ]
    if _has_age(spec):
        found.append(MetricDefinition(AGE_ID, "summary", DOMAIN, (AGE_COLUMN,), SINCE))
    if _level_gender_categories(spec):
        found.append(
            MetricDefinition(
                LEVEL_GENDER_ID,
                "distribution",
                DOMAIN,
                (LEVEL_COLUMN, GENDER_COLUMN),
                SINCE,
            )
        )
    if spec.language is not None:
        found.append(
            MetricDefinition(
                LANGUAGE_ID,
                "distribution",
                DOMAIN,
                (spec.language.column,),
                LANGUAGE_SINCE,
            )
        )
    if _has_female_group(spec):
        items = (GENDER_COLUMN, *subgroups.subgroup_items(spec, FEMALE_GROUP))
        found.append(MetricDefinition(FEMALE_ID, "proportion", DOMAIN, items, SINCE))
    return tuple(found)


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The demography metrics of one wave; see the module docstring for the ids."""
    metrics: dict[str, Metric] = {
        RESPONDENTS_ID: Count(len(responses)),
        GENDER_ID: subgroups.distribution(
            responses[GENDER_COLUMN], spec.question(GENDER_COLUMN).codes
        ),
        LEVEL_ID: subgroups.distribution(
            responses[LEVEL_COLUMN], spec.question(LEVEL_COLUMN).codes
        ),
    }
    if _has_age(spec):
        metrics[AGE_ID] = _age(responses)
    categories = _level_gender_categories(spec)
    if categories:
        metrics[LEVEL_GENDER_ID] = subgroups.distribution(
            _level_gender(responses), categories
        )
    if spec.language is not None:
        metrics[LANGUAGE_ID] = subgroups.distribution(
            responses[spec.language.column], spec.language.codes
        )
    if _has_female_group(spec):
        metrics[FEMALE_ID] = _female(responses, features, spec)
    return MetricSet(metrics)


# --- the metrics ----------------------------------------------------------------


def _age(responses: pd.DataFrame) -> Summary:
    """Summary of the ages that were given; an empty age is ``n_missing`` (D12)."""
    return subgroups.summary(responses[AGE_COLUMN].astype("Int64"))


def _level_gender(responses: pd.DataFrame) -> pd.Series:
    """``<level>_<gender>`` per respondent; ``NA`` if either answer is empty."""
    level = responses[LEVEL_COLUMN].astype("string")
    gender = responses[GENDER_COLUMN].astype("string")
    return level + "_" + gender


def _female(
    responses: pd.DataFrame, features: pd.DataFrame, spec: QuestionnaireSpec
) -> Proportion:
    """Female share of the group: ``NA`` gender is ``n_missing`` of the group."""
    gender = responses[GENDER_COLUMN].astype("string")
    flags = gender.eq(FEMALE_CODE).astype(pd.BooleanDtype())
    flags[gender.isna()] = pd.NA
    return subgroups.proportion(
        flags, subgroups.membership(responses, features, spec, FEMALE_GROUP)
    )


# --- what the spec offers ---------------------------------------------------------


def _has_age(spec: QuestionnaireSpec) -> bool:
    return AGE_COLUMN in spec.known_columns and (
        spec.question(AGE_COLUMN).kind is QuestionKind.NUMERIC
    )


def _level_gender_categories(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``<level>_<gender>`` with the spec's codes, levels outer, in spec order."""
    levels = spec.question(LEVEL_COLUMN).codes
    genders = spec.question(GENDER_COLUMN).codes
    return tuple(f"{level}_{gender}" for level in levels for gender in genders)


def _has_female_group(spec: QuestionnaireSpec) -> bool:
    return FEMALE_CODE in spec.question(
        GENDER_COLUMN
    ).codes and FEMALE_GROUP in subgroups.burden_group_suffixes(spec)
