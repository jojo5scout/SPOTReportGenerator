"""Tests for the comparison rules A to D (``present/rules.py``)."""

from __future__ import annotations

import dataclasses

import pytest

from spot_report.metrics.types import Proportion, Summary
from spot_report.present import rules
from spot_report.present.rules import (
    RULES,
    ComparisonRules,
    cmp_mean,
    cmp_share,
    effect,
    effect_value,
    effect_vs_reference,
    share_phrase,
)


def prop(k: int, n: int) -> Proportion:
    return Proportion(k=k, n=n)


def summ(n: int, mean: float | None, sd: float | None = 1.0) -> Summary:
    """A hand-made summary; every other statistic equals the mean."""
    if n == 0:
        return Summary(n=0, n_missing=0, mean=None, sd=None, median=None, q1=None,
                       q3=None, min=None, max=None)  # fmt: skip
    return Summary(n=n, n_missing=0, mean=mean, sd=sd, median=mean, q1=mean, q3=mean,
                   min=mean, max=mean)  # fmt: skip


# --------------------------------------------------------------------------------------
# Thresholds
# --------------------------------------------------------------------------------------


def test_thresholds_are_the_confirmed_ones() -> None:
    assert RULES.min_compare_n == 30
    assert RULES.share_pp == 5
    assert float(RULES.mean_sd) == 0.2
    assert [float(e) for e in RULES.effect] == [0.2, 0.5, 0.8]
    assert RULES.share_phrase_edges == (20, 30, 34, 46, 55, 65, 75)
    assert RULES.low_participation == 50


def test_thresholds_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        RULES.share_pp = 6  # type: ignore[misc]


def test_other_thresholds_can_be_passed_for_tests() -> None:
    strict = ComparisonRules(share_pp=1)
    assert cmp_share(prop(51, 100), prop(50, 100), strict) == "higher"
    assert cmp_share(prop(51, 100), prop(50, 100)) == "similar"


# --------------------------------------------------------------------------------------
# Rule A
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (prop(54, 100), prop(50, 100), "similar"),  # 4 pp
        (prop(55, 100), prop(50, 100), "higher"),  # exactly 5 pp: not similar
        (prop(56, 100), prop(50, 100), "higher"),
        (prop(46, 100), prop(50, 100), "similar"),
        (prop(45, 100), prop(50, 100), "lower"),  # exactly 5 pp: not similar
        (prop(44, 100), prop(50, 100), "lower"),
        (prop(50, 100), prop(50, 100), "similar"),
        (prop(0, 100), prop(0, 100), "similar"),
        (prop(100, 100), prop(0, 100), "higher"),
    ],
)
def test_rule_a_edge_of_five_percentage_points(
    a: Proportion, b: Proportion, expected: str
) -> None:
    assert cmp_share(a, b) == expected


def test_rule_a_compares_the_printed_rounded_shares() -> None:
    # 39.5 % (79/200) and 34.6 % (173/500) differ by 4.9 pp exactly, but the report
    # prints 40 % and 35 %: 5 pp, so the sentence must not say "similar".
    assert cmp_share(prop(79, 200), prop(173, 500)) == "higher"
    assert cmp_share(prop(173, 500), prop(79, 200)) == "lower"
    # 45.4 % (227/500) and 39.6 % (198/500) differ by 5.8 pp exactly; printed 45 % and
    # 40 %: exactly 5 pp, not similar either.
    assert cmp_share(prop(227, 500), prop(198, 500)) == "higher"
    # 44.6 % (223/500) and 39.4 % (197/500) differ by 5.2 pp exactly; printed 45 % and
    # 39 %: 6 pp.
    assert cmp_share(prop(223, 500), prop(197, 500)) == "higher"
    # 44.4 % (222/500) and 39.6 % (198/500): printed 44 % and 40 %, 4 pp: similar.
    assert cmp_share(prop(222, 500), prop(198, 500)) == "similar"


def test_rule_a_rounds_half_up_before_comparing() -> None:
    # 44.5 % (89/200) is printed as 45 %, 40 % stays 40 %: exactly 5 pp.
    assert cmp_share(prop(89, 200), prop(80, 200)) == "higher"
    # 44.4 % (111/250) is printed as 44 %: 4 pp, similar.
    assert cmp_share(prop(111, 250), prop(80, 200)) == "similar"


def test_rule_a_shares_printed_as_below_one_percent_are_zero() -> None:
    # 0.4 % is printed as "<1 %" (rounded 0); against 4 % that is 4 pp: similar.
    assert cmp_share(prop(2, 500), prop(4, 100)) == "similar"
    assert cmp_share(prop(2, 500), prop(5, 100)) == "lower"


