"""Subgroup suffixes: who belongs to a population, and how ``n`` is counted in it.

Architecture section 6.2.1 ("Subgroup suffixes", "Populations"). A fourth segment of a
metric id names the population the metric is computed for, e.g.
``help.need.sought.gym1_w``. This module defines every suffix once, so that all domains
use the same membership rules and the same ``n`` / ``n_missing`` convention. It is a
pure module: no I/O, no logging, no global state; codes come from the questionnaire
spec, per-person values from the feature table (section 6.5).

Suffixes
--------
All suffixes are lowercase metric id segments, listed here in canonical order
(:func:`available_suffixes` returns them in this order):

``w`` ``m`` ``d`` (gender)
    ``DQSEX`` is the code; one suffix per code of the spec, in spec order, the code in
    lowercase (2026.1 and 2026.2: ``m w d``).
``gym1`` ... ``gym4`` (level)
    ``DQSTUFE`` is the code; one per code of the spec, in spec order, in lowercase.
``gym1_m`` ... ``gym4_d`` (level x gender)
    ``<level>_<gender>``: both codes, levels outer, genders inner, both in spec order.
``burdened``, ``nonburdened``
    The feature ``burdened`` is ``True`` / ``False``.
``diagnosed``
    The feature ``diagnosis`` is ``True`` (``DIAGQ0`` is the yes code).
``not_diagnosed_no``
    ``DIAGQ0`` is the no code of the spec (not "prefer not to answer").
``burdened_diagnosed``, ``burdened_not_diagnosed``
    The feature ``burden_group`` has this value ("not diagnosed" includes "prefer not
    to answer", ADR 0005 §2.2).
``seekers``, ``seekers_burdened``, ``seekers_nonburdened``, ``seekers_diagnosed``
    The feature ``help_sought`` is ``True`` (``HELPNEED`` is the yes code), alone or
    together with ``burdened``, ``nonburdened`` or ``diagnosed``. Offered only for a
    spec that has ``HELPNEED`` (not 2026.1).
``all``, ``burdened_all``, ``burdened_diagnosed_all``, ``burdened_not_diagnosed_all``
    Everyone, or the members of ``burdened``, ``burdened_diagnosed``,
    ``burdened_not_diagnosed``. The membership is that of the group; the suffix says
    that a help-source share is taken of the whole group, not of the seekers in it
    (ADR 0005 §3.5: ``<group>_all``, never a fifth segment).
``depression_diagnosis``, ``anxiety_diagnosis``
    The depression (:data:`DEPRESSION_OPTION`) or anxiety (:data:`ANXIETY_OPTION`)
    option of ``DIAGQ1`` is ticked; ``DIAGQ0`` is not consulted (the previous report's
    definition, ADR 0004). An empty option is not ticked, so membership is never
    undeterminable. Which option means depression or anxiety is a fact of the
    questionnaire's content that the spec does not record, so the two option codes are
    constants; the column codes are looked up in the spec.

A suffix whose question is missing from the spec is not offered: it is left out of
:func:`available_suffixes` and of the named sets, and asking for it raises
:class:`UnknownSubgroupError`. The ids of a domain are therefore built only from the
suffixes the spec offers.

Membership is three-valued
--------------------------
:func:`membership` returns a nullable boolean Series per respondent: ``True`` member,
``False`` not a member, ``NA`` membership cannot be determined (empty ``DQSEX``,
``DQSTUFE``, ``DIAGQ0`` or ``HELPNEED``, ``burdened`` or ``burden_group`` ``NA``).
Combined suffixes use Kleene logic: a respondent of level ``Gym2`` with an empty
``DQSEX`` is determinately not in ``gym1_w`` (``False``), but undeterminable for
``gym2_w`` (``NA``). :func:`members` is the plain ``bool`` mask (``NA`` is not a
member).

Counting inside a population (D12)
----------------------------------
Respondents outside a population are not part of it and are not counted as missing;
an undeterminable respondent is not part of any population defined by that column and
is not counted as missing either. Inside the population, a respondent whose answer to
the measured question is empty (not shown) or whose score could not be computed is
left out of ``n`` and counted in ``n_missing``. A multi-select option counts as not
selected when empty, so a share of everyone in a group needs no exception: pass a flag
that is never ``NA``.

:func:`counts` and :func:`answered_members` apply this to a population mask and an
"answered" mask; :func:`proportion`, :func:`summary` and :func:`distribution` build the
metric directly from a per-respondent value whose ``NA`` means "not answered". All
three accept a membership Series (nullable or plain) or ``None`` for everyone.

Usage in a domain module
------------------------
.. code-block:: python

    from spot_report.metrics import subgroups

    def definitions(spec):
        base = "help.need.sought"
        return tuple(
            MetricDefinition(
                subgroups.subgroup_id(base, suffix), "proportion", "help",
                ("HELPNEED", *subgroups.subgroup_items(spec, suffix)), "2026.2",
            )
            for suffix in subgroups.crosstab_suffixes(spec)
        )

    def compute(responses, features, spec):
        sought = features["help_sought"]
        return MetricSet({
            subgroups.subgroup_id("help.need.sought", suffix): subgroups.proportion(
                sought, subgroups.membership(responses, features, spec, suffix)
            )
            for suffix in subgroups.crosstab_suffixes(spec)
        })

Nothing is suppressed here: every population is computed regardless of its size
(the minimum group size rule lives in ``present/privacy.py``).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import NamedTuple

import pandas as pd

from spot_report.features import (
    DIAGNOSIS_QUESTION,
    GAD7_SCALE,
    HELP_NEED_QUESTION,
    PHQ9_SCALE,
    option_selected,
)
from spot_report.metrics.types import (
    Distribution,
    Proportion,
    Summary,
    validate_metric_id,
)
from spot_report.questionnaire import QuestionKind, QuestionnaireSpec

__all__ = [
    "ALL",
    "ANXIETY_DIAGNOSIS",
    "ANXIETY_OPTION",
    "BURDENED",
    "BURDENED_ALL",
    "BURDENED_DIAGNOSED",
    "BURDENED_DIAGNOSED_ALL",
    "BURDENED_NOT_DIAGNOSED",
    "BURDENED_NOT_DIAGNOSED_ALL",
    "DEPRESSION_DIAGNOSIS",
    "DEPRESSION_OPTION",
    "DIAGNOSED",
    "DIAGNOSIS_TYPE_QUESTION",
    "GENDER_QUESTION",
    "LEVEL_QUESTION",
    "NONBURDENED",
    "NOT_DIAGNOSED_NO",
    "SEEKERS",
    "SEEKERS_BURDENED",
    "SEEKERS_DIAGNOSED",
    "SEEKERS_NONBURDENED",
    "Counts",
    "UnknownSubgroupError",
    "answered_members",
    "available_suffixes",
    "burden_group_suffixes",
    "burden_suffixes",
    "counts",
    "crosstab_suffixes",
    "diagnosis_option_suffixes",
    "diagnosis_suffixes",
    "distribution",
    "gender_suffixes",
    "is_available",
    "level_gender_suffixes",
    "level_suffixes",
    "members",
    "membership",
    "proportion",
    "seeker_suffixes",
    "subgroup_id",
    "subgroup_items",
    "summary",
    "whole_group_suffixes",
]

# --- questions and feature columns used --------------------------------------------

GENDER_QUESTION = "DQSEX"
LEVEL_QUESTION = "DQSTUFE"
DIAGNOSIS_TYPE_QUESTION = "DIAGQ1"
#: Options of ``DIAGQ1`` that mean a depression / an anxiety diagnosis (module
#: docstring); the same codes as in ``symptoms.py``.
DEPRESSION_OPTION = "DEPR"
ANXIETY_OPTION = "ANGS"

_BURDENED_FEATURE = "burdened"
_DIAGNOSIS_FEATURE = "diagnosis"
_BURDEN_GROUP_FEATURE = "burden_group"
_HELP_SOUGHT_FEATURE = "help_sought"

# --- fixed suffixes (stored as id segments; never rename) ----------------------------

BURDENED = "burdened"
NONBURDENED = "nonburdened"
DIAGNOSED = "diagnosed"
NOT_DIAGNOSED_NO = "not_diagnosed_no"
#: The two burdened categories of the feature ``burden_group`` (ADR 0005 §2.2).
BURDENED_DIAGNOSED = "burdened_diagnosed"
BURDENED_NOT_DIAGNOSED = "burdened_not_diagnosed"
SEEKERS = "seekers"
SEEKERS_BURDENED = "seekers_burdened"
SEEKERS_NONBURDENED = "seekers_nonburdened"
SEEKERS_DIAGNOSED = "seekers_diagnosed"
ALL = "all"
BURDENED_ALL = "burdened_all"
BURDENED_DIAGNOSED_ALL = "burdened_diagnosed_all"
BURDENED_NOT_DIAGNOSED_ALL = "burdened_not_diagnosed_all"
DEPRESSION_DIAGNOSIS = "depression_diagnosis"
ANXIETY_DIAGNOSIS = "anxiety_diagnosis"

_BOOLEAN = pd.BooleanDtype()

Membership = Callable[[pd.DataFrame, pd.DataFrame], pd.Series]
"""Responses and features to a nullable boolean membership Series."""


class UnknownSubgroupError(KeyError):
    """The suffix is not defined, or the spec lacks the question it needs."""


@dataclass(frozen=True)
class _Rule:
    """How one suffix is determined: the spec columns it depends on and its mask."""

    items: tuple[str, ...]
    membership: Membership


# --- listing suffixes ----------------------------------------------------------------


def available_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """Every suffix ``spec`` offers, in canonical order (module docstring)."""
    return tuple(_rules(spec))


def is_available(spec: QuestionnaireSpec, suffix: str) -> bool:
    """Whether ``spec`` offers ``suffix``."""
    return suffix in _rules(spec)


def gender_suffixes(
    spec: QuestionnaireSpec, genders: Sequence[str] | None = None
) -> tuple[str, ...]:
    """``w m d``-style suffixes: the ``DQSEX`` codes in spec order, lowercase.

    ``genders`` restricts the result to some codes of the spec (e.g. two of three);
    the order stays the spec order. Empty if the spec has no ``DQSEX``.
    """
    return tuple(code.lower() for code in _gender_codes(spec, genders))


def level_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``gym1`` ... suffixes: the ``DQSTUFE`` codes in spec order, lowercase."""
    return tuple(code.lower() for code in _codes(spec, LEVEL_QUESTION))


