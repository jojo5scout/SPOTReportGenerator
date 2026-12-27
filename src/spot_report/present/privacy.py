"""Privacy display rules (architecture section 9, rules 1 and 2; ADR 0006).

This module is the single place where the rules are implemented. It returns decision
objects (enums and frozen dataclasses), never formatted strings and never report text:
number formatting lives in ``present/formatting.py`` and the macros that combine both
are built on top of this module. Metrics and snapshots keep exact counts; nothing here
changes them.

Rule 1, minimum group size
    :class:`PrivacyConfig` holds ``min_group_size`` (default 10; smaller values are
    rejected). :meth:`PrivacyConfig.group_shown` says whether a subgroup with ``n``
    valid answers may be shown; it accepts an int or any metric with an ``n``
    (``Proportion``, ``Count``, ``Summary``, ``Distribution``). Means, SDs and medians
    follow this rule only. :meth:`PrivacyConfig.check_school` raises
    :class:`SchoolTooSmallError` when the whole school has fewer valid respondents than
    ``min_group_size`` (the command line maps it to exit code 4); its message contains
    counts only.

Rule 2, small counts (for a group that rule 1 allows)
    :func:`count_decision` turns a count ``k`` (and the group size ``n`` for the share)
    into a :class:`CountDecision`:

    * ``k == 0``: :attr:`CountDisplay.ZERO`; the share is hidden, or
      :attr:`ShareDisplay.ZERO` when the caller passes ``share_required=True`` (a share
      column that needs a value);
    * ``1 <= k <= 4``: :attr:`CountDisplay.FEWER_THAN_5`, share hidden, ``count`` is
      ``None`` so the exact number cannot reach a template by accident;
    * ``k >= 5``: :attr:`CountDisplay.NUMBER` with the number; the share is
      :attr:`ShareDisplay.VALUE` (``share_fraction`` is ``k / n``; rounding is the job
      of the formatting module) or :attr:`ShareDisplay.BELOW_ONE_PERCENT` when the share
      rounds half-up to 0 %, that is ``200 * k < n`` (exact integer arithmetic). Without
      ``n`` the share is hidden.

    Wrappers: :func:`proportion_decision` and :func:`distribution_decisions`.

Other places that name the rule
    * tables: :func:`needs_small_count_footnote` for the counts a table shows;
    * ranked lists in the text: :func:`ranked_list_entries` keeps entries with at least
      5 respondents or mentions;
    * ranked tables and charts: :func:`ranked_order` sorts only entries with at least 5
      by their count, the others keep a fixed order (:func:`wish_order` for the wish
      categories);
    * wish examples: :func:`wish_examples_allowed` (at least 5 mentions);
    * charts: :func:`chart_label` gives the label decision and whether the
      mark is drawn.
      In stacked 100 % bars a segment of 1 to 4 is drawn at its true width with the
      label ``<5``; in other charts (grouped bars, bubbles) the mark is left out and
      only the label remains.

Error messages contain counts and parameter names only, never response values.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from spot_report.metrics.types import Distribution, Proportion

__all__ = [
    "MIN_GROUP_SIZE_FLOOR",
    "SMALL_COUNT_LIMIT",
    "ChartKind",
    "ChartLabel",
    "CountDecision",
    "CountDisplay",
    "PrivacyConfig",
    "PrivacyConfigError",
    "SchoolTooSmallError",
    "ShareDisplay",
    "chart_label",
    "count_decision",
    "distribution_decisions",
    "needs_small_count_footnote",
    "proportion_decision",
    "ranked_list_entries",
    "ranked_order",
    "wish_examples_allowed",
    "wish_order",
]

#: Lowest allowed ``min_group_size`` (rule 1); the configuration rejects smaller values.
MIN_GROUP_SIZE_FLOOR = 10

#: Rule 2: counts from 1 up to this value minus one are shown as ``<5``; from this
#: value on a count is shown as a number.
SMALL_COUNT_LIMIT = 5


# --------------------------------------------------------------------------------------
# Errors
# --------------------------------------------------------------------------------------


class PrivacyConfigError(ValueError):
    """The privacy configuration violates rule 1 (``min_group_size`` below 10)."""


class SchoolTooSmallError(ValueError):
    """The whole school has fewer valid respondents than rule 1 requires.

    No report is produced (exit code 4 on the command line). The message holds counts
    only; ``n_respondents`` and ``minimum`` are available as attributes.
    """

    def __init__(self, n_respondents: int, minimum: int) -> None:
        super().__init__(
            f"Too few respondents for a report: {n_respondents} valid, "
            f"at least {minimum} required"
        )
        self.n_respondents = n_respondents
        self.minimum = minimum


# --------------------------------------------------------------------------------------
# Rule 1: minimum group size
# --------------------------------------------------------------------------------------


class _HasN(Protocol):
    @property
    def n(self) -> int: ...


def _plain_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    return value


def _count_arg(name: str, value: object) -> int:
    value = _plain_int(name, value)
    if value < 0:
        raise ValueError(f"{name} must not be negative")
    return value


@dataclass(frozen=True)
class PrivacyConfig:
    """Rule 1 configuration: the minimum number of valid answers of a shown group."""

    min_group_size: int = MIN_GROUP_SIZE_FLOOR

    def __post_init__(self) -> None:
        _plain_int("min_group_size", self.min_group_size)
        if self.min_group_size < MIN_GROUP_SIZE_FLOOR:
            raise PrivacyConfigError(
                f"min_group_size must be at least {MIN_GROUP_SIZE_FLOOR}, "
                f"got {self.min_group_size}"
            )

    def group_shown(self, group: int | _HasN) -> bool:
        """Whether a (sub)group with these valid answers may be shown.

        ``group`` is the number of valid answers or a metric with an ``n``.
        """
        n = group if isinstance(group, int) else group.n
        return _count_arg("n", n) >= self.min_group_size

    def check_school(self, n_respondents: int) -> None:
        """Raise :class:`SchoolTooSmallError` if the whole school is too small."""
        if not self.group_shown(n_respondents):
            raise SchoolTooSmallError(n_respondents, self.min_group_size)


# --------------------------------------------------------------------------------------
# Rule 2: small counts
# --------------------------------------------------------------------------------------


class CountDisplay(Enum):
    """How a count is displayed."""

    ZERO = "zero"
    FEWER_THAN_5 = "fewer_than_5"
    NUMBER = "number"


class ShareDisplay(Enum):
    """How the share of a count is displayed."""

    HIDDEN = "hidden"
    ZERO = "zero"  # 0 %, where a share column requires a value
    BELOW_ONE_PERCENT = "below_one_percent"
    VALUE = "value"


@dataclass(frozen=True)
class CountDecision:
    """Display decision for one count.

    ``count`` is the number to show: ``0`` for :attr:`CountDisplay.ZERO`, the exact
    count for :attr:`CountDisplay.NUMBER`, and ``None`` for
    :attr:`CountDisplay.FEWER_THAN_5` (the exact count is not passed on).
    ``share_fraction`` (``k / n``, not rounded) is set only for
    :attr:`ShareDisplay.VALUE`.
    """

    display: CountDisplay
    count: int | None
    share: ShareDisplay = ShareDisplay.HIDDEN
    share_fraction: float | None = None

    @property
    def is_small(self) -> bool:
        """True for counts of 1 to 4 (the ``<5`` marker, table footnote)."""
        return self.display is CountDisplay.FEWER_THAN_5


def count_decision(
    k: int, n: int | None = None, *, share_required: bool = False
) -> CountDecision:
    """Apply rule 2 to count ``k`` of a group of ``n`` valid answers.

    The caller has checked rule 1 for the group. ``n`` is only needed for the share; if
    it is ``None`` the share is hidden for ``k >= 5``. ``share_required`` makes a zero
    count carry :attr:`ShareDisplay.ZERO` instead of no share.
    """
    k = _count_arg("k", k)
    if n is not None:
        n = _count_arg("n", n)
        if k > n:
            raise ValueError("k must not exceed n")
    if k == 0:
        share = ShareDisplay.ZERO if share_required else ShareDisplay.HIDDEN
        return CountDecision(CountDisplay.ZERO, 0, share)
    if k < SMALL_COUNT_LIMIT:
        return CountDecision(CountDisplay.FEWER_THAN_5, None)
    if not n:
        return CountDecision(CountDisplay.NUMBER, k)
    if 200 * k < n:  # share < 0.5 %: rounds half-up to 0 %
        return CountDecision(CountDisplay.NUMBER, k, ShareDisplay.BELOW_ONE_PERCENT)
    return CountDecision(CountDisplay.NUMBER, k, ShareDisplay.VALUE, k / n)


def proportion_decision(
    proportion: Proportion, *, share_required: bool = False
) -> CountDecision:
    """Rule 2 for the count ``k`` of a proportion, with ``n`` as the share base."""
    return count_decision(proportion.k, proportion.n, share_required=share_required)


def distribution_decisions(
    distribution: Distribution, *, share_required: bool = False
) -> tuple[CountDecision, ...]:
    """Rule 2 for every category count of a distribution, in category order."""
    n = distribution.n
    return tuple(
        count_decision(count, n, share_required=share_required)
        for count in distribution.counts
    )


def needs_small_count_footnote(counts: Iterable[int | CountDecision]) -> bool:
    """Whether a table that shows these counts needs the ``<5`` footnote.

    Pass the counts (or their decisions) of the cells the table actually shows, that is
    of groups that rule 1 allows. True if at least one is 1 to 4.
    """
    return any(
        item.is_small
        if isinstance(item, CountDecision)
        else count_decision(item).is_small
        for item in counts
    )


def ranked_list_entries[K](
    entries: Iterable[tuple[K, int]],
) -> tuple[tuple[K, int], ...]:
    """Keep the ``(key, count)`` entries with a count of at least 5; order kept."""
    return tuple(
        (key, count)
        for key, count in entries
        if _count_arg("count", count) >= SMALL_COUNT_LIMIT
    )


def ranked_order[K](
    entries: Iterable[tuple[K, int]], *, last: Collection[K] = ()
) -> tuple[K, ...]:
    """The keys of a ranked table or chart in the order in which they are shown.

    Entries with a count of at least 5 come first, by count (a tie keeps the given
    order); entries of 1 to 4 and of 0 follow in the **given** order, which has to be a
    fixed one (the order of the questionnaire). Sorting them by their exact counts would
    show what ``<5`` hides. The keys in ``last`` ("other") always come at the end.
    """
    pairs = [(key, _count_arg("count", count)) for key, count in entries]
    ranked = sorted(ranked_list_entries(pairs), key=lambda entry: -entry[1])
    order = [key for key, _ in ranked]
    order += [key for key, count in pairs if count < SMALL_COUNT_LIMIT]
    return tuple(
        [key for key in order if key not in last]
        + [key for key, _ in pairs if key in last]
    )


def wish_order(mentions: Mapping[str, int], keys: Iterable[str]) -> tuple[str, ...]:
    """The wish categories to show, in order: :func:`ranked_order` without a zero.

    ``keys`` are the category keys in their fixed order (``WISH_CATEGORIES`` of
    ``labels.yaml``). The order of the wishes file is not used: a file sorted by
    mentions would show the ranking of the ``<5`` categories. Every key of ``mentions``
    has to be one of ``keys``; the callers check that and report a missing one.
    """
    return ranked_order((key, mentions[key]) for key in keys if mentions.get(key))


def wish_examples_allowed(mentions: int) -> bool:
    """Whether paraphrased examples may be shown for a wish category (>= 5 mentions)."""
    return _count_arg("mentions", mentions) >= SMALL_COUNT_LIMIT


# --------------------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------------------


class ChartKind(Enum):
    """Chart families that the rule distinguishes."""

    STACKED_100 = "stacked_100"
    OTHER = "other"  # grouped bars, bubbles, ...


@dataclass(frozen=True)
class ChartLabel:
    """Label and mark decision for one value of a chart.

    ``label`` follows rule 2 like a table cell. ``draw_mark`` says whether the bar,
    segment or bubble is drawn: always true except for counts of 1 to 4 in charts other
    than stacked 100 % bars, where only the label remains.
    """

    label: CountDecision
    draw_mark: bool


def chart_label(
    k: int, n: int | None = None, *, kind: ChartKind = ChartKind.OTHER
) -> ChartLabel:
    """Decide label and mark for count ``k`` of ``n`` in a chart of the given kind."""
    label = count_decision(k, n)
    draw_mark = kind is ChartKind.STACKED_100 or not label.is_small
    return ChartLabel(label, draw_mark)
