"""Comparison helpers of the report macros: rules A to D by metric id (ADR 0005 2.3).

Thin wrappers around ``present/rules.py`` (R69): they look the metrics up by id and
return exactly what the rules return, **keys** (``higher``, ``similar``, ``lower``,
``very_small``, ...), or ``None`` where the rules return ``None``, meaning "leave the
sentence out". Two additions follow rule 1 of ``present/privacy.py``: ``effect`` and
``share_phrase`` also return ``None`` for a group below the minimum group size, because
a size word or a share in words for a hidden group would show something about it (rules
A and B already need 30 respondents per group; they follow rule 1 too if the
minimum group size is configured above 30).

``gender_sentence`` assembles the sentence of the template: the chosen variant, a
bracket with the two values (``(W versus M unit)``), an optional ``tail`` and the full
stop. The wording of the variants is passed in by the template (it is the pack's text);
the word between the values comes from ``labels.yaml`` (``COMPARISON.versus``). The
words of the keys (size words of rule C, ...) are looked up with ``cmp_word``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from spot_report.metrics.types import Distribution, Proportion, Summary
from spot_report.present import rules as rules_module
from spot_report.present.formatting import Number
from spot_report.present.macro_context import (
    MacroContext,
    MacroError,
    label_text,
    metric_of,
)
from spot_report.present.macro_values import mean, pct_words, tally_sum_of

__all__ = [
    "FEMALE_SUFFIX",
    "MALE_SUFFIX",
    "SharePhrase",
    "cmp_mean",
    "cmp_share",
    "cmp_share_sum",
    "cmp_word",
    "effect",
    "effect_value",
    "gender_sentence",
    "share_phrase",
]

#: Subgroup suffixes of the two genders that are compared (``metrics/subgroups.py``).
FEMALE_SUFFIX = "w"
MALE_SUFFIX = "m"

_VARIANTS = ("higher", "similar", "lower")


@dataclass(frozen=True)
class SharePhrase:
    """Rule D in words: the text of the band and the matching verb form."""

    text: str
    verb: str

    def __getitem__(self, name: str) -> str:
        if name not in ("text", "verb"):
            raise KeyError(name)
        return getattr(self, name)


def _proportion(mc: MacroContext, metric_id: str) -> Proportion:
    return metric_of(mc, metric_id, Proportion)


def _summary(mc: MacroContext, metric_id: str) -> Summary:
    return metric_of(mc, metric_id, Summary)


def _sd(mc: MacroContext, sd: str | Number | Summary | None) -> Summary | Number | None:
    """The SD of all respondents: a metric id, a number, a summary or ``None``."""
    if isinstance(sd, str):
        return _summary(mc, sd)
    return sd


def cmp_share(mc: MacroContext, id_a: str, id_b: str) -> str | None:
    """Rule A: is the share of ``id_a`` higher, similar or lower than ``id_b``?"""
    a, b = _proportion(mc, id_a), _proportion(mc, id_b)
    if not (mc.privacy.group_shown(a) and mc.privacy.group_shown(b)):
        return None  # only if min_group_size is configured above the 30 of rule A
    return rules_module.cmp_share(a, b, mc.rules)


def cmp_share_sum(
    mc: MacroContext,
    id_a: str,
    cats_a: Sequence[str],
    base_a: int | str,
    id_b: str,
    cats_b: Sequence[str],
    base_b: int | str,
) -> str | None:
    """Rule A for two summed shares with free denominators.

    ``id`` is a distribution, ``cats`` the categories to sum and ``base`` the
    denominator (a number or the ``n`` of a metric), as in ``kp_sum_of``.
    """
    a = tally_sum_of(mc, id_a, cats_a, base_a)
    b = tally_sum_of(mc, id_b, cats_b, base_b)
    if not (mc.privacy.group_shown(a) and mc.privacy.group_shown(b)):
        return None
    return rules_module.cmp_share(a, b, mc.rules)


def cmp_mean(
    mc: MacroContext, id_a: str, id_b: str, sd: str | Number | Summary | None
) -> str | None:
    """Rule B; ``sd`` is the id of the SD's metric (all respondents) or a number."""
    a, b = _summary(mc, id_a), _summary(mc, id_b)
    if not (mc.privacy.group_shown(a) and mc.privacy.group_shown(b)):
        return None  # only if min_group_size is configured above the 30 of rule B
    return rules_module.cmp_mean(a, b, _sd(mc, sd), mc.rules)


