"""Comparison rules A to D of ADR 0005 section 2.3 (architecture section 10).

The rules decide which *sentence variant* a report uses. They do not decide whether a
value may be shown: that is ``present/privacy.py``, and the two must not be mixed.
Nothing here is a privacy rule.

All functions are pure. They take metrics (:class:`Proportion`, :class:`Summary`) or
plain numbers and return **keys**, never wording. The wording of every key lives in
``labels.yaml`` of the content pack; the template macros look it up.

====  ===========================  ==============================================
Rule  Function                     Result keys
====  ===========================  ==============================================
A     :func:`cmp_share`            ``higher`` / ``similar`` / ``lower`` / ``None``
B     :func:`cmp_mean`             ``higher`` / ``similar`` / ``lower`` / ``None``
C     :func:`effect`,              ``very_small`` / ``small`` / ``medium`` /
      :func:`effect_value`         ``large`` / ``None``
D     :func:`share_phrase`         ``none`` / ``fewer_than_5`` / ``below_20`` /
                                   ``from_20_to_29`` / ``from_30_to_33`` /
                                   ``from_34_to_45`` / ``from_46_to_54`` /
                                   ``from_55_to_64`` / ``from_65_to_74`` /
                                   ``from_75`` / ``None``
====  ===========================  ==============================================

``None`` means "no sentence": a compared group has fewer than
:attr:`ComparisonRules.min_compare_n` respondents (rules A and B), a needed number is
missing (``n == 0``, SD undefined or zero), or rule D has no respondents to describe.

Conventions:

* A threshold is a *lower* bound of the next band: a difference of exactly 5 percentage
  points is **not** "similar", a standardised difference of exactly 0.2 SD is **not**
  "similar" and is "small", and so on. Rule D bands include their lower edge (a rounded
  share of 30 % is in ``from_30_to_33``).
* Shares of rule A are compared as the report prints them: each share rounded half-up
  to a whole percent (``present/formatting.py``), so that the sentence and the printed
  numbers agree (decided by Johannes on 2026-12-07). Means of rules B and C are
  compared exactly, as the metrics carry them. Standardised differences are rounded
  half-up to 9 decimals before they are compared with an edge, so that binary
  floating-point noise (``0.7 - 0.5`` is ``0.19999999999999996``) cannot move a value
  across a band edge.
* Rule D uses the *rounded* whole-percent share (half-up, ``present/formatting.py``).
* Rounded means feed comparisons with reference values (ADR 0005 section 3.12); use
  :func:`effect_vs_reference`, which rounds half-up and never with ``round()``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from spot_report.metrics.types import Proportion, Summary
from spot_report.present.formatting import (
    MEAN_DIGITS,
    Number,
    percent_value,
    round_half_up,
    to_decimal,
)

__all__ = [
    "DIRECTION_KEYS",
    "EFFECT_KEYS",
    "RULES",
    "SHARE_PHRASE_KEYS",
    "ComparisonRules",
    "cmp_mean",
    "cmp_share",
    "effect",
    "effect_value",
    "effect_vs_reference",
    "share_phrase",
]

#: Result keys of rules A and B.
DIRECTION_KEYS: tuple[str, str, str] = ("higher", "similar", "lower")

#: Result keys of rule C, from the smallest to the largest band.
EFFECT_KEYS: tuple[str, str, str, str] = ("very_small", "small", "medium", "large")

#: Result keys of rule D, from "nobody" to the highest band. They are technical keys and
#: match the keys of ``labels.yaml`` in the content pack.
SHARE_PHRASE_KEYS: tuple[str, ...] = (
    "none",
    "fewer_than_5",
    "below_20",
    "from_20_to_29",
    "from_30_to_33",
    "from_34_to_45",
    "from_46_to_54",
    "from_55_to_64",
    "from_65_to_74",
    "from_75",
)

# Digits of the standardised difference that are kept before comparing with an edge.
_STANDARDISED_DIGITS = 9

# Counts of 1 to 4 have a key of their own in rule D (they are shown as "<5", ADR 0006).
_FEWER_THAN_MIN_COUNT = 5


@dataclass(frozen=True)
class ComparisonRules:
    """The thresholds of ADR 0005 section 2.3, confirmed on 2026-11-27.

    Public method constants, the same for every school: not per-school configuration
    (ADR 0005 section 3.11). The names follow ``rules.*`` of the report template.
    """

    #: Both groups need at least this many respondents (rules A and B).
    min_compare_n: int = 30
    #: Rule A: a difference below this many percentage points is "similar".
    share_pp: int = 5
    #: Rule B: a difference below this many SD is "similar".
    mean_sd: Decimal = Decimal("0.2")
    #: Rule C: lower edges of the bands "small", "medium" and "large" in SD.
    effect: tuple[Decimal, Decimal, Decimal] = (
        Decimal("0.2"),
        Decimal("0.5"),
        Decimal("0.8"),
    )
    #: Rule D: lower edges (rounded whole percent) of the bands from "from_20_to_29"
    #: upwards; below the first edge the key is "below_20".
    share_phrase_edges: tuple[int, int, int, int, int, int, int] = (
        20,
        30,
        34,
        46,
        55,
        65,
        75,
    )
    #: A level whose participation rate (percent) is below this gets a caution
    #: sentence. Not applied by this module; kept with the other method constants.
    low_participation: int = 50


#: The thresholds used when a function is called without ``rules``.
RULES = ComparisonRules()


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def _direction(difference: Decimal, similar: bool) -> str:
    """``higher`` / ``similar`` / ``lower`` from the signed difference ``a - b``."""
    if similar:
        return "similar"
    return "higher" if difference > 0 else "lower"


def _standardised(difference: Number, sd: Number | None) -> Decimal | None:
    """``|difference| / sd`` to 9 decimals; ``None`` for a missing or zero SD."""
    if sd is None:
        return None
    sd_value = to_decimal(sd)
    if sd_value <= 0:
        return None
    return round_half_up(abs(to_decimal(difference)) / sd_value, _STANDARDISED_DIGITS)


def _sd_of(sd: Summary | Number | None) -> Number | None:
    """The SD of a :class:`Summary` (all respondents), or the number itself."""
    return sd.sd if isinstance(sd, Summary) else sd


def _band(standardised: Decimal, rules: ComparisonRules) -> str:
    """Rule C band of a non-negative standardised difference."""
    index = sum(standardised >= edge for edge in rules.effect)
    return EFFECT_KEYS[index]


# --------------------------------------------------------------------------------------
# Rule A and B
# --------------------------------------------------------------------------------------


def cmp_share(
    a: Proportion, b: Proportion, rules: ComparisonRules = RULES
) -> str | None:
    """Rule A: is the share of group ``a`` higher, similar or lower than that of ``b``?

    Both shares are rounded half-up to whole percentages first, as the report prints
    them; a difference of the rounded values below ``rules.share_pp`` percentage points
    is "similar" (exactly that many is not). ``None`` unless both groups have at least
    ``rules.min_compare_n`` valid answers (this also covers ``n == 0``).
    """
    if min(a.n, b.n) < max(rules.min_compare_n, 1):
        return None
    difference = percent_value(Fraction(a.k, a.n)) - percent_value(Fraction(b.k, b.n))
    return _direction(difference, abs(difference) < to_decimal(rules.share_pp))


def cmp_mean(
    a: Summary,
    b: Summary,
    sd: Summary | Number | None,
    rules: ComparisonRules = RULES,
) -> str | None:
    """Rule B: is the mean of group ``a`` higher, similar or lower than that of ``b``?

    ``sd`` is the SD of *all* respondents on the same measure: pass its
    :class:`Summary` or the number. A difference below ``rules.mean_sd`` SD is "similar"
    (exactly that is not). ``None`` unless both groups have at least
    ``rules.min_compare_n`` valid values and the SD is defined and positive.
    """
    if min(a.n, b.n) < max(rules.min_compare_n, 1):
        return None
    if a.mean is None or b.mean is None:
        return None
    difference = to_decimal(a.mean) - to_decimal(b.mean)
    standardised = _standardised(difference, _sd_of(sd))
    if standardised is None:
        return None
    return _direction(difference, standardised < rules.mean_sd)


# --------------------------------------------------------------------------------------
# Rule C
# --------------------------------------------------------------------------------------


def effect_value(value: Number | None, rules: ComparisonRules = RULES) -> str | None:
    """Rule C: size band of a standardised difference ``diff / sd``.

    The sign is ignored. Bands: below 0.2 ``very_small``, 0.2 to below 0.5 ``small``,
    0.5 to below 0.8 ``medium``, from 0.8 ``large``. ``None`` for ``None``. Use this for
    the distance to a reference value, with the SD of the reference.
    """
    if value is None:
        return None
    standardised = round_half_up(abs(to_decimal(value)), _STANDARDISED_DIGITS)
    return _band(standardised, rules)


def effect(
    a: Summary,
    b: Summary,
    sd: Summary | Number | None,
    rules: ComparisonRules = RULES,
) -> str | None:
    """Rule C: size band of the difference between the means of ``a`` and ``b``.

    ``sd`` as in :func:`cmp_mean`. ``None`` if a mean is missing (``n == 0``) or the SD
    is undefined or zero. The group-size minimum of rules A and B is not applied here:
    the template asks :func:`cmp_mean` first and prints the size only with its result.
    """
    if a.n == 0 or b.n == 0 or a.mean is None or b.mean is None:
        return None
    standardised = _standardised(to_decimal(a.mean) - to_decimal(b.mean), _sd_of(sd))
    if standardised is None:
        return None
    return _band(standardised, rules)


def effect_vs_reference(
    mean: float | None,
    reference_mean: Number,
    reference_sd: Number,
    digits: int = MEAN_DIGITS,
    rules: ComparisonRules = RULES,
) -> str | None:
    """Rule C for the distance of a school mean to a reference value.

    The school mean is rounded half-up to ``digits`` decimals first (default one, as
    shown in the report, ADR 0005 section 3.12); the SD is the reference's.
    ``None`` for a missing mean or a reference SD that is not positive.
    """
    if mean is None:
        return None
    standardised = _standardised(
        round_half_up(mean, digits) - to_decimal(reference_mean), reference_sd
    )
    if standardised is None:
        return None
    return _band(standardised, rules)


# --------------------------------------------------------------------------------------
# Rule D
# --------------------------------------------------------------------------------------


def share_phrase(p: Proportion, rules: ComparisonRules = RULES) -> str | None:
    """Rule D: the band key of one share, for "the share in words".

    ``none`` for ``k == 0``, ``fewer_than_5`` for ``k`` of 1 to 4 (whatever the share),
    otherwise a band of the share rounded half-up to a whole percent, with the edges of
    ``rules.share_phrase_edges``. ``None`` for ``n == 0``.
    """
    if p.n == 0:
        return None
    if p.k == 0:
        return "none"
    if p.k < _FEWER_THAN_MIN_COUNT:
        return "fewer_than_5"
    rounded = percent_value(Fraction(p.k, p.n))
    index = sum(rounded >= edge for edge in rules.share_phrase_edges)
    return SHARE_PHRASE_KEYS[2 + index]
