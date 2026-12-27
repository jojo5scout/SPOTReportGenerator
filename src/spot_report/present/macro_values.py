"""Value formatting for the report macros (ADR 0005 appendix A.4, ADR 0006).

Every function takes a :class:`~spot_report.present.macro_context.MacroContext`, the id
of a metric (and a category for a distribution) and returns text. All of them go
through ``present/privacy.py`` and ``present/formatting.py``; nothing here rounds or
decides what may be shown on its own.

Display rules, for a group that has ``n`` valid answers and a count ``k``:

* rule 1: the group is below ``min_group_size`` -> a dash (also for ``n(...)``: the size
  of a hidden group is not shown);
* rule 2 (ADR 0006): ``k == 0`` -> ``0``; ``1 <= k <= 4`` -> ``<5`` without a share;
  ``k >= 5`` -> the number and its share, a share that rounds to 0 as ``<1 %``.

What each function shows, as (``k == 0``, ``k`` of 1 to 4, ``k >= 5``); a hidden
group is always a dash:

* ``count``: ``0``, ``<5``, ``148``;
* ``pct``: ``0 %``, ``<5``, ``25 %`` (or ``<1 %``);
* ``kp``: ``0``, ``<5``, ``148 (25 %)``;
* ``pk``: ``0``, ``<5``, ``25 % (148)``;
* ``cell``: ``0 % (n = 59)``, ``<5 (n = 59)``, ``25 % (n = 59)``;
* ``kp_words``: the word for "nobody", the word for "fewer than 5", ``102 (17 %)``;
* ``pct_words``: ``0 %``, the word for "fewer than 5", ``25 %`` (or ``<1 %``).

``count_raw``, ``sd_raw``, ``mean_raw`` and ``count_sum_raw`` return numbers for
conditions only. They
are :class:`RawNumber` and :class:`RawSd`, which raise :class:`RawValueError` when a
template tries to print them (and ``num`` refuses them), so a raw count cannot reach
the report by accident. Arithmetic with them gives a raw number again, a division a
float (a share for a condition).

A count of 1 to 4 that is shown as the marker ``<5`` is reported to the table state of
the context (``<5`` footnote, see ``macro_context``); the word forms of ``kp_words``
and of the sentences are not.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from fractions import Fraction

from spot_report.metrics.types import Count, Distribution, Proportion, Summary
from spot_report.present import privacy
from spot_report.present.formatting import (
    MEAN_DIGITS,
    Number,
    NumberFormat,
    format_count,
    format_decimal,
    format_mean,
    format_median,
    format_percent,
    format_sd,
    round_half_up,
    to_decimal,
)
from spot_report.present.macro_context import (
    DASH,
    MacroContext,
    MacroError,
    label_text,
    metric_of,
)
from spot_report.present.privacy import CountDecision, CountDisplay, ShareDisplay

__all__ = [
    "FEWER_THAN_5",
    "RESPONDENTS_METRIC",
    "RawNumber",
    "RawSd",
    "RawValueError",
    "Tally",
    "cell",
    "count",
    "count_label",
    "count_raw",
    "count_sum",
    "count_sum_raw",
    "count_text",
    "decide",
    "kp",
    "kp_not",
    "kp_of",
    "kp_of_all",
    "kp_sum_of",
    "kp_words",
    "lt5",
    "mcell",
    "mean",
    "mean_raw",
    "median",
    "n_of",
    "num",
    "pct",
    "pct_of",
    "pct_sum_of",
    "pct_words",
    "pk",
    "pk_sum",
    "ref_pct",
    "sd",
    "sd_raw",
    "share_text",
    "size_text",
    "tally",
    "tally_sum_of",
]

#: Marker of a count of 1 to 4 (ADR 0006).
FEWER_THAN_5 = "<5"

#: The metric whose ``n`` is "all participants" (denominator of ``kp_of_all``).
RESPONDENTS_METRIC = "demography.respondents.count"


# --------------------------------------------------------------------------------------
# Raw numbers for conditions
# --------------------------------------------------------------------------------------


class RawValueError(MacroError):
    """A raw number was printed or passed to a display function."""


def _refuse(kind: str) -> RawValueError:
    return RawValueError(
        f"a raw {kind} is for conditions only; show it with count, kp, lt5, ..."
    )


class RawNumber(int):
    """A count for conditions. Printing it raises :class:`RawValueError`."""

    __slots__ = ()

    def __str__(self) -> str:
        raise _refuse("count")

    def __format__(self, spec: str) -> str:
        raise _refuse("count")

    def __add__(self, other: float) -> RawNumber | float:
        return _again(int(self) + other)

    def __radd__(self, other: float) -> RawNumber | float:
        return _again(other + int(self))

    def __sub__(self, other: float) -> RawNumber | float:
        return _again(int(self) - other)

    def __rsub__(self, other: float) -> RawNumber | float:
        return _again(other - int(self))

    def __mul__(self, other: float) -> RawNumber | float:
        return _again(int(self) * other)

    def __rmul__(self, other: float) -> RawNumber | float:
        return _again(other * int(self))


def _again(result: int | float) -> RawNumber | float:
    """Keep an integer result raw; floats (shares for conditions) stay floats."""
    return RawNumber(result) if type(result) is int else result


class RawSd(float):
    """A standard deviation for ``effect(...)``. Printing it raises."""

    __slots__ = ()

    def __str__(self) -> str:
        raise _refuse("value")

    def __format__(self, spec: str) -> str:
        raise _refuse("value")


# --------------------------------------------------------------------------------------
# Tally: k of n and the group that rule 1 looks at
# --------------------------------------------------------------------------------------


class Tally:
    """A count ``k``, the share base ``n`` (``None``: no share) and the group size."""

    __slots__ = ("base", "k", "n")

    def __init__(self, k: int, n: int | None, base: int) -> None:
        self.k = k
        self.n = n
        self.base = base


def tally(mc: MacroContext, metric_id: str, cat: str | None = None) -> Tally:
    """The count of a proportion, of a category of a distribution, or of a count."""
    metric = metric_of(mc, metric_id, (Proportion, Distribution, Count))
    if isinstance(metric, Proportion):
        _no_category(metric_id, cat)
        return Tally(metric.k, metric.n, metric.n)
    if isinstance(metric, Count):
        _no_category(metric_id, cat)
        return Tally(metric.n, None, metric.n)
    if cat is None:
        raise MacroError(
            f"metric {metric_id!r} is a distribution: a category is needed"
        )
    if cat not in metric.categories:
        raise MacroError(f"metric {metric_id!r} has no category {cat!r}")
    return Tally(metric.counts[metric.categories.index(cat)], metric.n, metric.n)


def _no_category(metric_id: str, cat: str | None) -> None:
    if cat is not None:
        raise MacroError(f"metric {metric_id!r} has no categories; do not pass one")


def _tally_sum(mc: MacroContext, metric_id: str, cats: Iterable[str]) -> Tally:
    """The summed count over categories of one distribution (the sum of a partition)."""
    categories = list(cats)
    if not categories:
        raise MacroError("a sum needs at least one category")
    if len(set(categories)) != len(categories):
        raise MacroError(f"a category is named twice in a sum over {metric_id!r}")
    parts = [tally(mc, metric_id, cat) for cat in categories]
    return Tally(sum(part.k for part in parts), parts[0].n, parts[0].base)


def _denominator(mc: MacroContext, denominator: int | str) -> int:
    """A free denominator: a number or the ``n`` of a metric."""
    if isinstance(denominator, bool) or not isinstance(denominator, int | str):
        raise MacroError("a denominator is a number or a metric id")
    if isinstance(denominator, int):
        return int(denominator)
    metric = metric_of(mc, denominator, (Proportion, Distribution, Count, Summary))
    return metric.n


# --------------------------------------------------------------------------------------
# Decisions and texts
# --------------------------------------------------------------------------------------


def decide(
    mc: MacroContext,
    k: int,
    n: int | None,
    base: int,
    *,
    share_required: bool = False,
    note: bool = True,
) -> CountDecision | None:
    """Rule 1 then rule 2; ``None`` for a hidden group.

    A count of 1 to 4 is reported to the table state (the ``<5`` footnote) unless
    ``note`` is false, for text that shows a word form instead of the marker.
    """
    if not mc.privacy.group_shown(base):
        return None
    try:
        decision = privacy.count_decision(k, n, share_required=share_required)
    except ValueError:
        raise MacroError("a count exceeds its denominator") from None
    if note:
        mc.table.note(decision)
    return decision


def share_text(mc: MacroContext, decision: CountDecision, n: int | None) -> str:
    """The share of a count of at least 5 (or the zero share)."""
    fmt = mc.number_format
    if decision.share is ShareDisplay.ZERO:
        return format_percent(0, fmt=fmt)
    if decision.share is ShareDisplay.BELOW_ONE_PERCENT:
        return f"<1{fmt.percent_sep}%"
    if decision.share is ShareDisplay.VALUE and decision.count is not None and n:
        return format_percent(Fraction(decision.count, n), fmt=fmt)
    raise MacroError("this helper needs a share, but the metric has no share base")


def count_text(mc: MacroContext, decision: CountDecision) -> str:
    """The count of a decision, ``<5`` for 1 to 4."""
    if decision.count is None:
        return FEWER_THAN_5
    return format_count(decision.count, mc.number_format)


def count_label(value: int, number_format: NumberFormat) -> str:
    """A bare count by rule 2, for a value outside the metrics (wish mentions)."""
    decision = privacy.count_decision(value)
    if decision.count is None:
        return FEWER_THAN_5
    return format_count(decision.count, number_format)


def size_text(mc: MacroContext, n: int) -> str:
    """A group size as ``(n = 59)``."""
    return f"(n = {format_count(n, mc.number_format)})"


def _show(mc: MacroContext, t: Tally, style: str) -> str:
    decision = decide(mc, t.k, t.n, t.base, share_required=style in ("pct", "cell"))
    if decision is None:
        return DASH
    if style == "count":
        return count_text(mc, decision)
    if style == "cell":
        assert t.n is not None  # a cell needs a share base (checked by ``cell``)
        size = size_text(mc, t.n)
        if decision.is_small:
            return f"{FEWER_THAN_5} {size}"
        return f"{share_text(mc, decision, t.n)} {size}"
    if decision.is_small:
        return FEWER_THAN_5
    if style == "pct":
        return share_text(mc, decision, t.n)
    if decision.display is CountDisplay.ZERO:
        return "0"
    share = share_text(mc, decision, t.n)
    if style == "kp":
        return f"{count_text(mc, decision)} ({share})"
    if style == "pk":
        return f"{share} ({count_text(mc, decision)})"
    raise MacroError(f"unknown display style {style!r}")


# --------------------------------------------------------------------------------------
# Counts and shares of one metric
# --------------------------------------------------------------------------------------


def count(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """The count: ``148``, ``<5``, ``0`` or a dash."""
    return _show(mc, tally(mc, metric_id, cat), "count")


def pct(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """The share: ``25 %``, ``<1 %``, ``0 %``; ``<5`` for 1 to 4; a dash."""
    return _show(mc, tally(mc, metric_id, cat), "pct")


def kp(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """Count with share: ``148 (25 %)``, ``<5``, ``0``, a dash."""
    return _show(mc, tally(mc, metric_id, cat), "kp")


def pk(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """Share with count: ``57 % (340)``, ``<5``, ``0``, a dash."""
    return _show(mc, tally(mc, metric_id, cat), "pk")


def pk_sum(mc: MacroContext, metric_id: str, cats: Sequence[str]) -> str:
    """Like :func:`pk` for the sum of several categories of one distribution."""
    return _show(mc, _tally_sum(mc, metric_id, cats), "pk")


def cell(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """A group cell: ``25 % (n = 600)``, ``<5 (n = 59)``, ``0 % (n = 59)``, a dash."""
    t = tally(mc, metric_id, cat)
    if t.n is None:
        raise MacroError(f"metric {metric_id!r} has no group size for a cell")
    return _show(mc, t, "cell")


def kp_words(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """Running text: ``102 (17 %)``, or the words for 1 to 4 and for none."""
    t = tally(mc, metric_id, cat)
    decision = decide(mc, t.k, t.n, t.base, note=False)
    if decision is None:
        return DASH
    if decision.is_small:
        return label_text(mc, "SMALL_NUMBERS", "fewer_than_5")
    if decision.display is CountDisplay.ZERO:
        return label_text(mc, "SMALL_NUMBERS", "nobody")
    return f"{count_text(mc, decision)} ({share_text(mc, decision, t.n)})"


def pct_words(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """The share for running text: like :func:`pct`, but words for a count of 1 to 4."""
    t = tally(mc, metric_id, cat)
    decision = decide(mc, t.k, t.n, t.base, share_required=True, note=False)
    if decision is None:
        return DASH
    if decision.is_small:
        return label_text(mc, "SMALL_NUMBERS", "fewer_than_5")
    return share_text(mc, decision, t.n)


def count_sum(mc: MacroContext, metric_id: str, cats: Sequence[str]) -> str:
    """The count of several categories of one distribution."""
    return _show(mc, _tally_sum(mc, metric_id, cats), "count")


def n_of(mc: MacroContext, metric_id: str) -> str:
    """The group size ``n`` of a metric; a dash for a group below the minimum."""
    metric = metric_of(mc, metric_id, (Proportion, Distribution, Count, Summary))
    if not mc.privacy.group_shown(metric.n):
        return DASH
    return format_count(metric.n, mc.number_format)


# --------------------------------------------------------------------------------------
# Free denominators and complements
# --------------------------------------------------------------------------------------


def _of(mc: MacroContext, t: Tally, denominator: int | str, style: str) -> str:
    n = _denominator(mc, denominator)
    return _show(mc, Tally(t.k, n, n), style)


def pct_of(
    mc: MacroContext, metric_id: str, cat: str | None, denominator: int | str
) -> str:
    """Share of a count in a free denominator (a number or the ``n`` of a metric)."""
    return _of(mc, tally(mc, metric_id, cat), denominator, "pct")


def kp_of(
    mc: MacroContext, metric_id: str, cat: str | None, denominator: int | str
) -> str:
    """Like :func:`kp` with a free denominator."""
    return _of(mc, tally(mc, metric_id, cat), denominator, "kp")


def tally_sum_of(
    mc: MacroContext, metric_id: str, cats: Sequence[str], denominator: int | str
) -> Proportion:
    """The summed categories in a free denominator as a proportion (for a rule)."""
    return Proportion(
        k=_tally_sum(mc, metric_id, cats).k, n=_denominator(mc, denominator)
    )


def pct_sum_of(
    mc: MacroContext, metric_id: str, cats: Sequence[str], denominator: int | str
) -> str:
    """Share of the summed categories in a free denominator."""
    return _of(mc, _tally_sum(mc, metric_id, cats), denominator, "pct")


def kp_sum_of(
    mc: MacroContext, metric_id: str, cats: Sequence[str], denominator: int | str
) -> str:
    """Like :func:`kp` for summed categories with a free denominator."""
    return _of(mc, _tally_sum(mc, metric_id, cats), denominator, "kp")


def kp_not(mc: MacroContext, metric_id: str) -> str:
    """:func:`kp` of the complement of a proportion (``n - k`` of ``n``)."""
    metric = metric_of(mc, metric_id, Proportion)
    return _show(mc, Tally(metric.n - metric.k, metric.n, metric.n), "kp")


def kp_of_all(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """:func:`kp` of a count as a share of all participants."""
    return _of(mc, tally(mc, metric_id, cat), RESPONDENTS_METRIC, "kp")


# --------------------------------------------------------------------------------------
# Means, standard deviations, medians
# --------------------------------------------------------------------------------------


def _summary(mc: MacroContext, metric_id: str) -> Summary:
    return metric_of(mc, metric_id, Summary)


def mean(mc: MacroContext, metric_id: str) -> str:
    """The mean with one decimal; a dash for a hidden group or an undefined mean."""
    summary = _summary(mc, metric_id)
    if not mc.privacy.group_shown(summary.n) or summary.mean is None:
        return DASH
    return format_mean(summary.mean, mc.number_format)


def sd(mc: MacroContext, metric_id: str) -> str:
    """The standard deviation with one decimal; a dash where it is not shown."""
    summary = _summary(mc, metric_id)
    if not mc.privacy.group_shown(summary.n) or summary.sd is None:
        return DASH
    return format_sd(summary.sd, mc.number_format)


def median(mc: MacroContext, metric_id: str) -> str:
    """The median; a dash where it is not shown."""
    summary = _summary(mc, metric_id)
    if not mc.privacy.group_shown(summary.n) or summary.median is None:
        return DASH
    return format_median(summary.median, mc.number_format)


def mcell(mc: MacroContext, metric_id: str) -> str:
    """Mean with group size: ``25.6 (n = 576)``; a dash where it is not shown."""
    text = mean(mc, metric_id)
    if text == DASH:
        return DASH
    return f"{text} {size_text(mc, _summary(mc, metric_id).n)}"


# --------------------------------------------------------------------------------------
# Free numbers and reference values
# --------------------------------------------------------------------------------------


def num(mc: MacroContext, value: Number, digits: int = 0) -> str:
    """A free number with ``digits`` decimals (a rate, an age, a reference value).

    Not a respondent count: a raw count is refused.
    """
    if isinstance(value, RawNumber | RawSd):
        raise _refuse("number")
    return format_decimal(value, digits, mc.number_format)


def ref_pct(mc: MacroContext, key: str, digits: int = 0) -> str:
    """A reference value in percent, ``ref_pct("study.female")``: ``26 %``, ``25.6 %``.

    ``key`` is ``<reference group>.<field>`` of ``references.yaml``; the value there
    is already a percentage.
    """
    if mc.references is None:
        raise MacroError("the render context has no 'references'")
    group, _, field_name = key.partition(".")
    try:
        value = mc.references.ref[group][field_name]
    except KeyError:
        raise MacroError(f"references.yaml has no reference value {key!r}") from None
    return format_percent(to_decimal(value) / 100, digits, mc.number_format)


def lt5(mc: MacroContext, value: int) -> str:
    """A count by rule 2 without a share: ``0``, ``<5`` or the number."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise MacroError("lt5 needs a whole number")
    decision = privacy.count_decision(int(value))
    mc.table.note(decision)
    return count_text(mc, decision)


