"""Text helpers of the report macros: words, sentences and ranked lists (ADR 0005 A.4).

Every word comes from ``labels.yaml`` (sections in ``macro_context``); this module only
chooses and assembles. Lists and sentences follow ADR 0006: an entry that a text names
needs at least 5 respondents or mentions, a count of 1 to 4 is never written as a
number, and a group below the minimum group size is shown as a dash.

Levels (``levels``) are passed as the mapping ``labels.LEVELS`` (code -> label), or as
pairs, or as objects with ``code`` and ``label``. The metric of a level is
``<id>.<code in lowercase>``, of a level and gender ``<id>.<code>_<w|m>``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from fractions import Fraction

from spot_report.metrics.types import Proportion, Summary
from spot_report.present import privacy
from spot_report.present.formatting import (
    format_count,
    format_date,
    format_mean,
    to_decimal,
)
from spot_report.present.macro_compare import FEMALE_SUFFIX, MALE_SUFFIX
from spot_report.present.macro_context import (
    DASH,
    MacroContext,
    MacroError,
    MissingContextError,
    MissingLabelError,
    fill,
    label_text,
    metric_of,
)
from spot_report.present.macro_values import (
    FEWER_THAN_5,
    count_text,
    decide,
    share_text,
    tally,
)

__all__ = [
    "OTHER_OPTION",
    "date_text",
    "diagnosis_codes_sorted",
    "help_label",
    "join_de",
    "level_gender_note",
    "level_pairs",
    "level_subgroups",
    "levels_all_ge5",
    "range_text",
    "sentence_count",
    "sentence_nobody",
    "top_categories",
    "top_diagnoses",
    "top_source",
    "zahlwort",
]

#: The option code of "other" in the diagnosis question (listed last, not ranked).
OTHER_OPTION = "other"

_TYPE_METRIC = "diagnoses.type"
_SOURCE_METRIC = "help.source"
_ZAHLWORT_MAX = 12


# --------------------------------------------------------------------------------------
# Words
# --------------------------------------------------------------------------------------


def zahlwort(mc: MacroContext, value: int) -> str:
    """The number 1 to 12 as a word; any other whole number as digits."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise MacroError("zahlwort needs a whole number")
    if 1 <= value <= _ZAHLWORT_MAX:
        return label_text(mc, "NUMBER_WORDS", str(value))
    return format_count(value, mc.number_format)


def _join(items: Sequence[str], last: str) -> str:
    """``A, B and C``; ``A and B``; ``A``; empty for no item."""
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} {last} {items[-1]}"


def join_de(mc: MacroContext, items: Iterable[str], last: str | None = None) -> str:
    """Join items as ``A, B and C``; the last word is ``JOIN.and`` of the pack."""
    return _join(
        [str(item) for item in items],
        last if last is not None else label_text(mc, "JOIN", "and"),
    )


def date_text(mc: MacroContext, value: date | datetime | str) -> str:
    """A date as day, month name and year (month names: ``MONTHS``)."""
    months = section_list(mc, "MONTHS")
    return format_date(value, months)


def section_list(mc: MacroContext, name: str) -> list[str]:
    """A label entry that is a list of texts (``MONTHS``)."""
    try:
        value = mc.labels.other[name]
    except KeyError:
        raise MissingLabelError(f"labels.yaml has no section {name!r}") from None
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise MissingLabelError(f"labels.yaml {name!r} must be a list of texts")
    return list(value)


# --------------------------------------------------------------------------------------
# Small-number sentences
# --------------------------------------------------------------------------------------


def _small_sentence(
    mc: MacroContext, kind: str, metric_id: str, cat: str | None
) -> str:
    t = tally(mc, metric_id, cat)
    decision = decide(mc, t.k, t.n, t.base, note=False)
    if decision is None:
        return DASH
    if decision.is_small:
        return label_text(mc, "SENTENCES", kind, "fewer_than_5")
    if decision.count == 0:
        return label_text(mc, "SENTENCES", kind, "zero")
    return fill(
        label_text(mc, "SENTENCES", kind, "number"), count=count_text(mc, decision)
    )


