"""Symptom metrics: PHQ-9, GAD-7, their combination, burden groups, item 9, impairment.

Everything is read from the feature table (architecture section 6.5): ``phq9_sum``,
``gad7_sum``, ``phq9_severity``, ``phq9_cutoff`` and their GAD-7 counterparts,
``burdened``, ``burden_group``, ``phq9_item9`` and ``impairment``. Severity categories
come from :mod:`spot_report.features`, the value range of item 9 and of the impairment
question from the questionnaire spec. Subgroup membership and the counting of ``n`` and
``n_missing`` inside a subgroup come only from :mod:`spot_report.metrics.subgroups`
(architecture section 6.2.1); every id is registered for every spec that offers the
subgroup it needs, so the 2026.1 spec has the same ids as 2026.2 here.

Populations (decision D12)
--------------------------
* *severity, cut-off*: respondents whose score could be computed (all items present).
  The others are counted in ``n_missing``, so ``n + n_missing`` is the number of
  respondents. In a subgroup the same holds for its members.
* *combined*: respondents for whom ``burdened`` is known. It is ``NA`` when one score is
  below its cut-off and the other score is missing, or both are missing; those are
  counted in ``n_missing``.
* *only PHQ-9 / only GAD-7 / both*: respondents with both scores; the others are
  ``n_missing``.
* *burden groups* (``symptoms.groups.*``): ``k`` = respondents in the group, ``n`` =
  respondents whose feature ``burden_group`` is determined, ``n_missing`` = the others
  (``burdened`` or ``DIAGQ0`` undetermined). Inside a subgroup (gender, level) the
  same, counted over the members of the subgroup.
* *item 9, impairment*: respondents who answered the question; an empty answer is
  counted in ``n_missing``. In a burden subgroup the members are those of the suffix
  (``burdened``, ``nonburdened``, ``burdened_diagnosed``, ``burdened_not_diagnosed``);
  respondents whose membership cannot be determined are not part of it and not
  counted as missing.
* *diagnosis subgroups*: ``depression_diagnosis`` / ``anxiety_diagnosis`` are the
  respondents with the option of ``DIAGQ1`` ticked; ``DIAGQ0`` is not consulted
  (previous report, ADR 0004). ``diagnosed`` is ``DIAGQ0`` yes, ``not_diagnosed_no``
  is ``DIAGQ0`` no (not "prefer not to answer").

Definitions of the previous program that the architecture does not specify, kept and
confirmed in ADR 0004:

* the "elevated" answers of item 9 and of the impairment question are the values at or
  above :data:`ELEVATED_FROM` (2); ``symptoms.phq9_item9.cutoff1`` (ADR 0005) is the
  share with any answer at or above :data:`ANY_FROM` (1).

The previous program's combined share used the respondents with at least one valid
score as denominator and counted a missing score as below its cut-off. With complete
data this is the same as ``burdened`` over the respondents for whom it is known.

Metric ids (a stored contract)
------------------------------
``symptoms.phq9.severity``, ``symptoms.gad7.severity``
    ``Distribution`` of the severity band over the respondents with a score, categories
    ``PHQ9_SEVERITY_CATEGORIES`` / ``GAD7_SEVERITY_CATEGORIES`` of ``features``.
``symptoms.phq9.cutoff10``, ``symptoms.gad7.cutoff10``
    ``Proportion``: score at or above the cut-off 10, of the respondents with a score.
``symptoms.{phq9,gad7}.cutoff10.{w,m}``
    The same within the women and the men (gender suffixes of the spec).
``symptoms.phq9.cutoff10.depression_diagnosis``,
``symptoms.gad7.cutoff10.anxiety_diagnosis``
    The same within the respondents who ticked the depression / anxiety option of
    ``DIAGQ1``.
``symptoms.combined.burdened``
    ``Proportion``: PHQ-9 or GAD-7 at or above 10, of the respondents for whom this is
    known.
``symptoms.combined.burdened.<sub>``
    The same within gender (``w m d``), level (``gym1`` ...), level x gender
    (``gym1_w`` ...), ``diagnosed`` and ``not_diagnosed_no``.
``symptoms.combined.only_phq9``, ``only_gad7``, ``both``
    ``Proportion`` among the respondents with both scores: only PHQ-9 at or above 10,
    only GAD-7 at or above 10, both.
``symptoms.groups.burdened_diagnosed``, ``symptoms.groups.burdened_not_diagnosed``
    ``Proportion`` of the burden group among the respondents whose group is determined.
``symptoms.groups.burdened_not_diagnosed.<sub>``
    The same within ``w m``, ``gym1`` ..., ``gym1_w gym1_m`` ... (no "diverse").
``symptoms.phq9_item9.distribution``
    ``Distribution`` of the answers to PHQ-9 item 9, categories ``"0"`` to ``"3"``
    (the range of the spec) of the respondents who answered it.
``symptoms.phq9_item9.cutoff2``, ``symptoms.phq9_item9.cutoff1``
    ``Proportion``: item 9 at or above 2 (1), of the respondents who answered it.
``symptoms.impairment.distribution``, ``symptoms.impairment.cutoff2``
    The same for the impairment question ``SIPHQ``.
``symptoms.impairment.{distribution,cutoff2}.{burdened,nonburdened}``,
``symptoms.impairment.cutoff2.{burdened_diagnosed,burdened_not_diagnosed}``
    The impairment metrics within the burden (group) members.

Shares are derived by the presentation stage. Nothing is suppressed here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import (
    GAD7_SCALE,
    GAD7_SEVERITY_CATEGORIES,
    IMPAIRMENT_QUESTION,
    PHQ9_ITEM9_POSITION,
    PHQ9_SCALE,
    PHQ9_SEVERITY_CATEGORIES,
)
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = ["ANY_FROM", "ELEVATED_FROM", "compute", "definitions"]

DOMAIN = "symptoms"
SINCE = "2026.1"

#: Item 9 and impairment answers at or above this value count as elevated, as in the
#: previous report (confirmed in ADR 0004).
ELEVATED_FROM = 2
#: Item 9 answers at or above this value count as "any" (``cutoff1``, ADR 0005).
ANY_FROM = 1

#: The gender codes of the ``.w`` / ``.m`` subgroups (the "diverse" code is left out
#: where the report does not show it).
BINARY_GENDERS = ("W", "M")

PHQ9_SEVERITY_ID = "symptoms.phq9.severity"
GAD7_SEVERITY_ID = "symptoms.gad7.severity"
PHQ9_CUTOFF_ID = "symptoms.phq9.cutoff10"
GAD7_CUTOFF_ID = "symptoms.gad7.cutoff10"
COMBINED_ID = "symptoms.combined.burdened"
ONLY_PHQ9_ID = "symptoms.combined.only_phq9"
ONLY_GAD7_ID = "symptoms.combined.only_gad7"
BOTH_ID = "symptoms.combined.both"
GROUPS_ID = "symptoms.groups"
ITEM9_DISTRIBUTION_ID = "symptoms.phq9_item9.distribution"
ITEM9_ELEVATED_ID = "symptoms.phq9_item9.cutoff2"
ITEM9_ANY_ID = "symptoms.phq9_item9.cutoff1"
IMPAIRMENT_DISTRIBUTION_ID = "symptoms.impairment.distribution"
IMPAIRMENT_ELEVATED_ID = "symptoms.impairment.cutoff2"

Build = Callable[[pd.DataFrame, pd.DataFrame, "QuestionnaireSpec"], Metric]


@dataclass(frozen=True)
class _Entry:
    """One metric id with its kind, spec items and how to compute it."""

    id: str
    kind: str
    items: tuple[str, ...]
    build: Build


def _item9_code(spec: QuestionnaireSpec) -> str:
    return spec.scale(PHQ9_SCALE).columns[PHQ9_ITEM9_POSITION - 1]


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec``."""
    return tuple(
        MetricDefinition(entry.id, entry.kind, DOMAIN, entry.items, SINCE)
        for entry in _entries(spec)
    )


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The symptom metrics of one wave; see the module docstring for the ids."""
    metrics: dict[str, Metric] = {
        entry.id: entry.build(responses, features, spec) for entry in _entries(spec)
    }
    return MetricSet(metrics)


# --- the table of ids -----------------------------------------------------------


def _entries(spec: QuestionnaireSpec) -> tuple[_Entry, ...]:
    """Every id of the domain for ``spec``, in a fixed order."""
    phq9 = spec.scale(PHQ9_SCALE).columns
    gad7 = spec.scale(GAD7_SCALE).columns
    both_scales = (*phq9, *gad7)
    item9 = _item9_code(spec)
    item9_values = _answer_range(spec, item9)
    impairment_values = _answer_range(spec, IMPAIRMENT_QUESTION)

    entries: list[_Entry] = []

    def add(
        base: str, kind: str, items: tuple[str, ...], suffix: str | None, build: Build
    ) -> None:
        """Register ``base`` or ``base.<suffix>``; ``build`` gets the membership."""
        if suffix is None:
            entries.append(_Entry(base, kind, items, build))
            return
        columns = (*items, *subgroups.subgroup_items(spec, suffix))
        entries.append(
            _Entry(
                subgroups.subgroup_id(base, suffix),
                kind,
                tuple(dict.fromkeys(columns)),
                build,
            )
        )

    def population(
        suffix: str | None,
    ) -> Callable[[pd.DataFrame, pd.DataFrame, QuestionnaireSpec], pd.Series | None]:
        def get(
            responses: pd.DataFrame, features: pd.DataFrame, spec: QuestionnaireSpec
        ) -> pd.Series | None:
            if suffix is None:
                return None
            return subgroups.membership(responses, features, spec, suffix)

        return get

    def proportion(
        flag: Callable[[pd.DataFrame], pd.Series], suffix: str | None
    ) -> Build:
        members = population(suffix)

        def build(
            responses: pd.DataFrame, features: pd.DataFrame, spec: QuestionnaireSpec
        ) -> Metric:
            return subgroups.proportion(
                flag(features), members(responses, features, spec)
            )

        return build

    def distribution(
        column: str, categories: tuple[str, ...], suffix: str | None
    ) -> Build:
        members = population(suffix)

        def build(
            responses: pd.DataFrame, features: pd.DataFrame, spec: QuestionnaireSpec
        ) -> Metric:
            return subgroups.distribution(
                features[column], categories, members(responses, features, spec)
            )

        return build

    binary = {
        "gender": subgroups.gender_suffixes(spec, BINARY_GENDERS),
        "level": subgroups.level_suffixes(spec),
        "level_gender": subgroups.level_gender_suffixes(spec, BINARY_GENDERS),
    }
    binary_set = (*binary["gender"], *binary["level"], *binary["level_gender"])
    crosstab = subgroups.crosstab_suffixes(spec)
    burden = subgroups.burden_suffixes(spec)
    burden_groups = subgroups.burden_group_suffixes(spec)

    # Severity, cut-offs.
    add(
        PHQ9_SEVERITY_ID,
        "distribution",
        phq9,
        None,
        distribution("phq9_severity", PHQ9_SEVERITY_CATEGORIES, None),
    )
    add(
        GAD7_SEVERITY_ID,
        "distribution",
        gad7,
        None,
        distribution("gad7_severity", GAD7_SEVERITY_CATEGORIES, None),
    )
    for cutoff_id, items, column, diagnosis_suffix in (
        (PHQ9_CUTOFF_ID, phq9, "phq9_cutoff", subgroups.DEPRESSION_DIAGNOSIS),
        (GAD7_CUTOFF_ID, gad7, "gad7_cutoff", subgroups.ANXIETY_DIAGNOSIS),
    ):
        suffixes = (
            None,
            *subgroups.gender_suffixes(spec, BINARY_GENDERS),
            *(s for s in (diagnosis_suffix,) if subgroups.is_available(spec, s)),
        )
        for suffix in suffixes:
            add(
                cutoff_id,
                "proportion",
                items,
                suffix,
                proportion(_column(column), suffix),
            )

    # Combined burden.
    for suffix in (None, *crosstab, *subgroups.diagnosis_suffixes(spec)):
        add(
            COMBINED_ID,
            "proportion",
            both_scales,
            suffix,
            proportion(_column("burdened"), suffix),
        )
    for combined_id, flag in (
        (ONLY_PHQ9_ID, _only_phq9),
        (ONLY_GAD7_ID, _only_gad7),
        (BOTH_ID, _both),
    ):
        add(combined_id, "proportion", both_scales, None, proportion(flag, None))

    # Burden groups.
    for group in burden_groups:
        group_id = subgroups.subgroup_id(GROUPS_ID, group)
        group_items = (*both_scales, *subgroups.subgroup_items(spec, group))
        add(group_id, "proportion", group_items, None, proportion(_group(group), None))
        if group == subgroups.BURDENED_NOT_DIAGNOSED:
            for suffix in binary_set:
                add(
                    group_id,
                    "proportion",
                    group_items,
                    suffix,
                    proportion(_group(group), suffix),
                )

    # Item 9 and impairment.
    add(
        ITEM9_DISTRIBUTION_ID,
        "distribution",
        (item9,),
        None,
        distribution("phq9_item9", item9_values, None),
    )
    for item9_id, threshold in (
        (ITEM9_ELEVATED_ID, ELEVATED_FROM),
        (ITEM9_ANY_ID, ANY_FROM),
    ):
        add(
            item9_id,
            "proportion",
            (item9,),
            None,
            proportion(_at_least("phq9_item9", threshold), None),
        )
    impairment = (IMPAIRMENT_QUESTION,)
    for suffix in (None, *burden):
        add(
            IMPAIRMENT_DISTRIBUTION_ID,
            "distribution",
            impairment,
            suffix,
            distribution("impairment", impairment_values, suffix),
        )
    for suffix in (None, *burden, *burden_groups):
        add(
            IMPAIRMENT_ELEVATED_ID,
            "proportion",
            impairment,
            suffix,
            proportion(_at_least("impairment", ELEVATED_FROM), suffix),
        )
    return tuple(entries)


# --- per-respondent flags -------------------------------------------------------


def _column(name: str) -> Callable[[pd.DataFrame], pd.Series]:
    """A boolean feature column; ``NA`` where it cannot be determined."""

    def flag(features: pd.DataFrame) -> pd.Series:
        return features[name].astype(pd.BooleanDtype())

    return flag


def _at_least(name: str, threshold: int) -> Callable[[pd.DataFrame], pd.Series]:
    """An integer feature is at least ``threshold``; ``NA`` where it is empty."""

    def flag(features: pd.DataFrame) -> pd.Series:
        return features[name].ge(threshold).astype(pd.BooleanDtype())

    return flag


def _group(group: str) -> Callable[[pd.DataFrame], pd.Series]:
    """The respondent is in the burden group; ``NA`` where it is undetermined."""

    def flag(features: pd.DataFrame) -> pd.Series:
        values = features["burden_group"]
        result = values.eq(group).astype(pd.BooleanDtype())
        result[values.isna()] = pd.NA
        return result

    return flag


def _both_scores(features: pd.DataFrame) -> pd.Series:
    return features["phq9_sum"].notna() & features["gad7_sum"].notna()


def _combination(features: pd.DataFrame, phq9: bool, gad7: bool) -> pd.Series:
    """PHQ-9 and GAD-7 cut-offs are exactly ``phq9`` and ``gad7``; ``NA`` unless
    both scores are present."""
    known = _both_scores(features)
    phq9_flag = features["phq9_cutoff"].fillna(False).astype(bool)
    gad7_flag = features["gad7_cutoff"].fillna(False).astype(bool)
    result = ((phq9_flag == phq9) & (gad7_flag == gad7)).astype(pd.BooleanDtype())
    result[~known] = pd.NA
    return result


def _only_phq9(features: pd.DataFrame) -> pd.Series:
    return _combination(features, phq9=True, gad7=False)


def _only_gad7(features: pd.DataFrame) -> pd.Series:
    return _combination(features, phq9=False, gad7=True)


def _both(features: pd.DataFrame) -> pd.Series:
    return _combination(features, phq9=True, gad7=True)


def _answer_range(spec: QuestionnaireSpec, code: str) -> tuple[str, ...]:
    """The allowed answers of a numeric question as category codes, lowest first."""
    question = spec.question(code)
    assert question.min_value is not None
    assert question.max_value is not None
    return tuple(str(v) for v in range(question.min_value, question.max_value + 1))
