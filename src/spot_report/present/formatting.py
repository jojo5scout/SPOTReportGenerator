"""Number and date formatting for the report (architecture section 10).

Every number a reader sees is formatted here; Jinja filters, macros and chart labels
call these functions, and templates never round themselves (Python's ``round()`` and
Jinja's ``round`` filter round half to even, ADR 0005 section 3.12).

Conventions:

* **Rounding is half-up via ``decimal.Decimal``**: a tie is rounded away from zero
  (``0.5 -> 1``, ``2.5 -> 3``, ``-0.5 -> -1``), as the previous program did. Floats are
  converted by their shortest representation (``repr``), so a value that was computed as
  ``2.675`` rounds like the decimal number 2.675 (to 2.68), not like its binary
  approximation (2.67499...), and a share such as ``69 / 200`` is 34.5 %, which shows as
  35 %.
* Means and SDs have one decimal, shares are whole percentages, counts are integers, and
  a median is shown as a whole number or, if it falls between two scale points, with one
  decimal (the design shows whole numbers; a median of 5.5 must not turn into 6).
* The percent sign follows the number after a no-break space (``25 %``), so that no
  line ends between them. A negative sign is a hyphen-minus; a result that rounds to
  zero is shown without a sign.
* The decimal separator is configurable (default ``.``) through :class:`NumberFormat`,
  and so is the thousands separator (default a narrow no-break space, U+202F). It is
  used from five digits on: ``24 499``, but ``1570``. Where the settings come from
  (``pack.yaml``) is decided by the caller.
* Dates are German: ``2. November 2026``. The month names are an argument (they come
  from ``labels.yaml``), so no German words are hard-coded here.

All functions are pure and take plain numbers. Whether a value may be shown at all
(small numbers, hidden groups, ``<5``, ``<1 %``, a dash) is decided by
``present/privacy.py`` before they are called.
"""

from __future__ import annotations

import numbers
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

__all__ = [
    "DEFAULT_FORMAT",
    "MEAN_DIGITS",
    "NARROW_NO_BREAK_SPACE",
    "PERCENT_DIGITS",
    "SD_DIGITS",
    "THOUSANDS_SEPARATORS",
    "Number",
    "NumberFormat",
    "format_count",
    "format_date",
    "format_decimal",
    "format_mean",
    "format_median",
    "format_percent",
    "format_sd",
    "percent_value",
    "round_half_up",
    "to_decimal",
]

Number = int | float | Decimal | Fraction

MEAN_DIGITS = 1
SD_DIGITS = 1
PERCENT_DIGITS = 0

_DECIMAL_SEPARATORS = (".", ",")

#: Narrow no-break space, the default thousands separator.
NARROW_NO_BREAK_SPACE = "\u202f"
NO_BREAK_SPACE = "\u00a0"

#: The thousands separators that may be configured: narrow and ordinary no-break space,
#: apostrophe, none.
THOUSANDS_SEPARATORS = (NARROW_NO_BREAK_SPACE, NO_BREAK_SPACE, "\u2019", "")

#: A number gets thousands separators from this many digits before the decimal sign on.
_GROUPED_FROM_DIGITS = 5


@dataclass(frozen=True)
class NumberFormat:
    """Presentation settings for numbers.

    ``decimal_sep`` is ``"."`` (default, as in previous reports) or ``","``.
    ``percent_sep`` is placed between a number and ``%``: a no-break space, so that a
    line never breaks between them. ``thousands_sep`` separates groups of three digits
    of a number with at least five digits before the decimal separator; ``""`` turns
    this off.
    """

    decimal_sep: str = "."
    percent_sep: str = NO_BREAK_SPACE
    thousands_sep: str = NARROW_NO_BREAK_SPACE

    def __post_init__(self) -> None:
        if self.decimal_sep not in _DECIMAL_SEPARATORS:
            raise ValueError(
                f"decimal_sep must be one of {_DECIMAL_SEPARATORS}, "
                f"got {self.decimal_sep!r}"
            )
        if self.thousands_sep not in THOUSANDS_SEPARATORS:
            raise ValueError(
                f"thousands_sep must be one of {THOUSANDS_SEPARATORS}, "
                f"got {self.thousands_sep!r}"
            )


DEFAULT_FORMAT = NumberFormat()


# --------------------------------------------------------------------------------------
# Rounded values
# --------------------------------------------------------------------------------------