def test_rule_a_exactly_five_points_with_different_group_sizes() -> None:
    # 45 % of 220 against 40 % of 60: exactly 5 pp.
    assert cmp_share(prop(99, 220), prop(24, 60)) == "higher"
    assert cmp_share(prop(24, 60), prop(99, 220)) == "lower"
    assert cmp_share(prop(27, 60), prop(24, 60)) == "higher"
    # 44.5 % (98/220) is printed as 45 %: exactly 5 pp against 40 %.
    assert cmp_share(prop(98, 220), prop(24, 60)) == "higher"
    # 44.1 % (97/220) is printed as 44 %: 4 pp.
    assert cmp_share(prop(97, 220), prop(24, 60)) == "similar"


def test_rule_a_clearly_similar_with_unequal_sizes() -> None:
    assert cmp_share(prop(41, 100), prop(17, 40)) == "similar"  # 41 % and 43 %
    assert cmp_share(prop(200, 400), prop(61, 120)) == "similar"  # 50 % and 51 %
    assert cmp_share(prop(56, 101), prop(50, 100)) == "higher"  # 55 % and 50 %


@pytest.mark.parametrize(
    ("n_a", "n_b", "expected"),
    [
        (29, 100, None),
        (100, 29, None),
        (29, 29, None),
        (30, 30, "higher"),
        (30, 100, "higher"),
        (100, 30, "higher"),
    ],
)
def test_rule_a_needs_both_groups_with_at_least_30(
    n_a: int, n_b: int, expected: str | None
) -> None:
    assert cmp_share(prop(n_a, n_a), prop(0, n_b)) == expected


def test_rule_a_none_for_empty_groups() -> None:
    assert cmp_share(prop(0, 0), prop(10, 100)) is None
    assert cmp_share(prop(10, 100), prop(0, 0)) is None
    assert cmp_share(prop(0, 0), prop(0, 0)) is None


def test_rule_a_none_when_minimum_is_zero_and_group_empty() -> None:
    zero = ComparisonRules(min_compare_n=0)
    assert cmp_share(prop(0, 0), prop(10, 100), zero) is None


def test_rule_a_uses_valid_answers_not_missing() -> None:
    a = Proportion(k=10, n=29, n_missing=50)
    assert cmp_share(a, prop(10, 100)) is None


# --------------------------------------------------------------------------------------
# Rule B
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mean_a", "mean_b", "expected"),
    [
        (10.0, 10.0, "similar"),
        (10.19, 10.0, "similar"),
        (10.2, 10.0, "higher"),  # exactly 0.2 SD: not similar
        (10.21, 10.0, "higher"),
        (9.81, 10.0, "similar"),
        (9.8, 10.0, "lower"),  # exactly 0.2 SD: not similar
        (9.79, 10.0, "lower"),
        (0.7, 0.5, "higher"),  # 0.7 - 0.5 is 0.19999999999999996 in floats
        (0.5, 0.7, "lower"),
        (25.8, 25.6, "higher"),
    ],
)
def test_rule_b_edge_of_point_two_sd(
    mean_a: float, mean_b: float, expected: str
) -> None:
    assert cmp_mean(summ(50, mean_a), summ(50, mean_b), 1.0) == expected


def test_rule_b_scales_with_the_sd() -> None:
    a, b = summ(50, 12.0), summ(50, 10.0)
    assert cmp_mean(a, b, 10.0) == "higher"  # 0.2 SD exactly
    assert cmp_mean(a, b, 10.1) == "similar"
    assert cmp_mean(a, b, 9.9) == "higher"


def test_rule_b_takes_the_sd_of_all_respondents_from_a_summary() -> None:
    a, b = summ(50, 12.0, sd=2.0), summ(50, 10.0, sd=2.0)
    everyone = summ(500, 11.0, sd=10.0)
    assert cmp_mean(a, b, everyone) == "higher"  # 2 / 10 = 0.2
    assert cmp_mean(a, b, summ(500, 11.0, sd=10.5)) == "similar"


@pytest.mark.parametrize(
    ("n_a", "n_b", "expected"),
    [
        (29, 30, None),
        (30, 29, None),
        (29, 29, None),
        (30, 30, "higher"),
        (31, 500, "higher"),
    ],
)
def test_rule_b_needs_both_groups_with_at_least_30(
    n_a: int, n_b: int, expected: str | None
) -> None:
    assert cmp_mean(summ(n_a, 11.0), summ(n_b, 10.0), 1.0) == expected