def effect(
    mc: MacroContext, id_a: str, id_b: str, sd: str | Number | Summary | None
) -> str | None:
    """Rule C for the means of two groups; ``None`` if a group is below the minimum."""
    a, b = _summary(mc, id_a), _summary(mc, id_b)
    if not (mc.privacy.group_shown(a) and mc.privacy.group_shown(b)):
        return None
    return rules_module.effect(a, b, _sd(mc, sd), mc.rules)


def effect_value(mc: MacroContext, value: Number | None) -> str | None:
    """Rule C for a standardised difference (distance to a reference value)."""
    return rules_module.effect_value(value, mc.rules)


def share_phrase(
    mc: MacroContext, metric_id: str, cat: str | None = None
) -> SharePhrase | None:
    """Rule D: the share in words as ``(text, verb)``; ``None`` where rule D has none.

    For a distribution pass the category; the share is taken of its ``n``. A group
    below the minimum group size gives ``None``.
    """
    metric = metric_of(mc, metric_id, (Proportion, Distribution))
    if isinstance(metric, Distribution):
        if cat is None or cat not in metric.categories:
            raise MacroError(f"metric {metric_id!r} needs one of its categories")
        proportion = Proportion(
            k=metric.counts[metric.categories.index(cat)], n=metric.n
        )
    else:
        if cat is not None:
            raise MacroError(f"metric {metric_id!r} has no categories; do not pass one")
        proportion = metric
    if not mc.privacy.group_shown(proportion.n):
        return None
    key = rules_module.share_phrase(proportion, mc.rules)
    if key is None:
        return None
    try:
        band = mc.labels.share_bands[key]
    except KeyError:
        raise MacroError(f"labels.yaml SHARE_BANDS has no band {key!r}") from None
    return SharePhrase(text=band["text"], verb=band["verb"])


def cmp_word(mc: MacroContext, group: str, key: str | None) -> str:
    """The word of a result key from ``COMPARISON.words.<group>.<key>``.

    ``None`` (no comparison) gives an empty text.
    """
    if key is None:
        return ""
    return label_text(mc, "COMPARISON", "words", group, key)


def gender_sentence(
    mc: MacroContext,
    metric_id: str,
    kind: str,
    higher: str,
    similar: str,
    lower: str,
    unit: str | None = None,
    tail: Mapping[str, str] | None = None,
) -> str:
    """The comparison of girls and boys: ``<variant> (W versus M[ unit])[tail].``

    ``kind`` is ``"share"`` (rule A on ``<id>.w`` and ``<id>.m``) or ``"mean"`` (rule
    B, with the SD of ``<id>`` for all respondents). The result is an empty text where
    the rules give ``None`` (a group below 30). ``tail`` maps a variant to a text
    that follows the bracket; a variant without an entry has none.
    """
    id_w = f"{metric_id}.{FEMALE_SUFFIX}"
    id_m = f"{metric_id}.{MALE_SUFFIX}"
    if kind == "share":
        key, show = cmp_share(mc, id_w, id_m), pct_words
    elif kind == "mean":
        key, show = cmp_mean(mc, id_w, id_m, metric_id), mean
    else:
        raise MacroError(
            f"gender_sentence: kind must be 'share' or 'mean', not {kind!r}"
        )
    if key is None:
        return ""
    # A key implies that both groups are shown (rule 1 is checked by the comparisons).
    shown_w, shown_m = show(mc, id_w), show(mc, id_m)
    sentence = dict(zip(_VARIANTS, (higher, similar, lower), strict=True))[key]
    versus = label_text(mc, "COMPARISON", "versus")
    suffix = f" {unit}" if unit else ""
    extra = (tail or {}).get(key, "")
    return f"{sentence} ({shown_w} {versus} {shown_m}{suffix}){extra}."