def level_gender_suffixes(
    spec: QuestionnaireSpec, genders: Sequence[str] | None = None
) -> tuple[str, ...]:
    """``<level>_<gender>`` suffixes, levels outer and genders inner, in spec order.

    ``genders`` restricts the genders as in :func:`gender_suffixes`.
    """
    return tuple(
        f"{level}_{gender}"
        for level in level_suffixes(spec)
        for gender in gender_suffixes(spec, genders)
    )


def crosstab_suffixes(
    spec: QuestionnaireSpec, genders: Sequence[str] | None = None
) -> tuple[str, ...]:
    """The crosstab set of ADR 0005 appendix A: gender, level, level x gender.

    In this order, each part in spec order. ``genders`` restricts the genders of the
    gender and the level x gender part (e.g. ``.w .m`` without ``.d``).
    """
    return (
        *gender_suffixes(spec, genders),
        *level_suffixes(spec),
        *level_gender_suffixes(spec, genders),
    )


def burden_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``burdened nonburdened``."""
    return _offered(spec, BURDENED, NONBURDENED)


def diagnosis_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``diagnosed not_diagnosed_no`` (empty without a yes/no ``DIAGQ0``)."""
    return _offered(spec, DIAGNOSED, NOT_DIAGNOSED_NO)


def burden_group_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``burdened_diagnosed burdened_not_diagnosed``."""
    return _offered(spec, BURDENED_DIAGNOSED, BURDENED_NOT_DIAGNOSED)


def seeker_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``seekers seekers_burdened seekers_nonburdened seekers_diagnosed``.

    Empty for a spec without ``HELPNEED`` (2026.1).
    """
    return _offered(
        spec, SEEKERS, SEEKERS_BURDENED, SEEKERS_NONBURDENED, SEEKERS_DIAGNOSED
    )