def test_rule_b_none_for_empty_groups_or_undefined_sd() -> None:
    empty = summ(0, None)
    assert cmp_mean(empty, summ(50, 10.0), 1.0) is None
    assert cmp_mean(summ(50, 10.0), empty, 1.0) is None
    assert cmp_mean(empty, empty, 1.0) is None
    assert cmp_mean(summ(50, 11.0), summ(50, 10.0), None) is None
    assert cmp_mean(summ(50, 11.0), summ(50, 10.0), 0.0) is None
    assert cmp_mean(summ(50, 11.0), summ(50, 10.0), summ(1, 10.0, sd=None)) is None
    assert cmp_mean(summ(50, 11.0), summ(50, 10.0), summ(0, None)) is None


# --------------------------------------------------------------------------------------
# Rule C
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0, "very_small"),
        (0.1, "very_small"),
        (0.19, "very_small"),
        (0.2, "small"),
        (0.21, "small"),
        (0.49, "small"),
        (0.5, "medium"),
        (0.51, "medium"),
        (0.79, "medium"),
        (0.8, "large"),
        (0.81, "large"),
        (3.0, "large"),
    ],
)
def test_rule_c_band_edges_both_sides(value: float, expected: str) -> None:
    assert effect_value(value) == expected
    assert effect_value(-value) == expected


def test_rule_c_float_noise_does_not_move_a_value_over_an_edge() -> None:
    assert 0.7 - 0.5 < 0.2  # the floating-point problem this guards against
    assert effect_value(0.7 - 0.5) == "small"
    assert effect_value(0.3 - 0.1) == "small"
    assert effect_value(2.3 - 1.5) == "large"  # 0.8 in decimals
    assert effect_value(0.79999) == "medium"  # a real difference still counts


def test_rule_c_none_and_integer_input() -> None:
    assert effect_value(None) is None
    assert effect_value(1) == "large"
    assert effect_value(0) == "very_small"


@pytest.mark.parametrize(
    ("mean_a", "mean_b", "expected"),
    [
        (10.0, 10.0, "very_small"),
        (10.19, 10.0, "very_small"),
        (10.2, 10.0, "small"),
        (10.49, 10.0, "small"),
        (10.5, 10.0, "medium"),
        (10.79, 10.0, "medium"),
        (10.8, 10.0, "large"),
        (9.8, 10.0, "small"),
        (9.2, 10.0, "large"),
        (0.7, 0.5, "small"),
    ],
)
def test_effect_of_two_groups(mean_a: float, mean_b: float, expected: str) -> None:
    assert effect(summ(50, mean_a), summ(50, mean_b), 1.0) == expected


def test_effect_uses_the_sd_given() -> None:
    a, b = summ(50, 12.0), summ(50, 10.0)
    assert effect(a, b, 4.0) == "medium"  # 0.5
    assert effect(a, b, summ(500, 11.0, sd=2.5)) == "large"  # 0.8


def test_effect_does_not_apply_the_group_size_minimum() -> None:
    assert effect(summ(5, 11.0), summ(5, 10.0), 1.0) == "large"


def test_effect_none_for_empty_groups_or_unusable_sd() -> None:
    assert effect(summ(0, None), summ(50, 10.0), 1.0) is None
    assert effect(summ(50, 10.0), summ(0, None), 1.0) is None
    assert effect(summ(50, 11.0), summ(50, 10.0), None) is None
    assert effect(summ(50, 11.0), summ(50, 10.0), 0) is None
    assert effect(summ(50, 11.0), summ(50, 10.0), summ(1, 10.0, sd=None)) is None


@pytest.mark.parametrize(
    ("mean", "expected"),
    [
        (25.0, "very_small"),  # 0.3 / 2 = 0.15
        (25.1, "small"),  # 0.4 / 2 = 0.2 exactly
        (25.7, "medium"),  # 1.0 / 2 = 0.5 exactly
        (26.3, "large"),  # 1.6 / 2 = 0.8 exactly
        (23.1, "large"),
    ],
)
def test_effect_vs_reference_uses_the_reference_sd(mean: float, expected: str) -> None:
    assert effect_vs_reference(mean, 24.7, 2.0) == expected


def test_effect_vs_reference_rounds_the_mean_half_up_first() -> None:
    # 25.05 rounds half-up to 25.1, so the distance is 0.4 (0.2 SD of 2: "small"); the
    # built-in round() would give 25.1 or 25.0 depending on binary noise.
    assert effect_vs_reference(25.05, 24.7, 2.0) == "small"
    # 24.75 rounds half-up to 24.8 (distance 0.1) and 24.45 to 24.5 (distance 0.2)
    assert effect_vs_reference(24.75, 24.7, 0.5) == "small"  # 0.1 / 0.5 = 0.2
    # 25.049999 rounds to 25.0: 0.3 / 2 = 0.15, very small.
    assert effect_vs_reference(25.049999, 24.7, 2.0) == "very_small"


