"""Formatting: half-up rounding, separators, percentages, counts and dates."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pytest

from spot_report.present.formatting import (
    DEFAULT_FORMAT,
    NumberFormat,
    format_count,
    format_date,
    format_decimal,
    format_mean,
    format_median,
    format_percent,
    format_sd,
    percent_value,
    round_half_up,
    to_decimal,
)

COMMA = NumberFormat(decimal_sep=",")

# Neutral month names; the real ones come from labels.yaml.
MONTHS = [f"M{i}" for i in range(1, 13)]


@pytest.mark.parametrize(
    ("value", "digits", "expected"),
    [
        (0.5, 0, "1"),
        (1.5, 0, "2"),
        (2.5, 0, "3"),  # round() would give 2
        (-0.5, 0, "-1"),  # ties away from zero
        (-2.5, 0, "-3"),
        (0.4, 0, "0"),
        (0.05, 1, "0.1"),
        (0.15, 1, "0.2"),  # float 0.15 is 0.1499999...
        (0.25, 1, "0.3"),
        (-0.05, 1, "-0.1"),
        (2.675, 2, "2.68"),  # float artefact: binary value is 2.67499...
        (1.005, 2, "1.01"),
        (0.125, 2, "0.13"),
        (25, 1, "25.0"),
        (1234, -2, "1.2E+3"),
        (Decimal("0.5"), 0, "1"),
        (Fraction(1, 8), 2, "0.13"),
        (np.float64(0.5), 0, "1"),
        (np.int64(7), 0, "7"),
    ],
)
def test_round_half_up(value: object, digits: int, expected: str) -> None:
    result = round_half_up(value, digits)  # type: ignore[arg-type]
    assert isinstance(result, Decimal)
    assert str(result) == expected


def test_round_half_up_never_returns_negative_zero() -> None:
    assert str(round_half_up(-0.04, 1)) == "0.0"
    assert str(round_half_up(-0.4, 0)) == "0"


def test_round_half_up_differs_from_builtin_round() -> None:
    assert round(2.5) == 2
    assert round_half_up(2.5) == 3


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), Decimal("NaN")])
def test_non_finite_values_are_rejected(bad: object) -> None:
    with pytest.raises(ValueError, match="finite"):
        to_decimal(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [True, "5", None, [1]])
def test_non_numbers_are_rejected(bad: object) -> None:
    with pytest.raises(TypeError):
        to_decimal(bad)  # type: ignore[arg-type]


def test_to_decimal_uses_shortest_float_representation() -> None:
    assert to_decimal(0.1) == Decimal("0.1")
    assert to_decimal(2.675) == Decimal("2.675")


@pytest.mark.parametrize(
    ("share", "digits", "expected"),
    [
        (0.125, 0, "13"),
        (0.145, 0, "15"),
        (0.124, 0, "12"),
        (0.005, 0, "1"),
        (0.0049, 0, "0"),
        (0.29, 0, "29"),  # 0.29 * 100 in float is 28.999999999999996
        (0.575, 0, "58"),  # 0.575 * 100 in float is 57.49999999999999
        (1, 0, "100"),
        (0, 0, "0"),
        (0.2545, 1, "25.5"),
        (Fraction(69, 200), 0, "35"),
        (69 / 200, 0, "35"),
    ],
)
def test_percent_value(share: object, digits: int, expected: str) -> None:
    assert str(percent_value(share, digits)) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("share", "expected"),
    [
        (0.125, "13\u00a0%"),
        (0.25, "25\u00a0%"),
        (0.0, "0\u00a0%"),
        (1.0, "100\u00a0%"),
        (0.0049, "0\u00a0%"),  # "<1 %" is a privacy rule, not decided here
        (0.5, "50\u00a0%"),
    ],
)
def test_format_percent(share: float, expected: str) -> None:
    assert format_percent(share) == expected


def test_format_percent_with_decimal_and_separator() -> None:
    assert format_percent(0.2545, 1) == "25.5\u00a0%"
    assert format_percent(0.2545, 1, COMMA) == "25,5\u00a0%"
    assert format_percent(0.125, fmt=COMMA) == "13\u00a0%"


def test_percent_separator_is_configurable() -> None:
    assert format_percent(0.25, fmt=NumberFormat(percent_sep="")) == "25%"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (25.55, "25.6"),
        (25.549, "25.5"),
        (0.05, "0.1"),
        (3, "3.0"),
        (-0.04, "0.0"),
        (-1.25, "-1.3"),
        (24.95, "25.0"),
    ],
)
def test_format_mean_and_sd_have_one_decimal(value: float, expected: str) -> None:
    assert format_mean(value) == expected
    assert format_sd(value) == expected


def test_decimal_separator_comma() -> None:
    assert format_mean(25.55, COMMA) == "25,6"
    assert format_sd(2.25, COMMA) == "2,3"
    assert format_decimal(1234.5, 2, COMMA) == "1234,50"
    assert format_decimal(-0.5, 1, COMMA) == "-0,5"
    assert format_decimal(7, 0, COMMA) == "7"


def test_default_separator_is_a_point() -> None:
    assert DEFAULT_FORMAT.decimal_sep == "."
    assert format_decimal(1.5, 2) == "1.50"


def test_format_decimal_rejects_negative_digits() -> None:
    with pytest.raises(ValueError, match="digits"):
        format_decimal(1.5, -1)
    with pytest.raises(ValueError, match="digits"):
        format_percent(0.5, -1)


def test_number_format_rejects_unknown_separator() -> None:
    with pytest.raises(ValueError, match="decimal_sep"):
        NumberFormat(decimal_sep=";")


def test_number_format_is_frozen() -> None:
    with pytest.raises(AttributeError):
        DEFAULT_FORMAT.decimal_sep = ","  # type: ignore[misc]


@pytest.mark.parametrize(
    ("value", "expected"),
    [(5, "5"), (5.0, "5"), (0, "0"), (148, "148"), (np.int64(1234), "1234")],
)
def test_format_count(value: object, expected: str) -> None:
    assert format_count(value) == expected  # type: ignore[arg-type]


def test_format_count_rejects_fractions() -> None:
    with pytest.raises(ValueError, match="whole number"):
        format_count(4.5)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(6, "6"), (6.0, "6"), (5.5, "5.5"), (5.25, "5.3"), (0, "0")],
)
def test_format_median(value: float, expected: str) -> None:
    assert format_median(value) == expected
    assert format_median(value, COMMA) == expected.replace(".", ",")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (date(2026, 11, 2), "2. M11 2026"),
        (date(2026, 11, 13), "13. M11 2026"),
        (date(2026, 1, 1), "1. M1 2026"),
        (date(2027, 12, 31), "31. M12 2027"),
        (datetime(2026, 5, 15, 13, 30), "15. M5 2026"),
        ("2026-05-15", "15. M5 2026"),
    ],
)
def test_format_date(value: object, expected: str) -> None:
    assert format_date(value, MONTHS) == expected  # type: ignore[arg-type]


def test_format_date_uses_the_given_month_names() -> None:
    names = ["Januar", "Februar", "Maerz", *MONTHS[3:]]
    assert format_date(date(2026, 3, 9), names) == "9. Maerz 2026"


def test_format_date_needs_twelve_month_names() -> None:
    with pytest.raises(ValueError, match="12"):
        format_date(date(2026, 1, 1), MONTHS[:11])


def test_format_date_rejects_malformed_strings() -> None:
    with pytest.raises(ValueError, match="Invalid isoformat"):
        format_date("02.11.2026", MONTHS)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (999, "999"),
        (1570, "1570"),
        (9999, "9999"),
        (10000, "10\u202f000"),
        (24499, "24\u202f499"),
        (1234567, "1\u202f234\u202f567"),
        (-24499, "-24\u202f499"),
    ],
)
def test_thousands_separator_from_five_digits_on(value: int, expected: str) -> None:
    assert format_count(value) == expected
    assert format_decimal(value) == expected


def test_thousands_separator_with_decimals_and_settings() -> None:
    assert format_decimal(24499.55, 1) == "24\u202f499.6"
    apostrophe = NumberFormat(decimal_sep=",", thousands_sep="\u2019")
    assert format_decimal(24499.55, 1, apostrophe) == "24\u2019499,6"
    assert format_count(24499, NumberFormat(thousands_sep="")) == "24499"
    with pytest.raises(ValueError, match="thousands_sep"):
        NumberFormat(thousands_sep=",")