def whole_group_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``all burdened_all burdened_diagnosed_all burdened_not_diagnosed_all``."""
    return _offered(
        spec, ALL, BURDENED_ALL, BURDENED_DIAGNOSED_ALL, BURDENED_NOT_DIAGNOSED_ALL
    )


def diagnosis_option_suffixes(spec: QuestionnaireSpec) -> tuple[str, ...]:
    """``depression_diagnosis anxiety_diagnosis``."""
    return _offered(spec, DEPRESSION_DIAGNOSIS, ANXIETY_DIAGNOSIS)


def subgroup_id(base: str, suffix: str) -> str:
    """The metric id ``<base>.<suffix>``, validated (3 or 4 segments)."""
    metric_id = f"{base}.{suffix}"
    validate_metric_id(metric_id)
    return metric_id


def subgroup_items(spec: QuestionnaireSpec, suffix: str) -> tuple[str, ...]:
    """The spec columns membership of ``suffix`` depends on, for a registry entry."""
    return _rule(spec, suffix).items


# --- membership ----------------------------------------------------------------------


def membership(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
    suffix: str,
) -> pd.Series:
    """Membership of every respondent in ``suffix``: nullable boolean.

    ``True`` member, ``False`` not a member, ``NA`` undeterminable (module
    docstring). Same index as ``responses``; ``features`` is the feature table of
    the same responses.
    """
    mask = _rule(spec, suffix).membership(responses, features)
    return mask.astype(_BOOLEAN).rename(suffix)


def members(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
    suffix: str,
) -> pd.Series:
    """Plain ``bool`` mask of the members of ``suffix`` (undeterminable: ``False``)."""
    return _as_mask(membership(responses, features, spec, suffix))


# --- counting inside a population ----------------------------------------------------


class Counts(NamedTuple):
    """``n`` (members who answered) and ``n_missing`` (members who did not)."""

    n: int
    n_missing: int


def answered_members(population: pd.Series | None, answered: pd.Series) -> pd.Series:
    """Plain ``bool`` mask of the members who answered: the respondents in ``n``.

    ``population`` is a membership Series (``NA`` is not a member) or ``None`` for
    everyone; ``answered`` is a per-respondent ``bool`` Series on the same index.
    """
    answered_mask = _as_mask(answered)
    return _members(population, answered_mask) & answered_mask


def counts(population: pd.Series | None, answered: pd.Series) -> Counts:
    """``n`` and ``n_missing`` of a population for one question (D12)."""
    answered_mask = _as_mask(answered)
    mask = _members(population, answered_mask)
    return Counts(
        n=int((mask & answered_mask).sum()),
        n_missing=int((mask & ~answered_mask).sum()),
    )


def proportion(flags: pd.Series, population: pd.Series | None = None) -> Proportion:
    """``Proportion`` of ``True`` among the members whose flag is known.

    ``flags`` is a per-respondent boolean Series; ``NA`` means not answered (or not
    computable) and is counted in ``n_missing``. Pass a flag that is never ``NA`` for a
    share of everyone in the group (e.g. a multi-select option).
    """
    answered = flags.notna()
    counted = answered_members(population, answered)
    return Proportion.from_mask(
        flags[counted].astype(bool), n_missing=counts(population, answered).n_missing
    )


def summary(values: pd.Series, population: pd.Series | None = None) -> Summary:
    """``Summary`` of the members' values; ``NA`` values are ``n_missing``."""
    answered = values.notna()
    counted = answered_members(population, answered)
    return Summary.from_values(
        values[counted], n_missing=counts(population, answered).n_missing
    )