def test_effect_vs_reference_none_for_missing_mean_or_sd() -> None:
    assert effect_vs_reference(None, 24.7, 2.0) is None
    assert effect_vs_reference(25.0, 24.7, 0.0) is None
    assert effect_vs_reference(25.0, 24.7, -1.0) is None


# --------------------------------------------------------------------------------------
# Rule D
# --------------------------------------------------------------------------------------


def test_rule_d_zero_and_one_to_four() -> None:
    assert share_phrase(prop(0, 600)) == "none"
    assert share_phrase(prop(0, 3)) == "none"
    for k in (1, 2, 3, 4):
        assert share_phrase(prop(k, 600)) == "fewer_than_5"
    assert share_phrase(prop(4, 4)) == "fewer_than_5"  # 100 %, still "fewer than 5"
    assert share_phrase(prop(5, 600)) == "below_20"


def test_rule_d_none_for_n_zero() -> None:
    assert share_phrase(prop(0, 0)) is None


@pytest.mark.parametrize(
    ("percent", "expected"),
    [
        (5, "below_20"),
        (19, "below_20"),
        (20, "from_20_to_29"),
        (21, "from_20_to_29"),
        (29, "from_20_to_29"),
        (30, "from_30_to_33"),
        (31, "from_30_to_33"),
        (33, "from_30_to_33"),
        (34, "from_34_to_45"),
        (35, "from_34_to_45"),
        (45, "from_34_to_45"),
        (46, "from_46_to_54"),
        (47, "from_46_to_54"),
        (54, "from_46_to_54"),
        (55, "from_55_to_64"),
        (56, "from_55_to_64"),
        (64, "from_55_to_64"),
        (65, "from_65_to_74"),
        (66, "from_65_to_74"),
        (74, "from_65_to_74"),
        (75, "from_75"),
        (76, "from_75"),
        (100, "from_75"),
    ],
)
def test_rule_d_band_edges_both_sides(percent: int, expected: str) -> None:
    assert share_phrase(prop(percent, 100)) == expected


@pytest.mark.parametrize(
    ("k", "n", "expected"),
    [
        (199, 1000, "from_20_to_29"),  # 19.9 % rounds to 20
        (195, 1000, "from_20_to_29"),  # 19.5 % rounds half-up to 20
        (194, 1000, "below_20"),  # 19.4 % rounds to 19
        (295, 1000, "from_30_to_33"),  # 29.5 -> 30
        (294, 1000, "from_20_to_29"),
        (335, 1000, "from_34_to_45"),  # 33.5 -> 34
        (334, 1000, "from_30_to_33"),
        (455, 1000, "from_46_to_54"),  # 45.5 -> 46
        (545, 1000, "from_55_to_64"),  # 54.5 -> 55
        (645, 1000, "from_65_to_74"),  # 64.5 -> 65
        (745, 1000, "from_75"),  # 74.5 -> 75
        (744, 1000, "from_65_to_74"),
    ],
)
def test_rule_d_uses_the_rounded_share(k: int, n: int, expected: str) -> None:
    assert share_phrase(prop(k, n)) == expected


def test_rule_d_rounds_half_up_not_half_even_and_without_float_noise() -> None:
    # Exact ties: 22.5 % -> 23, 62.5 % -> 63, 14.5 % -> 15 (half-up, not half-even).
    assert share_phrase(prop(45, 200)) == "from_20_to_29"  # 22.5 -> 23
    assert share_phrase(prop(125, 200)) == "from_55_to_64"  # 62.5 -> 63
    assert share_phrase(prop(29, 200)) == "below_20"  # 14.5 -> 15
    assert share_phrase(prop(39, 200)) == "from_20_to_29"  # 19.5 -> 20
    assert share_phrase(prop(59, 200)) == "from_30_to_33"  # 29.5 -> 30


def test_rule_d_keys_are_complete_and_ordered() -> None:
    assert len(rules.SHARE_PHRASE_KEYS) == 10
    seen = {share_phrase(prop(k, 100)) for k in range(0, 101)}
    assert seen == set(rules.SHARE_PHRASE_KEYS)


def test_key_constants() -> None:
    assert rules.DIRECTION_KEYS == ("higher", "similar", "lower")
    assert rules.EFFECT_KEYS == ("very_small", "small", "medium", "large")