def sentence_count(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """The sentence "that are N respondents", a word form for 1 to 4 or for none."""
    return _small_sentence(mc, "count", metric_id, cat)


def sentence_nobody(mc: MacroContext, metric_id: str, cat: str | None = None) -> str:
    """The sentence about those who asked for help and turned to nobody.

    Empty for zero if the pack's ``zero`` text is empty (no sentence).
    """
    return _small_sentence(mc, "nobody", metric_id, cat)


# --------------------------------------------------------------------------------------
# Levels
# --------------------------------------------------------------------------------------


def level_pairs(levels: object) -> list[tuple[str, str]]:
    """``(code, label)`` pairs from a mapping, pairs or objects with code and label."""
    if isinstance(levels, Mapping):
        return [(str(code), str(label)) for code, label in levels.items()]
    result = []
    for item in levels:  # type: ignore[attr-defined]
        if isinstance(item, tuple | list) and len(item) == 2:
            code, label = item
        elif isinstance(item, Mapping):
            code, label = item["code"], item["label"]
        else:
            code, label = item.code, item.label
        result.append((str(code), str(label)))
    return result


def level_subgroups(levels: object) -> list[tuple[str, str]]:
    """``[(".gym1", "Gym1"), ...]``: the id suffix and the label of each level."""
    return [(f".{code.lower()}", label) for code, label in level_pairs(levels)]


class _Entry:
    """A level (or level and gender) that a text may name."""

    __slots__ = ("k", "label", "n", "text", "value")

    def __init__(
        self, label: str, k: int, n: int, value: Fraction | Decimal, text: str
    ) -> None:
        self.label = label
        self.k = k
        self.n = n
        self.value = value
        self.text = text


def _share_entries(
    mc: MacroContext, ids: Iterable[tuple[str, str]]
) -> list[_Entry | None]:
    """Per ``(label, metric id)``: an entry if the share may be named, else ``None``."""
    entries: list[_Entry | None] = []
    for label, metric_id in ids:
        p = metric_of(mc, metric_id, Proportion)
        decision = decide(mc, p.k, p.n, p.n, note=False)
        if decision is None or decision.is_small or decision.count == 0:
            entries.append(None)
            continue
        entries.append(
            _Entry(label, p.k, p.n, Fraction(p.k, p.n), share_text(mc, decision, p.n))
        )
    return entries


def levels_all_ge5(mc: MacroContext, metric_id: str, levels: object) -> bool:
    """Whether every level has at least 5 respondents in the group."""
    pairs = [
        (label, f"{metric_id}.{code.lower()}") for code, label in level_pairs(levels)
    ]
    return bool(pairs) and all(entry is not None for entry in _share_entries(mc, pairs))


def range_text(
    mc: MacroContext, metric_id: str, levels: object, kind: str = "share"
) -> str:
    """The lowest and highest level value: ``20 % (Gym2) to 31 % (Gym4)``.

    ``kind`` is ``"share"`` (proportions; levels with fewer than 5 respondents are not
    named) or ``"mean"`` (summaries; levels below the minimum group size are left
    out). One level left gives the ``single`` text, none gives an empty text.
    """
    pairs = [
        (label, f"{metric_id}.{code.lower()}") for code, label in level_pairs(levels)
    ]
    if kind == "share":
        found = [entry for entry in _share_entries(mc, pairs) if entry is not None]
    elif kind == "mean":
        found = []
        for label, level_id in pairs:
            s = metric_of(mc, level_id, Summary)
            if mc.privacy.group_shown(s.n) and s.mean is not None:
                text = format_mean(s.mean, mc.number_format)
                found.append(_Entry(label, 0, s.n, to_decimal(s.mean), text))
    else:
        raise MacroError(f"range_text: kind must be 'share' or 'mean', not {kind!r}")
    if not found:
        return ""
    low = min(found, key=lambda entry: entry.value)
    high = max(found, key=lambda entry: entry.value)
    if low is high and len(found) > 1:  # all equal: name the first and the last level
        low, high = found[0], found[-1]
    if low is high:
        return fill(
            label_text(mc, "RANGE_TEXT", "single"), value=low.text, level=low.label
        )
    return fill(
        label_text(mc, "RANGE_TEXT", "range"),
        min=low.text,
        min_level=low.label,
        max=high.text,
        max_level=high.label,
    )


def level_gender_note(mc: MacroContext, metric_id: str, levels: object) -> str:
    """One sentence per gender (girls, boys) on how the levels reach 5 respondents."""
    pairs = level_pairs(levels)
    sentences = []
    for gender in (FEMALE_SUFFIX, MALE_SUFFIX):
        ids = [(label, f"{metric_id}.{code.lower()}_{gender}") for code, label in pairs]
        found = [entry for entry in _share_entries(mc, ids) if entry is not None]
        name = label_text(mc, "LEVEL_NOTES", "genders", gender)
        if not found:
            sentences.append(fill(label_text(mc, "LEVEL_NOTES", "none"), gender=name))
            continue
        low = min(found, key=lambda entry: entry.value)
        high = max(found, key=lambda entry: entry.value)
        if len(found) == len(pairs):
            template, extra = "all", {"min": low.text, "max": high.text}
        elif len(found) == 1:
            only = found[0]
            template = "one"
            extra = {
                "level": only.label,
                "count": format_count(only.k, mc.number_format),
                "n": format_count(only.n, mc.number_format),
                "share": only.text,
            }
        else:
            template = "several"
            extra = {
                "levels": join_de(mc, [entry.label for entry in found]),
                "min": low.text,
                "max": high.text,
            }
        sentences.append(
            fill(label_text(mc, "LEVEL_NOTES", template), gender=name, **extra)
        )
    return " ".join(sentences)


# --------------------------------------------------------------------------------------
# Ranked lists (only entries with at least 5)
# --------------------------------------------------------------------------------------


def top_source(mc: MacroContext, group: str, base: str) -> str:
    """The most frequent single source of a help group, e.g. ``label (43; 25 %)``.

    ``group`` is the key of a ``help_groups`` entry, ``base`` the id suffix
    (``seekers``). A tie goes to the first option of the group. Where no source has
    5 respondents the pack's ``TOP_LISTS.sources.fewer_than_5`` text is returned.
    """
    help_group = next((g for g in mc.labels.help_groups if g.key == group), None)
    if help_group is None:
        raise MacroError(f"labels.yaml help_groups has no group {group!r}")
    counts: dict[str, Proportion] = {}
    for option in help_group.options:
        counts[option] = metric_of(
            mc, f"{_SOURCE_METRIC}.{option.lower()}.{base}", Proportion
        )
    if not all(mc.privacy.group_shown(p.n) for p in counts.values()):
        return DASH
    ranked = privacy.ranked_list_entries((code, p.k) for code, p in counts.items())
    if not ranked:
        return label_text(mc, "TOP_LISTS", "sources", "fewer_than_5")
    code, k = max(ranked, key=lambda entry: entry[1])
    p = counts[code]
    decision = decide(mc, k, p.n, p.n, note=False)
    if decision is None:
        return DASH
    try:
        wording = mc.labels.help_dative[code]
    except KeyError:
        raise MacroError(f"labels.yaml HELP_DATIVE has no code {code!r}") from None
    return fill(
        label_text(mc, "TOP_LISTS", "sources", "entry"),
        label=wording,
        count=count_text(mc, decision),
        share=share_text(mc, decision, p.n),
    )


def _ranked_text(
    mc: MacroContext, kind: str, entries: Sequence[tuple[str, int]], limit: int
) -> str:
    """Join ``(label, count)`` entries of a ranked list with the pack's wording."""
    top = sorted(entries, key=lambda entry: -entry[1])[:limit]
    if not top:
        return label_text(mc, "TOP_LISTS", kind, "none")
    items = []
    for index, (label, count) in enumerate(top):
        which = "entry_first" if index == 0 else "entry"
        items.append(
            fill(
                label_text(mc, "TOP_LISTS", kind, which),
                label=label,
                count=format_count(count, mc.number_format),
            )
        )
    return _join(items, label_text(mc, "TOP_LISTS", kind, "last_sep"))


def _diagnosis_proportions(mc: MacroContext) -> dict[str, Proportion]:
    return {
        code: metric_of(mc, f"{_TYPE_METRIC}.{code.lower()}", Proportion)
        for code in mc.labels.diagq1
    }


def top_diagnoses(mc: MacroContext, limit: int) -> str:
    """The ``limit`` most reported diagnoses with at least 5 persons; not "other"."""
    found = _diagnosis_proportions(mc)
    if not all(mc.privacy.group_shown(p.n) for p in found.values()):
        return DASH
    ranked = privacy.ranked_list_entries(
        (code, p.k) for code, p in found.items() if code.lower() != OTHER_OPTION
    )
    return _ranked_text(
        mc, "diagnoses", [(mc.labels.diagq1[code], k) for code, k in ranked], limit
    )


def diagnosis_codes_sorted(mc: MacroContext) -> list[str]:
    """The diagnosis codes as a ranked table shows them (``privacy.ranked_order``).

    From 5 persons on by number, then the others in the order of ``DIAGQ1`` in
    ``labels.yaml`` (the order of the questionnaire); "other" always last.
    """
    found = _diagnosis_proportions(mc)
    others = [code for code in found if code.lower() == OTHER_OPTION]
    return list(
        privacy.ranked_order(((code, p.k) for code, p in found.items()), last=others)
    )


def _category_fields(mc: MacroContext, category: object) -> tuple[str, int]:
    """Label and mentions of a wish category (object or mapping).

    The mentions are a whole number, or its text as the render context passes it. The
    text ``<5`` counts as 0 here: the caller names only categories with at least 5.
    """
    if isinstance(category, Mapping):
        get = category.get
    else:

        def get(name: str, default: object = None) -> object:
            return getattr(category, name, default)

    mentions = get("mentions")
    if mentions == FEWER_THAN_5:
        mentions = 0
    if isinstance(mentions, str):
        digits = mentions.replace(mc.number_format.thousands_sep, "")
        mentions = int(digits) if digits.isdigit() else mentions
    if isinstance(mentions, bool) or not isinstance(mentions, int):
        raise MacroError("a wish category needs a whole number of mentions")
    label = get("label")
    if label is None:
        key = get("key")
        try:
            label = mc.labels.wish_categories[str(key)].label
        except KeyError:
            raise MacroError(f"labels.yaml has no wish category {key!r}") from None
    return str(label), mentions


def top_categories(mc: MacroContext, categories: Iterable[object], limit: int) -> str:
    """The ``limit`` wish categories with the most mentions, at least 5 each."""
    fields = [_category_fields(mc, category) for category in categories]
    by_label = privacy.ranked_list_entries(fields)
    return _ranked_text(mc, "categories", list(by_label), limit)


# --------------------------------------------------------------------------------------
# Help source labels
# --------------------------------------------------------------------------------------


def _school_field(mc: MacroContext, name: str) -> str:
    school = mc.school
    if school is None:
        raise MissingContextError("the render context has no 'school'")
    value = (
        school.get(name) if isinstance(school, Mapping) else getattr(school, name, None)
    )
    if not isinstance(value, str):
        raise MissingContextError(f"school has no text {name!r}")
    return value


def help_label(mc: MacroContext, code: str) -> str:
    """The label of a help source option (``HELP_LABELS``).

    A label may name the school's own services with ``{school_psychology}`` or
    ``{school_social_work}``; they are filled from ``school``.
    """
    text = label_text(mc, "HELP_LABELS", code)
    values = {
        name: _school_field(mc, name)
        for name in ("school_psychology", "school_social_work")
        if "{" + name + "}" in text
    }
    return fill(text, **values)
