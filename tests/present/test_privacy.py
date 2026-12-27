"""Tests for the privacy display rules (architecture section 9, ADR 0006)."""

from __future__ import annotations

import pytest

from spot_report.metrics.types import Count, Distribution, Proportion, Summary
from spot_report.present.privacy import (
    ChartKind,
    CountDecision,
    CountDisplay,
    PrivacyConfig,
    PrivacyConfigError,
    SchoolTooSmallError,
    ShareDisplay,
    chart_label,
    count_decision,
    distribution_decisions,
    needs_small_count_footnote,
    proportion_decision,
    ranked_list_entries,
    ranked_order,
    wish_examples_allowed,
    wish_order,
)

# --------------------------------------------------------------------------------------
# Rule 1
# --------------------------------------------------------------------------------------


def test_default_min_group_size_is_ten() -> None:
    assert PrivacyConfig().min_group_size == 10


@pytest.mark.parametrize("value", [9, 5, 0, -1])
def test_config_rejects_values_below_ten(value: int) -> None:
    with pytest.raises(PrivacyConfigError, match="at least 10"):
        PrivacyConfig(min_group_size=value)


@pytest.mark.parametrize("value", [10, 12, 30])
def test_config_accepts_ten_and_above(value: int) -> None:
    assert PrivacyConfig(min_group_size=value).min_group_size == value


@pytest.mark.parametrize("value", [10.0, "10", True, None])
def test_config_rejects_non_int(value: object) -> None:
    with pytest.raises(TypeError):
        PrivacyConfig(min_group_size=value)  # type: ignore[arg-type]


def test_config_is_frozen() -> None:
    with pytest.raises(AttributeError):
        PrivacyConfig().min_group_size = 20  # type: ignore[misc]


@pytest.mark.parametrize(
    ("n", "shown"), [(0, False), (9, False), (10, True), (11, True)]
)
def test_group_shown_default(n: int, shown: bool) -> None:
    assert PrivacyConfig().group_shown(n) is shown


@pytest.mark.parametrize(("n", "shown"), [(10, False), (11, False), (12, True)])
def test_group_shown_with_min_group_size_12(n: int, shown: bool) -> None:
    assert PrivacyConfig(min_group_size=12).group_shown(n) is shown


def test_group_shown_accepts_metrics_with_n() -> None:
    config = PrivacyConfig()
    assert config.group_shown(Proportion(k=2, n=10))
    assert not config.group_shown(Proportion(k=2, n=9))
    assert config.group_shown(Count(n=10))
    assert config.group_shown(Distribution(("a", "b"), (6, 4)))
    assert not config.group_shown(Distribution(("a", "b"), (5, 4)))
    summary = Summary(10, 0, 1.0, 0.5, 1.0, 0.5, 1.5, 0.0, 2.0)
    assert config.group_shown(summary)
    assert not config.group_shown(
        Summary(0, 3, None, None, None, None, None, None, None)
    )


def test_group_shown_rejects_negative_n() -> None:
    with pytest.raises(ValueError, match="negative"):
        PrivacyConfig().group_shown(-1)


def test_school_below_threshold_raises_with_counts_only() -> None:
    with pytest.raises(SchoolTooSmallError) as info:
        PrivacyConfig().check_school(9)
    assert info.value.n_respondents == 9
    assert info.value.minimum == 10
    assert str(info.value) == (
        "Too few respondents for a report: 9 valid, at least 10 required"
    )


def test_school_at_threshold_is_fine() -> None:
    PrivacyConfig().check_school(10)
    PrivacyConfig().check_school(500)


def test_school_threshold_follows_min_group_size() -> None:
    config = PrivacyConfig(min_group_size=12)
    with pytest.raises(SchoolTooSmallError):
        config.check_school(11)
    config.check_school(12)


def test_school_too_small_is_a_value_error() -> None:
    assert issubclass(SchoolTooSmallError, ValueError)


# --------------------------------------------------------------------------------------
# Rule 2: counts
# --------------------------------------------------------------------------------------


def test_zero_is_shown_without_share() -> None:
    decision = count_decision(0, 100)
    assert decision == CountDecision(CountDisplay.ZERO, 0, ShareDisplay.HIDDEN)
    assert not decision.is_small