# --------------------------------------------------------------------------------------
# Raw helpers for conditions
# --------------------------------------------------------------------------------------


def count_raw(mc: MacroContext, metric_id: str, cat: str | None = None) -> RawNumber:
    """The exact count, for conditions only."""
    return RawNumber(tally(mc, metric_id, cat).k)


def count_sum_raw(
    mc: MacroContext, pairs: Iterable[tuple[str, str | None]]
) -> RawNumber:
    """The exact sum of the counts of ``(metric id, category)`` pairs."""
    return RawNumber(sum(tally(mc, metric_id, cat).k for metric_id, cat in pairs))


def mean_raw(mc: MacroContext, metric_id: str) -> RawSd | None:
    """The mean rounded half-up to one decimal, as shown, for conditions only.

    Comparisons with reference values use the shown mean (ADR 0005 section 3.12).
    ``None`` for a hidden group or an undefined mean. Printing it raises; arithmetic
    with it gives a plain number (a difference to show with ``num``).
    """
    summary = _summary(mc, metric_id)
    if not mc.privacy.group_shown(summary.n) or summary.mean is None:
        return None
    return RawSd(float(round_half_up(summary.mean, MEAN_DIGITS)))


def sd_raw(mc: MacroContext, metric_id: str) -> RawSd | None:
    """The standard deviation as a number for ``effect(...)``; ``None`` if undefined."""
    value = _summary(mc, metric_id).sd
    return None if value is None else RawSd(value)
