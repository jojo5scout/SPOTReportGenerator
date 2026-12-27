"""Shared helpers of the macro tests: placeholder labels and hand-made metric sets.

The labels are English placeholders (no report text); the metrics are constructed by
hand, never computed from data.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from spot_report.contentpack.labels import (
    HelpGroup,
    Labels,
    SbiItem,
    StigItem,
    WishCategoryLabel,
)
from spot_report.contentpack.references import BibliographyEntry, References
from spot_report.metrics.types import (
    Count,
    Distribution,
    Metric,
    MetricSet,
    Proportion,
    Summary,
)
from spot_report.present.formatting import DEFAULT_FORMAT
from spot_report.present.macro_context import MacroContext
from spot_report.present.privacy import PrivacyConfig
from spot_report.present.rules import RULES, SHARE_PHRASE_KEYS

_WORDS = (
    "one", "two", "three", "four", "five", "six",
    "seven", "eight", "nine", "ten", "eleven", "twelve",
)  # fmt: skip

LEVELS = {"Gym1": "L1", "Gym2": "L2", "Gym3": "L3", "Gym4": "L4"}


def prop(k: int, n: int) -> Proportion:
    return Proportion(k=k, n=n)


def summ(n: int, mean: float | None, sd: float | None = 2.0) -> Summary:
    """A hand-made summary; every other statistic equals the mean."""
    if n == 0 or mean is None:
        return Summary(n=n, n_missing=0, mean=None, sd=None, median=None, q1=None,
                       q3=None, min=None, max=None)  # fmt: skip
    return Summary(n=n, n_missing=0, mean=mean, sd=sd, median=mean, q1=mean, q3=mean,
                   min=mean, max=mean)  # fmt: skip


def dist(**counts: int) -> Distribution:
    return Distribution(categories=tuple(counts), counts=tuple(counts.values()))


def labels_other() -> dict[str, Any]:
    """The label sections that are not in the loader's schema (placeholders)."""
    return {
        "NUMBER_WORDS": {
            str(i): word
            for i, word in enumerate(
                _WORDS,
                start=1,
            )
        },
        "MONTHS": [f"month{i}" for i in range(1, 13)],
        "JOIN": {"and": "and"},
        "SMALL_NUMBERS": {"fewer_than_5": "fewer than five", "nobody": "nobody"},
        "SENTENCES": {
            "hidden_group": "This group has fewer than {min_group_size} pupils.",
            "count": {
                "number": "That is {count} pupils.",
                "fewer_than_5": "That is fewer than five pupils.",
                "zero": "Nobody.",
            },
            "nobody": {
                "number": "{count} turned to nobody.",
                "fewer_than_5": "Fewer than five turned to nobody.",
                "zero": "",
            },
        },
        "COMPARISON": {
            "versus": "versus",
            "words": {"effect": {"very_small": "tiny", "large": "big"}},
        },
        "CROSSTAB": {
            "level": "Level",
            "w": "Girls",
            "m": "Boys",
            "d": "Diverse",
            "total": "Total",
            "all_levels": "All levels",
        },
        "FOOTNOTES": {"lt5": "Values below 5 are shown as <5."},
        "NUMBERING": {"figure": "Figure"},
        "RANGE_TEXT": {
            "range": "{min} ({min_level}) to {max} ({max_level})",
            "single": "{value} ({level})",
        },
        "LEVEL_NOTES": {
            "genders": {"w": "girls", "m": "boys"},
            "all": "{gender}: every level between {min} and {max}.",
            "one": "{gender}: only {level} ({count} of {n}, {share}).",
            "several": "{gender}: {levels} between {min} and {max}.",
            "none": "{gender}: no level.",
        },
        "TOP_LISTS": {
            "sources": {
                "entry": "{label} ({count}; {share})",
                "fewer_than_5": "no top",
            },
            "diagnoses": {
                "entry_first": "{label} ({count} persons)",
                "entry": "{label} ({count})",
                "last_sep": "and",
                "none": "no diagnosis",
            },
            "categories": {
                "entry_first": "{label} ({count} mentions)",
                "entry": "{label} ({count})",
                "last_sep": "as well as",
                "none": "no category",
            },
        },
        "HELP_LABELS": {
            "SCHU": "{school_psychology}",
            "SOZI": "{school_social_work}",
            "PSYO": "Psychologist",
        },
    }