def test_zero_with_required_share_is_zero_percent() -> None:
    decision = count_decision(0, 100, share_required=True)
    assert decision.display is CountDisplay.ZERO
    assert decision.share is ShareDisplay.ZERO
    assert decision.share_fraction is None


@pytest.mark.parametrize("k", [1, 2, 3, 4])
def test_one_to_four_is_fewer_than_five_without_share(k: int) -> None:
    decision = count_decision(k, 59)
    assert decision.display is CountDisplay.FEWER_THAN_5
    assert decision.count is None
    assert decision.share is ShareDisplay.HIDDEN
    assert decision.share_fraction is None
    assert decision.is_small


def test_share_required_does_not_change_small_counts() -> None:
    assert count_decision(4, 59, share_required=True) == count_decision(4, 59)


def test_five_is_shown_with_share() -> None:
    decision = count_decision(5, 50)
    assert decision.display is CountDisplay.NUMBER
    assert decision.count == 5
    assert decision.share is ShareDisplay.VALUE
    assert decision.share_fraction == pytest.approx(0.1)
    assert not decision.is_small


def test_two_of_five_hundred_is_fewer_than_five() -> None:
    decision = count_decision(2, 500)
    assert decision.display is CountDisplay.FEWER_THAN_5
    assert decision.share is ShareDisplay.HIDDEN


def test_five_of_eleven_hundred_is_below_one_percent() -> None:
    decision = count_decision(5, 1100)
    assert decision.display is CountDisplay.NUMBER
    assert decision.count == 5
    assert decision.share is ShareDisplay.BELOW_ONE_PERCENT
    assert decision.share_fraction is None


def test_share_edge_exactly_half_percent_rounds_up_to_one_percent() -> None:
    # 200 * k == n: the share is exactly 0.5 %, half-up gives 1 %, so it is a value.
    decision = count_decision(5, 1000)
    assert 200 * 5 == 1000
    assert decision.share is ShareDisplay.VALUE
    assert decision.share_fraction == pytest.approx(0.005)


def test_share_edge_just_below_half_percent() -> None:
    assert count_decision(5, 1001).share is ShareDisplay.BELOW_ONE_PERCENT


def test_large_numbers_use_exact_arithmetic() -> None:
    n = 10**18
    assert count_decision(5 * 10**15, n).share is ShareDisplay.VALUE
    assert count_decision(5 * 10**15 - 1, n).share is ShareDisplay.BELOW_ONE_PERCENT


def test_without_group_size_the_share_is_hidden() -> None:
    decision = count_decision(7)
    assert decision.display is CountDisplay.NUMBER
    assert decision.count == 7
    assert decision.share is ShareDisplay.HIDDEN


def test_count_decision_validates_arguments() -> None:
    with pytest.raises(ValueError, match="exceed"):
        count_decision(6, 5)
    with pytest.raises(ValueError, match="negative"):
        count_decision(-1, 5)
    with pytest.raises(TypeError):
        count_decision(True)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        count_decision(1.0)  # type: ignore[arg-type]


def test_decisions_are_frozen() -> None:
    with pytest.raises(AttributeError):
        count_decision(5, 50).count = 6  # type: ignore[misc]


def test_proportion_decision() -> None:
    assert (
        proportion_decision(Proportion(k=3, n=40)).display is CountDisplay.FEWER_THAN_5
    )
    decision = proportion_decision(Proportion(k=10, n=40))
    assert decision.share_fraction == pytest.approx(0.25)
    assert proportion_decision(Proportion(k=0, n=40), share_required=True).share is (
        ShareDisplay.ZERO
    )


def test_distribution_decisions() -> None:
    distribution = Distribution(("a", "b", "c", "d"), (0, 3, 5, 1092))
    decisions = distribution_decisions(distribution)
    assert [d.display for d in decisions] == [
        CountDisplay.ZERO,
        CountDisplay.FEWER_THAN_5,
        CountDisplay.NUMBER,
        CountDisplay.NUMBER,
    ]
    assert decisions[2].share is ShareDisplay.BELOW_ONE_PERCENT
    assert decisions[3].share is ShareDisplay.VALUE
    assert distribution_decisions(distribution, share_required=True)[0].share is (
        ShareDisplay.ZERO
    )


def test_distribution_decisions_empty() -> None:
    assert distribution_decisions(Distribution((), ())) == ()