def distribution(
    values: pd.Series,
    categories: Sequence[str],
    population: pd.Series | None = None,
) -> Distribution:
    """``Distribution`` of the members' values over ``categories``.

    ``NA`` values are ``n_missing``; values are compared as text (see
    :meth:`Distribution.from_values`).
    """
    answered = values.notna()
    counted = answered_members(population, answered)
    return Distribution.from_values(
        values[counted], categories, n_missing=counts(population, answered).n_missing
    )


# --- rules ---------------------------------------------------------------------------


def _rules(spec: QuestionnaireSpec) -> dict[str, _Rule]:
    """Every suffix ``spec`` offers with its rule, in canonical order."""
    rules: dict[str, _Rule] = {}

    def add(suffix: str, rule: _Rule) -> None:
        if suffix in rules:
            raise ValueError(
                f"Suffix {suffix!r} is defined twice for spec {spec.version}"
            )
        rules[suffix] = rule

    genders = _codes(spec, GENDER_QUESTION)
    levels = _codes(spec, LEVEL_QUESTION)
    for gender in genders:
        add(gender.lower(), _Rule((GENDER_QUESTION,), _equals(GENDER_QUESTION, gender)))
    for level in levels:
        add(level.lower(), _Rule((LEVEL_QUESTION,), _equals(LEVEL_QUESTION, level)))
    for level in levels:
        for gender in genders:
            add(
                f"{level.lower()}_{gender.lower()}",
                _Rule(
                    (LEVEL_QUESTION, GENDER_QUESTION),
                    _both(
                        _equals(LEVEL_QUESTION, level),
                        _equals(GENDER_QUESTION, gender),
                    ),
                ),
            )

    symptoms = (*spec.scale(PHQ9_SCALE).columns, *spec.scale(GAD7_SCALE).columns)
    burdened = _feature(_BURDENED_FEATURE)
    nonburdened = _negated(burdened)
    add(BURDENED, _Rule(symptoms, burdened))
    add(NONBURDENED, _Rule(symptoms, nonburdened))

    has_diagnosis = _is_yes_no(spec, DIAGNOSIS_QUESTION)
    diagnosed = _feature(_DIAGNOSIS_FEATURE)
    burden_groups = (*symptoms, DIAGNOSIS_QUESTION)
    burdened_diagnosed = _feature_equals(_BURDEN_GROUP_FEATURE, BURDENED_DIAGNOSED)
    burdened_not_diagnosed = _feature_equals(
        _BURDEN_GROUP_FEATURE, BURDENED_NOT_DIAGNOSED
    )
    if has_diagnosis:
        add(DIAGNOSED, _Rule((DIAGNOSIS_QUESTION,), diagnosed))
        add(
            NOT_DIAGNOSED_NO,
            _Rule(
                (DIAGNOSIS_QUESTION,),
                _equals(DIAGNOSIS_QUESTION, spec.no_code(DIAGNOSIS_QUESTION)),
            ),
        )
        add(BURDENED_DIAGNOSED, _Rule(burden_groups, burdened_diagnosed))
        add(BURDENED_NOT_DIAGNOSED, _Rule(burden_groups, burdened_not_diagnosed))

    if _is_yes_no(spec, HELP_NEED_QUESTION):
        seekers = _feature(_HELP_SOUGHT_FEATURE)
        need = (HELP_NEED_QUESTION,)
        add(SEEKERS, _Rule(need, seekers))
        add(SEEKERS_BURDENED, _Rule((*need, *symptoms), _both(seekers, burdened)))
        add(SEEKERS_NONBURDENED, _Rule((*need, *symptoms), _both(seekers, nonburdened)))
        if has_diagnosis:
            add(
                SEEKERS_DIAGNOSED,
                _Rule((*need, DIAGNOSIS_QUESTION), _both(seekers, diagnosed)),
            )

    add(ALL, _Rule((), _everyone))
    add(BURDENED_ALL, _Rule(symptoms, burdened))
    if has_diagnosis:
        add(BURDENED_DIAGNOSED_ALL, _Rule(burden_groups, burdened_diagnosed))
        add(BURDENED_NOT_DIAGNOSED_ALL, _Rule(burden_groups, burdened_not_diagnosed))

    for suffix, option in (
        (DEPRESSION_DIAGNOSIS, DEPRESSION_OPTION),
        (ANXIETY_DIAGNOSIS, ANXIETY_OPTION),
    ):
        column = f"{DIAGNOSIS_TYPE_QUESTION}[{option}]"
        if _has_question(spec, column, QuestionKind.MULTI_SELECT_OPTION):
            add(suffix, _Rule((column,), _ticked(spec, column)))
    return rules