def make_labels(**override: Any) -> Labels:  # noqa: ANN401
    fields: dict[str, Any] = {
        "levels": LEVELS,
        "siphq": {"0": "a"},
        "phq9_answers": {"0": "a"},
        "diagq1": {
            "DEPR": "Depression",
            "ANGS": "Anxiety",
            "ADHS": "ADHD",
            "other": "Other",
        },
        "help_dative": {
            "FAMI": "to family",
            "FREU": "to friends",
            "SCHU": "to school psychology",
            "SOZI": "to social work",
            "PSYO": "to a psychologist",
            "BERA": "to counselling",
        },
        "fehltagq1": {"2026.2": {"FE01": "x"}},
        "sbi_items_short": (SbiItem("s", "E"),),
        "stig_items": (
            StigItem(1, "t", "x", "a", {"higher": "h", "similar": "s", "lower": "l"}),
        ),
        "help_groups": (
            HelpGroup("private", "Private", ("FAMI", "FREU")),
            HelpGroup("school", "School", ("SCHU", "SOZI")),
            HelpGroup("professional", "Professional", ("PSYO", "BERA")),
        ),
        "wish_categories": {"stress": WishCategoryLabel("Stress", "m")},
        "share_bands": {
            key: {"text": f"[{key}]", "verb": "has" if key != "none" else "have"}
            for key in SHARE_PHRASE_KEYS
        },
        "other": labels_other(),
    }
    fields.update(override)
    return Labels(**fields)


def make_references() -> References:
    return References(
        ref={"study": {"female": 25.6, "male": 13.1}},
        appendix_rows=(),
        bibliography={
            "Instruments": (BibliographyEntry("a", "Citation A"),),
            "Further": (BibliographyEntry("b", "Citation <B>"),),
            "Empty": (),
        },
    )


def make_mc(
    metrics: Mapping[str, Metric] | None = None,
    *,
    min_group_size: int = 10,
    **override: Any,  # noqa: ANN401
) -> MacroContext:
    fields: dict[str, Any] = {
        "metrics": MetricSet(dict(metrics or {})),
        "labels": make_labels(),
        "privacy": PrivacyConfig(min_group_size),
        "number_format": DEFAULT_FORMAT,
        "rules": RULES,
        "school": {
            "school_psychology": "School psychology",
            "school_social_work": "SSW",
        },
        "references": make_references(),
    }
    fields.update(override)
    return MacroContext(**fields)


def respondents(n: int = 600) -> dict[str, Metric]:
    return {"demography.respondents.count": Count(n=n)}


def crosstab_share(
    metric_id: str, cells: Mapping[str, tuple[int, int]]
) -> dict[str, Metric]:
    """Proportions by id suffix, e.g. ``{"": (150, 600), ".gym1_w": (3, 86)}``."""
    return {f"{metric_id}{suffix}": prop(k, n) for suffix, (k, n) in cells.items()}


def full_crosstab(
    metric_id: str, *, diverse: bool, small: Mapping[str, tuple[int, int]] | None = None
) -> dict[str, Metric]:
    """Share cells for every level and gender (and the totals), all of 40 of 100.

    ``small`` replaces single cells by suffix.
    """
    genders = ["w", "m", *(["d"] if diverse else [])]
    cells: dict[str, tuple[int, int]] = {"": (40, 100)}
    for gender in genders:
        cells[f".{gender}"] = (40, 100)
    for level in ("gym1", "gym2", "gym3", "gym4"):
        cells[f".{level}"] = (40, 100)
        for gender in genders:
            cells[f".{level}_{gender}"] = (40, 100)
    cells.update(small or {})
    return crosstab_share(metric_id, cells)


def gender_distribution(d: int) -> dict[str, Metric]:
    return {"demography.gender.distribution": dist(W=300, M=290, D=d)}