def to_decimal(value: Number) -> Decimal:
    """``value`` as an exact ``Decimal``; floats by their shortest representation.

    Raises ``ValueError`` for NaN and infinity and ``TypeError`` for ``bool`` and
    non-numbers. NumPy scalars are accepted.
    """
    if isinstance(value, bool):
        raise TypeError("a number is expected, not bool")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, Fraction):
        result = Decimal(value.numerator) / Decimal(value.denominator)
    elif isinstance(value, numbers.Integral):
        result = Decimal(int(value))
    elif isinstance(value, numbers.Real):
        result = Decimal(repr(float(value)))
    else:
        raise TypeError(f"a number is expected, got {type(value).__name__}")
    if not result.is_finite():
        raise ValueError("a finite number is expected")
    return result


def round_half_up(value: Number, digits: int = 0) -> Decimal:
    """``value`` rounded half-up (ties away from zero) to ``digits`` decimal places.

    ``digits`` may be negative (rounding to tens, ...). The result is never ``-0``.
    """
    rounded = to_decimal(value).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return rounded.copy_abs() if rounded == 0 else rounded


def percent_value(share: Number, digits: int = PERCENT_DIGITS) -> Decimal:
    """A share in [0, 1] as a rounded percentage, e.g. ``0.125 -> Decimal('13')``.

    The multiplication by 100 is exact (``Decimal``), so ``0.145`` is 14.5 and rounds
    up. Pass a ``Fraction(k, n)`` to be independent of float division altogether.
    """
    return round_half_up(to_decimal(share) * 100, digits)


# --------------------------------------------------------------------------------------
# Formatted strings
# --------------------------------------------------------------------------------------


def _with_separators(text: str, fmt: NumberFormat) -> str:
    """A plain number (``-24499.5``) with the separators of ``fmt``."""
    whole, point, decimals = text.partition(".")
    if len(whole.lstrip("-")) >= _GROUPED_FROM_DIGITS:
        whole = f"{int(whole):,}".replace(",", fmt.thousands_sep)
    return f"{whole}{fmt.decimal_sep if point else ''}{decimals}"


def format_decimal(
    value: Number, digits: int = 0, fmt: NumberFormat = DEFAULT_FORMAT
) -> str:
    """``value`` rounded half-up to ``digits`` decimals, always with ``digits`` places.

    This is the free-number formatter (``num(x, d)`` of the template); the means, SD and
    percentage helpers below are fixed-digit versions of it.
    """
    if digits < 0:
        raise ValueError("digits must not be negative")
    return _with_separators(format(round_half_up(value, digits), "f"), fmt)


def format_count(
    value: int | numbers.Integral | Decimal | float, fmt: NumberFormat = DEFAULT_FORMAT
) -> str:
    """A count as an integer: ``1570``, ``24 499``.

    Raises ``ValueError`` for a value that is not a whole number (counts are never
    rounded).
    """
    number = to_decimal(value)
    if number != number.to_integral_value():
        raise ValueError("a count must be a whole number")
    return _with_separators(str(int(number)), fmt)


def format_mean(value: Number, fmt: NumberFormat = DEFAULT_FORMAT) -> str:
    """A mean with one decimal, e.g. ``25.6``."""
    return format_decimal(value, MEAN_DIGITS, fmt)


def format_sd(value: Number, fmt: NumberFormat = DEFAULT_FORMAT) -> str:
    """A standard deviation with one decimal."""
    return format_decimal(value, SD_DIGITS, fmt)


def format_median(value: Number, fmt: NumberFormat = DEFAULT_FORMAT) -> str:
    """A median: a whole number, or one decimal if it lies between two scale points.

    Medians of the integer-valued scales of the questionnaire are whole numbers or end
    in ``.5``; showing a median of 5.5 as ``6`` would misstate the data.
    """
    number = to_decimal(value)
    digits = 0 if number == number.to_integral_value() else 1
    return format_decimal(number, digits, fmt)


def format_percent(
    share: Number, digits: int = PERCENT_DIGITS, fmt: NumberFormat = DEFAULT_FORMAT
) -> str:
    """A share in [0, 1] as a percentage, whole by default: ``0.125 -> "13 %"``.

    ``digits=1`` is for the few places that show a decimal (reference values in the
    appendix). ``<1 %`` for a share that rounds to 0 is a display rule of
    ``present/privacy.py``, not decided here.
    """
    if digits < 0:
        raise ValueError("digits must not be negative")
    text = _with_separators(format(percent_value(share, digits), "f"), fmt)
    return f"{text}{fmt.percent_sep}%"


def format_date(value: date | datetime | str, month_names: Sequence[str]) -> str:
    """A date as ``2. November 2026`` (day without leading zero, month name, year).

    ``value`` is a date or an ISO string (``2026-11-02``). ``month_names`` has the
    twelve month names from January to December; the caller takes them from
    ``labels.yaml``.
    """
    if len(month_names) != 12:
        raise ValueError("month_names must contain exactly 12 names")
    if isinstance(value, str):
        value = date.fromisoformat(value)
    return f"{value.day}. {month_names[value.month - 1]} {value.year}"