def _rule(spec: QuestionnaireSpec, suffix: str) -> _Rule:
    rules = _rules(spec)
    try:
        return rules[suffix]
    except KeyError:
        raise UnknownSubgroupError(
            f"Subgroup suffix {suffix!r} is not available for spec {spec.version}"
        ) from None


def _offered(spec: QuestionnaireSpec, *suffixes: str) -> tuple[str, ...]:
    rules = _rules(spec)
    return tuple(s for s in suffixes if s in rules)


# --- spec lookups --------------------------------------------------------------------


def _has_question(spec: QuestionnaireSpec, code: str, kind: QuestionKind) -> bool:
    return code in spec.known_columns and spec.question(code).kind is kind


def _is_yes_no(spec: QuestionnaireSpec, code: str) -> bool:
    return (
        _has_question(spec, code, QuestionKind.SINGLE_CHOICE)
        and spec.question(code).yes_code is not None
    )


def _codes(spec: QuestionnaireSpec, code: str) -> tuple[str, ...]:
    """The answer codes of a single-choice question; empty if the spec lacks it."""
    if not _has_question(spec, code, QuestionKind.SINGLE_CHOICE):
        return ()
    return spec.question(code).codes


def _gender_codes(
    spec: QuestionnaireSpec, genders: Sequence[str] | None
) -> tuple[str, ...]:
    codes = _codes(spec, GENDER_QUESTION)
    if genders is None:
        return codes
    unknown = [g for g in genders if g not in codes]
    if unknown:
        raise UnknownSubgroupError(
            f"{GENDER_QUESTION} of spec {spec.version} has no codes {unknown}"
        )
    return tuple(code for code in codes if code in genders)


