"""Help-seeking metrics (``help.*``): ``HELPNEED`` and the help sources ``HELPALL``.

Architecture section 6.2.1, "Report v3 additions"; the ids are those of ADR 0005
appendix A.1. Questions used: the yes/no question ``HELPNEED`` (yes, no and "prefer
not to answer" codes from the spec) and the multi-select question ``HELPALL`` with its
options, its none option, its free-text "other" column and its code groups, all from
the spec. A spec without ``HELPNEED`` (2026.1) gets no ``help.need.*`` ids, a spec
without ``HELPALL`` no ``help.source*`` ids; an id whose subgroup the spec does not
offer is neither registered nor computed. Populations and ``n`` / ``n_missing`` come
from :mod:`spot_report.metrics.subgroups`.

Populations
-----------
* ``help.need.distribution[.<sub>]``: the members who answered ``HELPNEED``, every
  code of the spec a category (in spec order, "prefer not to answer" included, ADR
  0005 §2.2); an empty answer is ``n_missing``.
* ``help.need.sought[.<sub>]`` and ``help.need.none.<group>``: ``k`` = the yes or the
  no code, ``n`` = the members who answered ``HELPNEED``, including "prefer not to
  answer"; an empty answer is ``n_missing``.
* ``help.source.<code>.<base>`` and ``help.source_group.<group>.<base>``: ``n`` = every
  member of the base (``seekers…``: ``HELPNEED`` is the yes code; ``…_all``: the whole
  group, seekers or not). An empty option is not selected, so ``n_missing`` is 0;
  respondents whose membership cannot be determined are not part of the base.

Help sources
------------
A source is selected when its option is ticked. The survey has no option column for
"other": a filled ``HELPALL[other]`` counts as the source ``other`` (only whether it is
filled is used, never the text; D14 as amended by ADR 0005 §3.7). The spec's none
option (``NIEM``, "nobody") overrides every other source, including ``other``: a
respondent who ticked it counts for ``niem`` and the group ``nobody`` only. A group
counts a respondent who selected at least one of its sources (``other`` in the spec's
groups stands for the "other" column).

**Known limitation** (ADR 0005 §3.7). A respondent who ticks "other" without typing a
text leaves no trace in the export, so the counts of ``other`` (the group ``other``)
are lower bounds. The program cannot detect it.

Metric ids (a stored contract)
------------------------------
``<code>`` is an option code of ``HELPALL`` in lowercase (2026.2: ``fami freu haus
schu lehr psyo psya bera niem sozi``), ``<group>`` a code group of ``HELPALL``
(``private school professional other nobody``). There is no ``help.source.other.*``:
appendix A.1 lists the option codes only; ``other`` is the group of that name.

``help.need.distribution``, ``.burdened .nonburdened .diagnosed .burdened_diagnosed
.burdened_not_diagnosed``
    ``Distribution`` of the ``HELPNEED`` codes.
``help.need.sought`` and the crosstab set (``.w .m .d``, ``.gymN``, ``.gymN_<gender>``)
    ``Proportion`` of the yes code.
``help.need.none.burdened_diagnosed``, ``help.need.none.burdened_not_diagnosed``
    ``Proportion`` of the no code.
``help.source.<code>.seekers``, ``.seekers_burdened``, ``.seekers_nonburdened``
    ``Proportion``: source selected, of the base.
``help.source.niem.seekers_diagnosed``, ``help.source.schu.seekers_diagnosed``,
``help.source.schu.burdened_all``
    The same for one named source.
``help.source_group.<group>.seekers``, ``.seekers_burdened``
    ``Proportion``: at least one source of the group selected, of the base.
``help.source_group.{private,school,professional}.seekers_diagnosed``,
``help.source_group.school.{burdened_all,burdened_diagnosed_all,burdened_not_diagnosed_all}``
    The same for named groups.

Codes and groups named in an id (``niem``, ``schu``, ``private``, ``school``,
``professional``) are looked up in the spec; a spec with ``HELPALL`` that lacks one is
an error, not a silent gap. Shares are derived by the presentation stage. Nothing is
suppressed here.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pandas as pd

from spot_report.features import HELP_NEED_QUESTION, option_selected, other_given
from spot_report.metrics import subgroups
from spot_report.metrics.registry import MetricDefinition
from spot_report.metrics.types import Metric, MetricSet
from spot_report.questionnaire import QuestionKind

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "HELP_SOURCES_QUESTION",
    "compute",
    "definitions",
    "source_flags",
    "source_group_flags",
]

DOMAIN = "help"
SINCE = "2026.2"

HELP_SOURCES_QUESTION = "HELPALL"
_HELP_SOUGHT_FEATURE = "help_sought"

NEED_DISTRIBUTION = "help.need.distribution"
NEED_SOUGHT = "help.need.sought"
NEED_NONE = "help.need.none"
SOURCE = "help.source"
SOURCE_GROUP = "help.source_group"

#: Option codes and group names that an id names (ADR 0005 appendix A.1).
NOBODY_OPTION = "NIEM"
SCHOOL_SOCIAL_WORK_OPTION = "SCHU"
PRIVATE_GROUP = "private"
SCHOOL_GROUP = "school"
PROFESSIONAL_GROUP = "professional"

_NEED_DISTRIBUTION_SUFFIXES = (
    subgroups.BURDENED,
    subgroups.NONBURDENED,
    subgroups.DIAGNOSED,
    subgroups.BURDENED_DIAGNOSED,
    subgroups.BURDENED_NOT_DIAGNOSED,
)
_NEED_NONE_SUFFIXES = (subgroups.BURDENED_DIAGNOSED, subgroups.BURDENED_NOT_DIAGNOSED)
_SOURCE_BASES = (
    subgroups.SEEKERS,
    subgroups.SEEKERS_BURDENED,
    subgroups.SEEKERS_NONBURDENED,
)
_GROUP_BASES = (subgroups.SEEKERS, subgroups.SEEKERS_BURDENED)


@dataclass(frozen=True)
class _Inputs:
    """What every metric of one wave reads; the source flags are computed once."""

    responses: pd.DataFrame
    features: pd.DataFrame
    sources: dict[str, pd.Series]
    groups: dict[str, pd.Series]


_Compute = Callable[[_Inputs], Metric]


@dataclass(frozen=True)
class _Planned:
    """One metric of the spec: its registry entry and how it is computed."""

    definition: MetricDefinition
    compute: _Compute


def definitions(spec: QuestionnaireSpec) -> tuple[MetricDefinition, ...]:
    """The metric definitions of this domain for ``spec`` (module docstring)."""
    return tuple(planned.definition for planned in _plan(spec))


def compute(
    responses: pd.DataFrame,
    features: pd.DataFrame,
    spec: QuestionnaireSpec,
) -> MetricSet:
    """The help-seeking metrics of one wave; see the module docstring."""
    plan = _plan(spec)
    if not plan:
        return MetricSet()
    has_sources = HELP_SOURCES_QUESTION in spec.multi_select_groups
    inputs = _Inputs(
        responses,
        features,
        source_flags(responses, spec) if has_sources else {},
        source_group_flags(responses, spec) if has_sources else {},
    )
    return MetricSet(
        {planned.definition.id: planned.compute(inputs) for planned in plan}
    )


# --- help sources --------------------------------------------------------------------


def source_flags(
    responses: pd.DataFrame, spec: QuestionnaireSpec
) -> dict[str, pd.Series]:
    """Per ``HELPALL`` column: whether the respondent selected that help source.

    Keys are the option columns in spec order, then the free-text "other" column
    (``HELPALL[other]``) if the spec has one; values are plain ``bool`` Series, never
    ``NA`` (an empty option is not selected, D12). A filled "other" column counts as
    the source ``other``; only whether it is filled is read, never the text (D14 as
    amended by ADR 0005 §3.7). The spec's none option overrides every other source,
    including ``other``: where it is ticked, only the none option is ``True``.

    Known limitation (ADR 0005 §3.7): a ticked "other" without a text is not in the
    export, so the ``other`` flags (and every count built on them) are lower bounds.
    """
    options = spec.multi_select_options(HELP_SOURCES_QUESTION)
    none_options = [option for option in options if option.none_option]
    nobody = (
        _bool(option_selected(responses, none_options[0]))
        if none_options
        else pd.Series(False, index=responses.index)
    )
    flags: dict[str, pd.Series] = {}
    for option in options:
        selected = _bool(option_selected(responses, option))
        flags[option.code] = selected if option.none_option else selected & ~nobody
    other = spec.other_text(HELP_SOURCES_QUESTION)
    if other is not None:
        flags[other.code] = _bool(other_given(responses, other)) & ~nobody
    return flags


def source_group_flags(
    responses: pd.DataFrame, spec: QuestionnaireSpec
) -> dict[str, pd.Series]:
    """Per code group of ``HELPALL`` (spec order): at least one source selected.

    Built on :func:`source_flags`, so the none option overrides here too, and the
    group that contains ``other`` inherits its known limitation (lower bound).
    """
    flags = source_flags(responses, spec)
    result: dict[str, pd.Series] = {}
    for group in spec.groups_of(HELP_SOURCES_QUESTION):
        selected = pd.Series(False, index=responses.index)
        for column in spec.code_group_columns(HELP_SOURCES_QUESTION, group.name):
            selected = selected | flags[column]
        result[group.name] = selected
    return result


# --- the plan: every id of the spec with its computation -----------------------------


def _plan(spec: QuestionnaireSpec) -> tuple[_Planned, ...]:
    planned: list[_Planned] = []
    if _has_help_need(spec):
        planned.extend(_need_plan(spec))
    if HELP_SOURCES_QUESTION in spec.multi_select_groups:
        planned.extend(_source_plan(spec))
    return tuple(planned)


def _need_plan(spec: QuestionnaireSpec) -> list[_Planned]:
    question = spec.question(HELP_NEED_QUESTION)
    categories = question.codes
    no_code = spec.no_code(HELP_NEED_QUESTION)

    def need_distribution(suffix: str | None) -> _Compute:
        def run(inputs: _Inputs) -> Metric:
            return subgroups.distribution(
                _answers(inputs.responses, HELP_NEED_QUESTION),
                categories,
                _population(inputs, spec, suffix),
            )

        return run

    def need_sought(suffix: str | None) -> _Compute:
        def run(inputs: _Inputs) -> Metric:
            return subgroups.proportion(
                inputs.features[_HELP_SOUGHT_FEATURE].astype(pd.BooleanDtype()),
                _population(inputs, spec, suffix),
            )

        return run

    def need_none(suffix: str) -> _Compute:
        def run(inputs: _Inputs) -> Metric:
            said_no = _answers(inputs.responses, HELP_NEED_QUESTION).eq(no_code)
            return subgroups.proportion(
                said_no.astype(pd.BooleanDtype()), _population(inputs, spec, suffix)
            )

        return run

    planned: list[_Planned] = []
    items = (HELP_NEED_QUESTION,)
    planned.extend(
        _with_suffixes(
            spec,
            NEED_DISTRIBUTION,
            "distribution",
            items,
            (None, *_NEED_DISTRIBUTION_SUFFIXES),
            need_distribution,
        )
    )
    planned.extend(
        _with_suffixes(
            spec,
            NEED_SOUGHT,
            "proportion",
            items,
            (None, *subgroups.crosstab_suffixes(spec)),
            need_sought,
        )
    )
    planned.extend(
        _with_suffixes(
            spec, NEED_NONE, "proportion", items, _NEED_NONE_SUFFIXES, need_none
        )
    )
    return planned


def _source_plan(spec: QuestionnaireSpec) -> list[_Planned]:
    options = spec.multi_select_options(HELP_SOURCES_QUESTION)
    none_columns = tuple(o.code for o in options if o.none_option)

    def source(column: str) -> Callable[[str | None], _Compute]:
        def for_suffix(suffix: str | None) -> _Compute:
            def run(inputs: _Inputs) -> Metric:
                return subgroups.proportion(
                    inputs.sources[column], _population(inputs, spec, suffix)
                )

            return run

        return for_suffix

    def group(name: str) -> Callable[[str | None], _Compute]:
        def for_suffix(suffix: str | None) -> _Compute:
            def run(inputs: _Inputs) -> Metric:
                return subgroups.proportion(
                    inputs.groups[name], _population(inputs, spec, suffix)
                )

            return run

        return for_suffix

    def add_source(column: str, suffixes: Sequence[str]) -> list[_Planned]:
        code = _option_code(column).lower()
        return _with_suffixes(
            spec,
            f"{SOURCE}.{code}",
            "proportion",
            (column, *none_columns),
            suffixes,
            source(column),
        )

    def add_group(name: str, suffixes: Sequence[str]) -> list[_Planned]:
        columns = spec.code_group_columns(HELP_SOURCES_QUESTION, name)
        return _with_suffixes(
            spec,
            f"{SOURCE_GROUP}.{name}",
            "proportion",
            (*columns, *none_columns),
            suffixes,
            group(name),
        )

    planned: list[_Planned] = []
    for option in options:
        planned.extend(add_source(option.code, _SOURCE_BASES))
    planned.extend(
        add_source(_option_column(spec, NOBODY_OPTION), (subgroups.SEEKERS_DIAGNOSED,))
    )
    planned.extend(
        add_source(
            _option_column(spec, SCHOOL_SOCIAL_WORK_OPTION),
            (subgroups.SEEKERS_DIAGNOSED, subgroups.BURDENED_ALL),
        )
    )
    for code_group in spec.groups_of(HELP_SOURCES_QUESTION):
        planned.extend(add_group(code_group.name, _GROUP_BASES))
    for name in (PRIVATE_GROUP, SCHOOL_GROUP, PROFESSIONAL_GROUP):
        planned.extend(
            add_group(_group_name(spec, name), (subgroups.SEEKERS_DIAGNOSED,))
        )
    planned.extend(
        add_group(
            _group_name(spec, SCHOOL_GROUP),
            (
                subgroups.BURDENED_ALL,
                subgroups.BURDENED_DIAGNOSED_ALL,
                subgroups.BURDENED_NOT_DIAGNOSED_ALL,
            ),
        )
    )
    return planned


def _with_suffixes(
    spec: QuestionnaireSpec,
    base: str,
    kind: str,
    items: Sequence[str],
    suffixes: Sequence[str | None],
    make: Callable[[str | None], _Compute],
) -> list[_Planned]:
    """One planned metric per suffix the spec offers (``None``: the whole school)."""
    planned = []
    for suffix in suffixes:
        if suffix is None:
            metric_id, depends = base, tuple(items)
        elif subgroups.is_available(spec, suffix):
            metric_id = subgroups.subgroup_id(base, suffix)
            depends = (*items, *subgroups.subgroup_items(spec, suffix))
        else:
            continue
        definition = MetricDefinition(
            metric_id, kind, DOMAIN, tuple(dict.fromkeys(depends)), SINCE
        )
        planned.append(_Planned(definition, make(suffix)))
    return planned


# --- spec and input lookups ----------------------------------------------------------


def _has_help_need(spec: QuestionnaireSpec) -> bool:
    if HELP_NEED_QUESTION not in spec.known_columns:
        return False
    question = spec.question(HELP_NEED_QUESTION)
    return question.kind is QuestionKind.SINGLE_CHOICE and question.yes_code is not None


def _option_column(spec: QuestionnaireSpec, code: str) -> str:
    """The ``HELPALL`` column of an option an id names; error if the spec lacks it."""
    for option in spec.multi_select_options(HELP_SOURCES_QUESTION):
        if _option_code(option.code) == code:
            return option.code
    raise KeyError(
        f"{HELP_SOURCES_QUESTION} of spec {spec.version} has no option {code}, "
        "which a help metric id names"
    )


def _group_name(spec: QuestionnaireSpec, name: str) -> str:
    """A code group of ``HELPALL`` an id names; an error if the spec lacks it."""
    if name not in {g.name for g in spec.groups_of(HELP_SOURCES_QUESTION)}:
        raise KeyError(
            f"{HELP_SOURCES_QUESTION} of spec {spec.version} has no code group "
            f"{name}, which a help metric id names"
        )
    return name


def _option_code(column: str) -> str:
    """``FAMI`` for ``HELPALL[FAMI]``, ``other`` for ``HELPALL[other]``."""
    return column.removeprefix(f"{HELP_SOURCES_QUESTION}[").removesuffix("]")


def _population(
    inputs: _Inputs, spec: QuestionnaireSpec, suffix: str | None
) -> pd.Series | None:
    """Membership of ``suffix``; ``None`` (everyone) for the whole school."""
    if suffix is None:
        return None
    return subgroups.membership(inputs.responses, inputs.features, spec, suffix)


def _answers(responses: pd.DataFrame, code: str) -> pd.Series:
    """A single-choice column as nullable text; ``NA`` where it is empty."""
    if code not in responses.columns:
        raise KeyError(f"Column {code} is missing; validate the responses")
    return responses[code].astype(pd.StringDtype(na_value=pd.NA))


def _bool(values: pd.Series) -> pd.Series:
    return values.astype(pd.BooleanDtype()).fillna(False).astype(bool)