# --------------------------------------------------------------------------------------
# Footnote, ranked lists, wish examples
# --------------------------------------------------------------------------------------


def test_footnote_needed_when_any_count_is_one_to_four() -> None:
    assert needs_small_count_footnote([12, 0, 4, 30])
    assert needs_small_count_footnote([1])


def test_footnote_not_needed_for_zero_and_five_or_more() -> None:
    assert not needs_small_count_footnote([0, 5, 30])
    assert not needs_small_count_footnote([])


def test_footnote_accepts_decisions() -> None:
    small = count_decision(2, 50)
    big = count_decision(20, 50)
    assert needs_small_count_footnote([big, small])
    assert not needs_small_count_footnote([big, count_decision(0, 50)])
    assert needs_small_count_footnote(
        distribution_decisions(Distribution(("a", "b"), (3, 20)))
    )


def test_ranked_list_keeps_entries_of_at_least_five_in_order() -> None:
    entries = [("x", 40), ("y", 5), ("z", 4), ("w", 1), ("v", 0)]
    assert ranked_list_entries(entries) == (("x", 40), ("y", 5))


def test_ranked_list_from_distribution() -> None:
    distribution = Distribution(("a", "b", "c"), (9, 4, 5))
    kept = ranked_list_entries(
        zip(distribution.categories, distribution.counts, strict=True)
    )
    assert kept == (("a", 9), ("c", 5))


def test_ranked_list_may_be_empty() -> None:
    assert ranked_list_entries([("a", 4)]) == ()
    assert ranked_list_entries([]) == ()


def test_ranked_order_sorts_only_entries_of_at_least_five() -> None:
    entries = [("a", 1), ("b", 5), ("c", 0), ("d", 4), ("e", 40), ("f", 2)]
    assert ranked_order(entries) == ("e", "b", "a", "c", "d", "f")


def test_ranked_order_of_small_entries_does_not_depend_on_their_counts() -> None:
    orders = {
        ranked_order([("a", i), ("b", 9), ("c", j), ("d", k)])
        for i in range(5)
        for j in range(5)
        for k in range(5)
    }
    assert orders == {("b", "a", "c", "d")}


def test_wish_order_ignores_the_order_of_the_file_and_leaves_out_zeros() -> None:
    keys = ("a", "b", "c", "d", "e")
    for mentions in ({"d": 4, "b": 1, "e": 7, "a": 0}, {"b": 1, "e": 7, "d": 4}):
        assert wish_order(mentions, keys) == ("e", "b", "d")


def test_ranked_order_ties_and_last_keys() -> None:
    assert ranked_order([("a", 7), ("b", 7), ("c", 8)]) == ("c", "a", "b")
    entries = [("a", 3), ("other", 50), ("b", 6)]
    assert ranked_order(entries, last=("other",)) == ("b", "a", "other")
    assert ranked_order([], last=("other",)) == ()


@pytest.mark.parametrize(
    ("mentions", "allowed"), [(0, False), (1, False), (4, False), (5, True), (50, True)]
)
def test_wish_examples_need_five_mentions(mentions: int, allowed: bool) -> None:
    assert wish_examples_allowed(mentions) is allowed


# --------------------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("k", [1, 4])
def test_stacked_bar_keeps_small_segment_at_true_width_with_label(k: int) -> None:
    result = chart_label(k, 80, kind=ChartKind.STACKED_100)
    assert result.draw_mark
    assert result.label.display is CountDisplay.FEWER_THAN_5
    assert result.label.share is ShareDisplay.HIDDEN


@pytest.mark.parametrize("k", [1, 4])
def test_other_charts_leave_small_marks_out_but_keep_the_label(k: int) -> None:
    for result in (chart_label(k, 80), chart_label(k, 80, kind=ChartKind.OTHER)):
        assert not result.draw_mark
        assert result.label.display is CountDisplay.FEWER_THAN_5


@pytest.mark.parametrize("kind", list(ChartKind))
def test_zero_and_large_counts_are_drawn_in_every_chart(kind: ChartKind) -> None:
    zero = chart_label(0, 80, kind=kind)
    assert zero.draw_mark
    assert zero.label.display is CountDisplay.ZERO
    five = chart_label(5, 80, kind=kind)
    assert five.draw_mark
    assert five.label.display is CountDisplay.NUMBER
    assert five.label.share is ShareDisplay.VALUE
