"""The eight figures of the initial report, built from metrics (ADR 0005 A.2, §3.10).

:func:`build_figures` returns figure key -> SVG markup for the template context
(``figures``); the template prints a figure with ``figure(key, title, caption)``. Every
figure is drawn by the chart helpers of ``present/charts`` from the ``MetricSet`` of the
wave, the reference values of ``references.yaml``, the wishes file (figure 8) and the
design tokens; never from responses or features. The helpers apply rule 1 (a group
below the minimum group size is a dash, without its size) and rule 2 (``<5``) of
architecture section 9 through ``present/privacy.py``.

Words
-----
Every word of a figure (legend, row and column labels, axis titles) comes from the
section ``FIGURES`` of ``labels.yaml``; level labels come from ``LEVELS`` and wish
category labels from ``WISH_CATEGORIES``. A placeholder ``{school_psychology}`` or
``{school_social_work}`` is filled from the school configuration. Line breaks are
written as ``\\n`` in the label. A column of figure 3 is narrow: its label is wrapped to
lines of 10 characters; a longer word is broken at a soft hyphen (U+00AD), after "/" or
"-", or at a German hyphenation point. A school text may carry soft hyphens.
A missing key raises :class:`FigureError` naming the section and the key.
Schema (all keys required)::

    FIGURES:
      burdened_by_level:              # figure 1, abb_es_ohne_diagnose
        all_levels: <label>           # the category after the four levels
        series:                       # girls, boys
          w: {label: <text>, inner_label: <text>}
          m: {label: <text>, inner_label: <text>}
      help_seeking:                   # figure 2, abb_hilfesuche_diagnose
        rows:                         # in this order, top to bottom
          nonburdened: <label>
          burdened_diagnosed: <label>
          burdened_not_diagnosed: <label>
        segments:                     # answer code of HELPNEED -> legend label,
          <code>: <label>             # in drawing order from the left; every code
      help_sources:                   # figure 3, abb_quellen_blasen
        rows:
          seekers_nonburdened: <label>
          seekers_burdened: <label>
        columns:                      # HELPALL option code -> column label, in order
          <code>: <label>
        column_groups:                # help group key -> label below its columns; a
          <group key>: <label>        # column of an unlisted group gets a divider only
      stigma_means:                   # figure 4, abb_stigma_mittelwerte
        rows: [<label>, ...]          # one per STIG item position, in item order
        series: {nonburdened: <label>, burdened: <label>}
        axis: <label>
      absences:                       # figure 5, abb_fehltage_gruppe
        rows: {nonburdened: <label>, burdened: <label>}
        segments:                     # from the left; codes of FEHLTAGQ1
          - {label: <label>, codes: [<code>, ...]}
        none: <label>                 # the last segment: no absence
        bracket: <label>              # above the segments of absent respondents
      burnout:                        # figure 6, abb_burnout_gruppen
        rows: {all: <label>, nonburdened: <label>, burdened: <label>}
        panels:                       # measure: exhaustion, cynicism or total
          - {measure: <measure>, title: <label>,
             reference: {key: <ref key>, field: <ref field>, label: <label>}}
      resilience:                     # figure 7, abb_resilienz_gruppen
        rows: {all: <label>, w: <label>, m: <label>,
               nonburdened: <label>, burdened: <label>}
        axis: <label>
        references:                   # dashed lines
          - {key: <ref key>, field: <ref field>, label: <label>}
      wishes:                         # figure 8, abb_wuensche
        axis: <label>

The reference keys and fields name values of ``references.yaml``
(``ref.<key>.<field>``); the public code knows none of them.

Scale ends come from the questionnaire spec (``Scale.score_min``, ``score_max`` and the
number of items), never from constants here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import pyphen

from spot_report.contentpack.labels import Labels
from spot_report.contentpack.references import References
from spot_report.features import RES_SCALE, SBI_SCALE
from spot_report.ingest.wishes import Wishes
from spot_report.metrics.types import Distribution, Metric, Proportion, Summary
from spot_report.present.charts import (
    BarItem,
    BarSeries,
    Bracket,
    BubbleRow,
    ChartConfig,
    ColumnGroup,
    DotPanel,
    DotRow,
    DumbbellRow,
    Reference,
    Segment,
    StackedRow,
    bubble_rows,
    dot_panels,
    dumbbell,
    grouped_bars,
    horizontal_bars,
    stacked_bars_100,
)
from spot_report.present.charts.common import n_text
from spot_report.present.privacy import ranked_order
from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "FIGURE_KEYS",
    "FigureError",
    "FigureInputs",
    "build_figures",
]

SECTION = "FIGURES"

#: Figure keys of the template, in report order.
FIGURE_KEYS: tuple[str, ...] = (
    "abb_es_ohne_diagnose",
    "abb_hilfesuche_diagnose",
    "abb_quellen_blasen",
    "abb_stigma_mittelwerte",
    "abb_fehltage_gruppe",
    "abb_burnout_gruppen",
    "abb_resilienz_gruppen",
    "abb_wuensche",
)

_STIG_SCALE = "STIG"
_BURDENED_ID = "symptoms.combined.burdened"
_NOT_DIAGNOSED_ID = "symptoms.groups.burdened_not_diagnosed"
_HELP_NEED_ID = "help.need.distribution"
_HELP_SOURCE_ID = "help.source"
_STIG_ID = "stigma.stig.item"
_ABSENCE_DAYS_ID = "absences.days.distribution"
_ABSENCE_ID = "absences.absence.reported"
_SBI_ID = "burnout.sbi"
_RES_ID = "resilience.res.total"
_FEMALE, _MALE = "w", "m"
_NONBURDENED, _BURDENED = "nonburdened", "burdened"
_HELP_ROWS = ("nonburdened", "burdened_diagnosed", "burdened_not_diagnosed")
_SOURCE_ROWS = ("seekers_nonburdened", "seekers_burdened")
_SBI_MEASURES = ("exhaustion", "cynicism", "total")

# Palette names of design.toml ([chart]) per role.
_HELP_COLORS = ("help_no", "help_noans", "help_yes")
_ABSENCE_COLORS = ("absence_20", "absence_6", "absence_1")
_ABSENCE_NONE_COLOR = "absence_none"

# Longest word (characters) in a column label of figure 3 before it is broken.
_COLUMN_WIDTH = 10
_SOFT_HYPHEN = "\u00ad"
_HYPHENATOR = pyphen.Pyphen(lang="de_CH", left=3, right=3)


class FigureError(ValueError):
    """A figure cannot be built: a missing label, metric or reference (names only)."""


@dataclass(frozen=True)
class FigureInputs:
    """Everything the figures read, already loaded."""

    metrics: Mapping[str, Metric]
    labels: Labels
    references: References
    spec: QuestionnaireSpec
    config: ChartConfig
    school: Mapping[str, Any] | object | None = None
    wishes: Wishes | None = None


# --------------------------------------------------------------------------------------
# Lookups (errors name sections, keys and ids; never a value)
# --------------------------------------------------------------------------------------


def _node(labels: Labels, *path: str) -> Any:  # noqa: ANN401
    try:
        node: Any = labels.other[SECTION]
    except KeyError:
        raise FigureError(f"labels.yaml has no section {SECTION!r}") from None
    walked = SECTION
    for step in path:
        walked = f"{walked}.{step}"
        if not isinstance(node, Mapping) or step not in node:
            raise FigureError(f"labels.yaml has no {walked!r}")
        node = node[step]
    return node


def _text(labels: Labels, *path: str) -> str:
    node = _node(labels, *path)
    if not isinstance(node, str):
        raise FigureError(f"labels.yaml {'.'.join((SECTION, *path))!r} must be a text")
    return node


def _mapping(labels: Labels, *path: str) -> Mapping[str, Any]:
    node = _node(labels, *path)
    if not isinstance(node, Mapping) or not node:
        raise FigureError(
            f"labels.yaml {'.'.join((SECTION, *path))!r} must be a non-empty mapping"
        )
    return node


def _list(labels: Labels, *path: str) -> list[Any]:
    node = _node(labels, *path)
    if not isinstance(node, list) or not node:
        raise FigureError(
            f"labels.yaml {'.'.join((SECTION, *path))!r} must be a non-empty list"
        )
    return node


def _field(entry: object, name: str, where: str) -> Any:  # noqa: ANN401
    if not isinstance(entry, Mapping) or name not in entry:
        raise FigureError(f"labels.yaml {where!r} needs {name!r}")
    return entry[name]


def _metric[M: Metric](
    metrics: Mapping[str, Metric], metric_id: str, kind: type[M]
) -> M:
    try:
        metric = metrics[metric_id]
    except KeyError:
        raise FigureError(f"unknown metric id {metric_id!r}") from None
    if not isinstance(metric, kind):
        raise FigureError(f"metric {metric_id!r} is not a {kind.__name__}")
    return metric


def _school_text(school: object, name: str) -> str:
    if school is None:
        raise FigureError("a figure label needs the school configuration")
    value = (
        school.get(name) if isinstance(school, Mapping) else getattr(school, name, None)
    )
    if not isinstance(value, str):
        raise FigureError(f"school has no text {name!r}")
    return value


def _fill(text: str, school: object) -> str:
    """Fill ``{school_psychology}`` and ``{school_social_work}`` from the school."""
    for name in ("school_psychology", "school_social_work"):
        placeholder = "{" + name + "}"
        if placeholder in text:
            text = text.replace(placeholder, _school_text(school, name))
    return text


def _split_word(word: str, width: int) -> list[str]:
    """Pieces of one word, each at most ``width`` characters including its hyphen.

    Break points, in this order of preference (the last that fits within a kind): a
    soft hyphen of the label (printed as "-"); after a "/" or a hyphen between letters;
    a German hyphenation point (``pyphen``, printed as "-"). Without any the word is cut
    after ``width - 1`` characters and gets a hyphen.
    """
    pieces: list[str] = []
    while len(word.replace(_SOFT_HYPHEN, "")) > width:
        piece, word = _first_piece(word, width)
        pieces.append(piece)
    pieces.append(word.replace(_SOFT_HYPHEN, ""))
    return pieces


def _first_piece(word: str, width: int) -> tuple[str, str]:
    """The first line of a too long ``word`` and the rest (see :func:`_split_word`)."""
    soft: tuple[str, str] | None = None
    marked: tuple[str, str] | None = None
    plain = ""
    for index, char in enumerate(word):
        if char == _SOFT_HYPHEN:
            if 0 < len(plain) <= width - 1:
                soft = (plain + "-", word[index + 1 :])
            continue
        plain += char
        before = word[index - 1 : index]
        after = word[index + 1 : index + 2]
        hyphen = char == "-" and before.isalpha() and after.isalpha()
        if (char == "/" or hyphen) and 1 < len(plain) <= width:
            marked = (plain, word[index + 1 :])
    if soft is not None:
        return soft
    if marked is not None:
        return marked
    text = word.replace(_SOFT_HYPHEN, "")
    for head, tail in _HYPHENATOR.iterate(text):
        if len(head) <= width - 1:
            return head + "-", tail
    return text[: width - 1] + "-", text[width - 1 :]


def _wrap_column_label(text: str, width: int = _COLUMN_WIDTH) -> str:
    """Wrap a column label of figure 3 to lines of at most ``width`` characters.

    A column is narrow, and a filled school text (``{school_psychology}``) may be
    long. Lines are filled word by word; a word longer than ``width`` is broken with
    a hyphen, at a soft hyphen (U+00AD) if it has one, else after ``width - 1``
    characters. Line breaks written in the label are kept.
    """
    lines: list[str] = []
    for given in text.split("\n"):
        current = ""
        for word in given.split(" "):
            *broken, last = _split_word(word, width)
            for piece in broken:  # each ends with its hyphen: a line of its own end
                if current:
                    lines.append(current)
                lines.append(piece)
                current = ""
            if current and len(current) + 1 + len(last) <= width:
                current = f"{current} {last}"
            else:
                if current:
                    lines.append(current)
                current = last
        lines.append(current)
    return "\n".join(lines)


def _reference(inputs: FigureInputs, entry: object, where: str) -> Reference:
    key = str(_field(entry, "key", where))
    name = str(_field(entry, "field", where))
    label = _field(entry, "label", where)
    if not isinstance(label, str):
        raise FigureError(f"labels.yaml {where + '.label'!r} must be a text")
    values = inputs.references.ref.get(key)
    if values is None or name not in values:
        raise FigureError(f"references.yaml has no value ref.{key}.{name}")
    value = values[name]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise FigureError(f"references.yaml ref.{key}.{name} must be a number")
    return Reference(label, float(value))


def _with_n(label: str, n: int, inputs: FigureInputs) -> str:
    """A legend label with the group size, or without it for a hidden group."""
    if inputs.config.privacy.group_shown(n):
        return f"{label} ({n_text(n, inputs.config.number_format)})"
    return label


# --------------------------------------------------------------------------------------
# The figures
# --------------------------------------------------------------------------------------


def _levels(labels: Labels) -> list[tuple[str, str]]:
    return list(labels.levels.items())


def figure_burdened_by_level(inputs: FigureInputs) -> str:
    """Figure 1: elevated burden and, inside it, no diagnosis; by level and gender."""
    labels, metrics = inputs.labels, inputs.metrics
    levels = _levels(labels)
    categories = [label for _, label in levels]
    categories.append(_text(labels, "burdened_by_level", "all_levels"))
    series = []
    for gender, outer_color, inner_color in (
        (_FEMALE, "female_light", "female_dark"),
        (_MALE, "male_light", "male_dark"),
    ):
        cells = [f"{code.lower()}_{gender}" for code, _ in levels] + [gender]
        words = _mapping(labels, "burdened_by_level", "series", gender)
        series.append(
            BarSeries(
                label=str(_field(words, "label", f"{SECTION}.series.{gender}")),
                color=outer_color,
                values=[
                    _metric(metrics, f"{_BURDENED_ID}.{cell}", Proportion)
                    for cell in cells
                ],
                inner_label=str(
                    _field(words, "inner_label", f"{SECTION}.series.{gender}")
                ),
                inner_color=inner_color,
                inner_values=[
                    _metric(metrics, f"{_NOT_DIAGNOSED_ID}.{cell}", Proportion)
                    for cell in cells
                ],
            )
        )
    return grouped_bars(categories, series, config=inputs.config)


def figure_help_seeking(inputs: FigureInputs) -> str:
    """Figure 2: help sought in the last 12 months, by burden and diagnosis group."""
    labels, metrics = inputs.labels, inputs.metrics
    words = _mapping(labels, "help_seeking", "segments")
    codes = list(words)
    if len(codes) != len(_HELP_COLORS):
        raise FigureError(
            f"labels.yaml {SECTION}.help_seeking.segments needs "
            f"{len(_HELP_COLORS)} answer codes"
        )
    segments = [
        Segment(str(words[code]), color)
        for code, color in zip(codes, _HELP_COLORS, strict=True)
    ]
    rows = []
    for row in _HELP_ROWS:
        distribution = _metric(metrics, f"{_HELP_NEED_ID}.{row}", Distribution)
        if sorted(codes) != sorted(distribution.categories):
            raise FigureError(
                f"labels.yaml {SECTION}.help_seeking.segments must name the categories "
                f"of {_HELP_NEED_ID}.{row}"
            )
        rows.append(
            StackedRow.from_distribution(
                _text(labels, "help_seeking", "rows", row), distribution, codes
            )
        )
    return stacked_bars_100(rows, segments, config=inputs.config)


def figure_help_sources(inputs: FigureInputs) -> str:
    """Figure 3: bubbles of the help sources, without and with elevated burden."""
    labels, metrics = inputs.labels, inputs.metrics
    columns = _mapping(labels, "help_sources", "columns")
    codes = list(columns)
    group_of = {
        option: group.key for group in labels.help_groups for option in group.options
    }
    unknown = [code for code in codes if code not in group_of]
    if unknown:
        raise FigureError(
            f"labels.yaml {SECTION}.help_sources.columns has {len(unknown)} code(s) "
            "that are in no help group"
        )
    group_words = _mapping(labels, "help_sources", "column_groups")
    spans: list[ColumnGroup] = []
    for index, code in enumerate(codes):
        key = group_of[code]
        if spans and index > 0 and group_of[codes[index - 1]] == key:
            last = spans[-1]
            spans[-1] = ColumnGroup(last.label, last.first, index)
            continue
        spans.append(ColumnGroup(str(group_words.get(key, "")), index, index))
    rows = []
    for row, color in zip(_SOURCE_ROWS, (_NONBURDENED, _BURDENED), strict=True):
        rows.append(
            BubbleRow(
                _text(labels, "help_sources", "rows", row),
                color,
                [
                    _metric(
                        metrics, f"{_HELP_SOURCE_ID}.{code.lower()}.{row}", Proportion
                    )
                    for code in codes
                ],
            )
        )
    return bubble_rows(
        [
            _wrap_column_label(_fill(str(columns[code]), inputs.school))
            for code in codes
        ],
        rows,
        groups=spans,
        config=inputs.config,
    )


def figure_stigma_means(inputs: FigureInputs) -> str:
    """Figure 4: means of the STIG items without and with elevated burden."""
    labels, metrics = inputs.labels, inputs.metrics
    scale = inputs.spec.scale(_STIG_SCALE)
    names = _list(labels, "stigma_means", "rows")
    if len(names) != len(scale.columns):
        raise FigureError(
            f"labels.yaml {SECTION}.stigma_means.rows needs one label per item "
            f"({len(scale.columns)})"
        )
    rows = []
    for position, name in enumerate(names, start=1):
        base = f"{_STIG_ID}{position}"
        rows.append(
            DumbbellRow(
                _fill(str(name), inputs.school),
                _metric(metrics, f"{base}.{_NONBURDENED}", Summary),
                _metric(metrics, f"{base}.{_BURDENED}", Summary),
            )
        )
    first = rows[0]
    series = (
        (
            _with_n(
                _text(labels, "stigma_means", "series", _NONBURDENED),
                first.first.n,
                inputs,
            ),
            _NONBURDENED,
        ),
        (
            _with_n(
                _text(labels, "stigma_means", "series", _BURDENED),
                first.second.n,
                inputs,
            ),
            _BURDENED,
        ),
    )
    return dumbbell(
        rows,
        series=series,
        lo=scale.score_min,
        hi=scale.score_max,
        axis_label=_text(labels, "stigma_means", "axis"),
        config=inputs.config,
    )


def figure_absences(inputs: FigureInputs) -> str:
    """Figure 5: absence days by burden group, as shares of the whole group.

    The segments are the buckets of ``FEHLTAGQ1`` named in the labels (from the left),
    then the respondents without absence. Respondents who reported an absence but left
    the number of days empty cannot be placed in a bucket and are left out of the bar
    (none in clean data, architecture D12).
    """
    labels, metrics = inputs.labels, inputs.metrics
    entries = _list(labels, "absences", "segments")
    if len(entries) != len(_ABSENCE_COLORS):
        raise FigureError(
            f"labels.yaml {SECTION}.absences.segments needs "
            f"{len(_ABSENCE_COLORS)} entries"
        )
    buckets: list[tuple[str, tuple[str, ...]]] = []
    for index, entry in enumerate(entries):
        where = f"{SECTION}.absences.segments[{index}]"
        codes = _field(entry, "codes", where)
        if not isinstance(codes, list) or not codes:
            raise FigureError(f"labels.yaml {where + '.codes'!r} must be a list")
        buckets.append((str(_field(entry, "label", where)), tuple(map(str, codes))))
    segments = [
        Segment(label, color)
        for (label, _), color in zip(buckets, _ABSENCE_COLORS, strict=True)
    ]
    segments.append(Segment(_text(labels, "absences", "none"), _ABSENCE_NONE_COLOR))
    bracket = Bracket(_text(labels, "absences", "bracket"), len(buckets))
    rows = []
    for group in (_NONBURDENED, _BURDENED):
        days = _metric(metrics, f"{_ABSENCE_DAYS_ID}.{group}", Distribution)
        absent = _metric(metrics, f"{_ABSENCE_ID}.{group}", Proportion)
        by_code = dict(zip(days.categories, days.counts, strict=True))
        named = {code for _, codes in buckets for code in codes}
        if named != set(days.categories):
            raise FigureError(
                f"labels.yaml {SECTION}.absences.segments must name every category "
                f"of {_ABSENCE_DAYS_ID}.{group} once"
            )
        counts = [sum(by_code[code] for code in codes) for _, codes in buckets]
        none = absent.n - absent.k
        counts.append(none)
        rows.append(
            StackedRow(
                _text(labels, "absences", "rows", group),
                tuple(counts),
                sum(counts),
                bracket,
            )
        )
    return stacked_bars_100(rows, segments, config=inputs.config)


def _sbi_range(spec: QuestionnaireSpec, measure: str) -> tuple[int, int]:
    scale = spec.scale(SBI_SCALE)
    if measure == "total":
        items = len(scale.columns)
    else:
        try:
            items = len(scale.subscale(measure.upper()).columns)
        except KeyError:
            raise FigureError(f"the SBI scale has no subscale {measure!r}") from None
    return items * scale.score_min, items * scale.score_max


def figure_burnout(inputs: FigureInputs) -> str:
    """Figure 6: SBI means by level and burden group, a reference line per panel."""
    labels, metrics = inputs.labels, inputs.metrics
    levels = _levels(labels)
    suffixes = ["", *(f".{code.lower()}" for code, _ in levels)]
    suffixes += [f".{_NONBURDENED}", f".{_BURDENED}"]
    rows = [DotRow(_text(labels, "burnout", "rows", "all"), _NONBURDENED, True)]
    rows += [
        DotRow(label, _NONBURDENED, index == len(levels) - 1)
        for index, (_, label) in enumerate(levels)
    ]
    rows.append(DotRow(_text(labels, "burnout", "rows", _NONBURDENED), _NONBURDENED))
    rows.append(DotRow(_text(labels, "burnout", "rows", _BURDENED), _BURDENED))
    panels = []
    for index, entry in enumerate(_list(labels, "burnout", "panels")):
        where = f"{SECTION}.burnout.panels[{index}]"
        measure = str(_field(entry, "measure", where))
        if measure not in _SBI_MEASURES:
            raise FigureError(
                f"labels.yaml {where + '.measure'!r} is not an SBI measure"
            )
        lo, hi = _sbi_range(inputs.spec, measure)
        panels.append(
            DotPanel(
                str(_field(entry, "title", where)),
                lo,
                hi,
                [
                    _metric(metrics, f"{_SBI_ID}.{measure}{suffix}", Summary)
                    for suffix in suffixes
                ],
                [
                    _reference(
                        inputs, _field(entry, "reference", where), where + ".reference"
                    )
                ],
            )
        )
    return dot_panels(rows, panels, config=inputs.config)


def figure_resilience(inputs: FigureInputs) -> str:
    """Figure 7: RES sum score by gender and burden group, with reference lines."""
    labels, metrics = inputs.labels, inputs.metrics
    scale = inputs.spec.scale(RES_SCALE)
    keys = ("all", _FEMALE, _MALE, _NONBURDENED, _BURDENED)
    suffixes = ("", f".{_FEMALE}", f".{_MALE}", f".{_NONBURDENED}", f".{_BURDENED}")
    colors = (_NONBURDENED, _NONBURDENED, _NONBURDENED, _NONBURDENED, _BURDENED)
    dividers = (True, False, True, False, False)
    rows = [
        DotRow(_text(labels, "resilience", "rows", key), color, divider)
        for key, color, divider in zip(keys, colors, dividers, strict=True)
    ]
    references = [
        _reference(inputs, entry, f"{SECTION}.resilience.references[{index}]")
        for index, entry in enumerate(_list(labels, "resilience", "references"))
    ]
    items = len(scale.columns)
    panel = DotPanel(
        None,
        items * scale.score_min,
        items * scale.score_max,
        [_metric(metrics, f"{_RES_ID}{suffix}", Summary) for suffix in suffixes],
        references,
    )
    return dot_panels(
        rows,
        [panel],
        axis_label=_text(labels, "resilience", "axis"),
        config=inputs.config,
    )


def figure_wishes(inputs: FigureInputs) -> str | None:
    """Figure 8: mentions per wish category (``None`` without wishes).

    The categories and their order are those of the table (``privacy.ranked_order``;
    none without a mention).
    """
    if inputs.wishes is None:
        return None
    labels = inputs.labels
    items = []
    mentions = {c.key: c.mentions for c in inputs.wishes.categories if c.mentions}
    for key in ranked_order(mentions.items()):
        try:
            label = labels.wish_categories[key].label
        except KeyError:
            raise FigureError(
                "labels.yaml WISH_CATEGORIES has no entry for a category of the "
                "wishes file"
            ) from None
        items.append(BarItem(label, mentions[key]))
    return horizontal_bars(
        items, axis_label=_text(labels, "wishes", "axis"), config=inputs.config
    )


_BUILDERS: dict[str, Callable[[FigureInputs], str | None]] = {
    "abb_es_ohne_diagnose": figure_burdened_by_level,
    "abb_hilfesuche_diagnose": figure_help_seeking,
    "abb_quellen_blasen": figure_help_sources,
    "abb_stigma_mittelwerte": figure_stigma_means,
    "abb_fehltage_gruppe": figure_absences,
    "abb_burnout_gruppen": figure_burnout,
    "abb_resilienz_gruppen": figure_resilience,
    "abb_wuensche": figure_wishes,
}


def build_figures(inputs: FigureInputs) -> dict[str, str]:
    """Every figure as SVG markup by key; figure 8 only with a wishes file."""
    figures: dict[str, str] = {}
    for key in FIGURE_KEYS:
        svg = _BUILDERS[key](inputs)
        if svg is not None:
            figures[key] = svg
    return figures