# --- membership building blocks (nullable boolean, Kleene logic) ---------------------


def _equals(column: str, code: str) -> Membership:
    """Answer equals ``code``; ``NA`` where the answer is empty."""

    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        if column not in responses.columns:
            raise KeyError(f"Column {column} is missing; validate the responses")
        return responses[column].astype(pd.StringDtype()).eq(code).astype(_BOOLEAN)

    return mask


def _feature(column: str) -> Membership:
    """A boolean feature column as it is (``NA`` stays ``NA``)."""

    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        return features[column].astype(_BOOLEAN)

    return mask


def _feature_equals(column: str, value: str) -> Membership:
    """A category feature equals ``value``; ``NA`` where the feature is ``NA``."""

    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        values = features[column]
        result = values.eq(value).astype(_BOOLEAN)
        result[values.isna()] = pd.NA
        return result

    return mask


def _ticked(spec: QuestionnaireSpec, column: str) -> Membership:
    """A multi-select option is ticked; never ``NA`` (empty means not ticked)."""
    question = spec.question(column)

    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        return option_selected(responses, question)

    return mask


def _negated(rule: Membership) -> Membership:
    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        return ~rule(responses, features).astype(_BOOLEAN)

    return mask


def _both(first: Membership, second: Membership) -> Membership:
    """Kleene AND: ``False`` if either is ``False``, ``NA`` if neither decides."""

    def mask(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
        return first(responses, features).astype(_BOOLEAN) & second(
            responses, features
        ).astype(_BOOLEAN)

    return mask


def _everyone(responses: pd.DataFrame, features: pd.DataFrame) -> pd.Series:
    return pd.Series(True, index=responses.index, dtype=_BOOLEAN)


# --- masks ---------------------------------------------------------------------------


def _as_mask(values: pd.Series) -> pd.Series:
    """A plain ``bool`` Series; ``NA`` becomes ``False``."""
    return values.astype(_BOOLEAN).fillna(False).astype(bool)


def _members(population: pd.Series | None, like: pd.Series) -> pd.Series:
    """The population as a plain mask on the index of ``like`` (``None``: everyone)."""
    if population is None:
        return pd.Series(True, index=like.index)
    if not population.index.equals(like.index):
        raise ValueError("population and values must have the same index")
    return _as_mask(population)
