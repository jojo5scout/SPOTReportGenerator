"""The level-by-gender table of the report appendix (ADR 0005 2.4, appendix A.4).

:func:`build_crosstab` decides what every cell shows and returns plain data
(:class:`Crosstab`); ``templates/macros/tables.html`` turns it into HTML. Layout: levels
in the rows and, as last row, all levels; girls and boys in the columns, a column for
"diverse" only if at least ``min_group_size`` respondents gave that gender (from 10),
and the total in the last column. Metric ids of the cells:

=============  ================================
cell           metric id
=============  ================================
level, gender  ``<id>.<level>_<gender>``
level, total   ``<id>.<level>``
all, gender    ``<id>.<gender>``
all, total     ``<id>``
=============  ================================

with the level code and the gender code in lowercase (``gym1``, ``w``). ``kind`` is
``"share"`` (proportions; cells like ``25 % (n = 600)``, ``<5 (n = 59)``) or ``"mean"``
(summaries; ``25.6 (n = 576)``). A group below the minimum group size is a dash. If a
cell shows ``<5`` the table carries the footnote (``has_lt5``). The table is complete
here, so the table state of the context starts afresh.
"""

from __future__ import annotations

from dataclasses import dataclass

from spot_report.metrics.types import Distribution, Proportion, Summary
from spot_report.present.formatting import format_mean
from spot_report.present.macro_compare import FEMALE_SUFFIX, MALE_SUFFIX
from spot_report.present.macro_context import (
    DASH,
    MacroContext,
    MacroError,
    label_text,
    metric_of,
)
from spot_report.present.macro_text import level_pairs
from spot_report.present.macro_values import (
    FEWER_THAN_5,
    decide,
    share_text,
    size_text,
)

__all__ = [
    "DIVERSE_SUFFIX",
    "GENDER_DISTRIBUTION",
    "Cell",
    "Crosstab",
    "CrosstabRow",
    "build_crosstab",
]

#: Subgroup suffix of the third gender category (``metrics/subgroups.py``).
DIVERSE_SUFFIX = "d"

#: The distribution that says how many respondents gave each gender.
GENDER_DISTRIBUTION = "demography.gender.distribution"


@dataclass(frozen=True)
class Cell:
    """One cell: ``kind`` is value, lt5 or dash; ``size`` is ``(n = 86)``."""

    kind: str
    text: str
    size: str = ""


@dataclass(frozen=True)
class CrosstabRow:
    label: str
    cells: tuple[Cell, ...]
    total: bool = False


@dataclass(frozen=True)
class Crosstab:
    headings: tuple[str, ...]
    rows: tuple[CrosstabRow, ...]
    has_lt5: bool
    footnote: str


def _diverse_column(mc: MacroContext) -> bool:
    """Whether the "diverse" column is shown: enough respondents gave that gender."""
    gender = metric_of(mc, GENDER_DISTRIBUTION, Distribution)
    for category, count in zip(gender.categories, gender.counts, strict=True):
        if category.lower() == DIVERSE_SUFFIX:
            return count >= mc.privacy.min_group_size
    return False


def _share_cell(mc: MacroContext, metric_id: str) -> Cell:
    p = metric_of(mc, metric_id, Proportion)
    decision = decide(mc, p.k, p.n, p.n, share_required=True)
    if decision is None:
        return Cell("dash", DASH)
    size = size_text(mc, p.n)
    if decision.is_small:
        return Cell("lt5", FEWER_THAN_5, size)
    return Cell("value", share_text(mc, decision, p.n), size)


def _mean_cell(mc: MacroContext, metric_id: str) -> Cell:
    s = metric_of(mc, metric_id, Summary)
    if not mc.privacy.group_shown(s.n) or s.mean is None:
        return Cell("dash", DASH)
    return Cell("value", format_mean(s.mean, mc.number_format), size_text(mc, s.n))


def build_crosstab(mc: MacroContext, metric_id: str, kind: str) -> Crosstab:
    """Decide the cells of the level-by-gender table of ``metric_id``."""
    if kind == "share":
        make = _share_cell
    elif kind == "mean":
        make = _mean_cell
    else:
        raise MacroError(f"crosstab: kind must be 'share' or 'mean', not {kind!r}")
    genders = [FEMALE_SUFFIX, MALE_SUFFIX]
    if _diverse_column(mc):
        genders.append(DIVERSE_SUFFIX)
    headings = (
        label_text(mc, "CROSSTAB", "level"),
        *(label_text(mc, "CROSSTAB", gender) for gender in genders),
        label_text(mc, "CROSSTAB", "total"),
    )
    rows = [
        CrosstabRow(
            label,
            tuple(
                make(mc, f"{metric_id}.{code.lower()}{suffix}")
                for suffix in (*(f"_{g}" for g in genders), "")
            ),
        )
        for code, label in level_pairs(mc.labels.levels)
    ]
    rows.append(
        CrosstabRow(
            label_text(mc, "CROSSTAB", "all_levels"),
            tuple(
                make(mc, f"{metric_id}{suffix}")
                for suffix in (*(f".{g}" for g in genders), "")
            ),
            total=True,
        )
    )
    has_lt5 = any(cell.kind == "lt5" for row in rows for cell in row.cells)
    mc.table.begin()  # the table prints its own footnote and is complete
    return Crosstab(
        headings=headings,
        rows=tuple(rows),
        has_lt5=has_lt5,
        footnote=label_text(mc, "FOOTNOTES", "lt5"),
    )
