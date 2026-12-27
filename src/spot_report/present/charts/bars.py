"""Bar charts: grouped bars, stacked 100 % bars and horizontal bars of counts.

Each chart has a ``draw_*`` function that fills a given ``Axes`` (testable: texts and
patches can be inspected) and a function of the same name without the prefix that
returns the SVG text. Inputs are metric objects (``Proportion``, ``Distribution``) or
plain counts, plus the labels, which come from the content pack later. Privacy
(architecture section 9) is applied through :mod:`spot_report.present.charts.common`:

* a group below ``min_group_size`` shows a dash instead of its bars and no ``n``;
* in stacked 100 % bars a segment of 1 to 4 keeps its true width and is labelled
  ``<5`` (so the bar still adds up to 100 %); grouped and horizontal bars leave the bar
  out and show only the label ``<5``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from spot_report.metrics.types import Distribution, Proportion
from spot_report.present.charts.common import (
    DASH,
    add_legend,
    add_text,
    group_visible,
    legend_rows,
    mark_label,
    n_text,
    percent_axis_labels,
    set_tick_labels,
    style_axes,
    text_color_on,
)
from spot_report.present.charts.render import render_svg
from spot_report.present.charts.style import ChartConfig, ChartError, default_config
from spot_report.present.formatting import format_count
from spot_report.present.privacy import ChartKind

__all__ = [
    "BarItem",
    "BarSeries",
    "Bracket",
    "Segment",
    "StackedRow",
    "draw_grouped_bars",
    "draw_horizontal_bars",
    "draw_stacked_bars",
    "grouped_bars",
    "horizontal_bars",
    "stacked_bars_100",
]

LEGEND_LINE_IN = 0.2


# --------------------------------------------------------------------------------------
# Grouped bars (figure 1)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BarSeries:
    """One series of a grouped bar chart (for example girls).

    ``values`` has one ``Proportion`` per category. ``inner_values`` (optional) are
    drawn as a narrower, darker bar inside the outer bar (for example "of these without
    a diagnosis"); they refer to the same group, so the outer bar decides whether the
    group is shown. Colours are names of the palette (``design.toml``, ``[chart]``).
    """

    label: str
    color: str
    values: Sequence[Proportion]
    inner_label: str | None = None
    inner_color: str | None = None
    inner_values: Sequence[Proportion] | None = None


BAR_WIDTH = 0.40
BAR_GAP = 0.04
INNER_SHARE = 0.70


def _top_of_axis(max_percent: float) -> float:
    top = math.ceil(max_percent / 10) * 10
    return top + 10 if max_percent > top - 6 else max(top, 20)


def draw_grouped_bars(
    ax: Axes,
    categories: Sequence[str],
    series: Sequence[BarSeries],
    config: ChartConfig,
    *,
    y_max_percent: float | None = None,
) -> None:
    """Draw grouped bars with an optional inner bar into ``ax`` (shares in percent)."""
    style = config.style
    for one in series:
        if len(one.values) != len(categories):
            raise ChartError("every series needs one value per category")
        if one.inner_values is not None and len(one.inner_values) != len(categories):
            raise ChartError("inner values need one value per category")

    shown = [
        100 * value.k / value.n
        for one in series
        for value in one.values
        if value.n and group_visible(value.n, config)
    ]
    top = y_max_percent or _top_of_axis(max(shown, default=0.0))
    count = len(series)
    step = BAR_WIDTH + BAR_GAP
    base = top * 0.015

    for index, _category in enumerate(categories):
        for position, one in enumerate(series):
            x = index + (position - (count - 1) / 2) * step
            value = one.values[index]
            if not group_visible(value.n, config):
                add_text(ax, x, base, DASH, config, color="muted", ha="center")
                continue
            ax.annotate(
                n_text(value.n, config.number_format),
                (x, 0),
                xycoords=ax.get_xaxis_transform(),
                xytext=(0, -4),
                textcoords="offset points",
                ha="center",
                va="top",
                fontproperties=style.font("text", style.small_size),
                color=style.color("muted"),
            )
            _draw_outer_and_inner(ax, x, one, index, config, base)

    ax.set_xlim(-0.55, len(categories) - 0.45)
    ax.set_ylim(0, top)
    ticks = [float(t) for t in range(0, int(top) + 1, 10)]
    set_tick_labels(
        ax, "y", ticks, percent_axis_labels(ticks, config.number_format), config
    )
    set_tick_labels(ax, "x", range(len(categories)), categories, config, color="ink")
    ax.tick_params(axis="x", pad=18)
    ax.grid(axis="y", color=style.color("grid"), linewidth=style.hair)
    style_axes(ax, config)


def _draw_outer_and_inner(
    ax: Axes, x: float, one: BarSeries, index: int, config: ChartConfig, base: float
) -> None:
    style = config.style
    value = one.values[index]
    outer = mark_label(value.k, value.n, ChartKind.OTHER, config)
    inner_color = one.inner_color or one.color
    if not outer.draw or value.k == 0:
        add_text(ax, x, base, outer.text, config, ha="center", small=outer.small)
        return
    percent = 100 * value.k / value.n
    ax.bar(
        x,
        percent,
        width=BAR_WIDTH,
        color=style.color(one.color),
        edgecolor=style.color(inner_color),
        linewidth=style.hair,
        zorder=2,
    )
    add_text(
        ax, x, percent + base, outer.text, config, ha="center", size=style.small_size
    )
    if one.inner_values is None:
        return
    inner_value = one.inner_values[index]
    inner = mark_label(inner_value.k, inner_value.n, ChartKind.OTHER, config)
    if not inner.draw or inner_value.k == 0:
        add_text(
            ax,
            x,
            base * 2,
            inner.text,
            config,
            ha="center",
            size=style.small_size,
            small=inner.small,
            zorder=5,
        )
        return
    inner_percent = 100 * inner_value.k / inner_value.n
    ax.bar(
        x,
        inner_percent,
        width=BAR_WIDTH * INNER_SHARE,
        color=style.color(inner_color),
        zorder=3,
    )
    fits = inner_percent >= 5
    add_text(
        ax,
        x,
        inner_percent / 2 if fits else inner_percent + base,
        inner.text,
        config,
        ha="center",
        va="center" if fits else "bottom",
        size=style.small_size,
        color="ink" if not fits else _on_color(style.color(inner_color), config),
        zorder=5,
    )


def _on_color(background: str, config: ChartConfig) -> str:
    """Palette name of the text colour on ``background`` (paper on dark fills)."""
    colors = config.style.colors
    chosen = text_color_on(background, colors["paper"], colors["ink"])
    return "paper" if chosen == colors["paper"] else "ink"


def grouped_bars(
    categories: Sequence[str],
    series: Sequence[BarSeries],
    *,
    config: ChartConfig | None = None,
    y_max_percent: float | None = None,
) -> str:
    """Grouped bars as SVG: shares per category, a bar per series, optional inner bars.

    Below each bar stands its group size; the legend lists every series and inner
    series.
    """
    config = config or default_config()
    entries = [(one.color, one.label) for one in series]
    entries += [
        (one.inner_color or one.color, one.inner_label)
        for one in series
        if one.inner_label is not None
    ]
    height = 3.1 + LEGEND_LINE_IN * legend_rows(len(entries), 2)

    def draw(figure: Figure) -> None:
        draw_grouped_bars(
            figure.subplots(), categories, series, config, y_max_percent=y_max_percent
        )
        add_legend(figure, entries, config, columns=2)

    return render_svg(config.style, height, draw)


# --------------------------------------------------------------------------------------
# Stacked 100 % bars (figures 2 and 5)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    """Legend entry and colour of one stacked segment (a palette colour name)."""

    label: str
    color: str


@dataclass(frozen=True)
class Bracket:
    """A bracket above a bar over its first ``segments`` segments, with a label.

    The label text is followed by the share of the bracketed segments, for example
    "<label>: 31 %" (or ``<5`` for 1 to 4).
    """

    label: str
    segments: int


@dataclass(frozen=True)
class StackedRow:
    """One bar: its label and one count per segment; the counts add up to ``n``."""

    label: str
    counts: tuple[int, ...]
    n: int
    bracket: Bracket | None = None

    def __post_init__(self) -> None:
        if any(
            isinstance(c, bool) or not isinstance(c, int) or c < 0 for c in self.counts
        ):
            raise ChartError("segment counts must be non-negative integers")
        if sum(self.counts) != self.n:
            raise ChartError(
                f"segment counts add up to {sum(self.counts)}, expected n = {self.n}"
            )
        if self.bracket and not 0 < self.bracket.segments <= len(self.counts):
            raise ChartError("a bracket covers between 1 and all segments")

    @classmethod
    def from_distribution(
        cls,
        label: str,
        distribution: Distribution,
        categories: Sequence[str],
        bracket: Bracket | None = None,
    ) -> StackedRow:
        """A row from the categories of a ``Distribution``, in the order given.

        ``categories`` must be exactly the categories of the distribution.
        """
        if sorted(categories) != sorted(distribution.categories):
            raise ChartError("categories must be the categories of the distribution")
        by_category = dict(
            zip(distribution.categories, distribution.counts, strict=True)
        )
        counts = tuple(by_category[c] for c in categories)
        return cls(label, counts, distribution.n, bracket)


ROW_PITCH = 1.3
INLINE_MIN_PERCENT = 6.0
CALLOUT_GAP_PERCENT = 7.0


def draw_stacked_bars(
    ax: Axes,
    rows: Sequence[StackedRow],
    segments: Sequence[Segment],
    config: ChartConfig,
) -> None:
    """Draw stacked 100 % bars into ``ax`` (one row per bar, first row on top)."""
    style = config.style
    height = style.bar_height
    for row in rows:
        if len(row.counts) != len(segments):
            raise ChartError("every row needs one count per segment")
    callouts_below = any(row.bracket for row in rows)
    labels: list[str] = []
    positions: list[float] = []

    for index, row in enumerate(rows):
        y = (len(rows) - 1 - index) * ROW_PITCH
        positions.append(y)
        if not group_visible(row.n, config):
            labels.append(row.label)
            add_text(ax, 1.0, y, DASH, config, color="muted", va="center")
            continue
        labels.append(f"{row.label}\n({n_text(row.n, config.number_format)})")
        _draw_stacked_row(ax, row, segments, y, callouts_below, config)

    ax.set_xlim(0, 100)
    ax.set_ylim(-height / 2 - 0.55, (len(rows) - 1) * ROW_PITCH + height / 2 + 0.6)
    ticks = [0.0, 20.0, 40.0, 60.0, 80.0, 100.0]
    set_tick_labels(ax, "y", positions, labels, config)
    set_tick_labels(
        ax, "x", ticks, percent_axis_labels(ticks, config.number_format), config
    )
    ax.grid(axis="x", color=style.color("grid"), linewidth=style.hair)
    style_axes(ax, config)
    ax.spines["left"].set_visible(False)


def _draw_stacked_row(
    ax: Axes,
    row: StackedRow,
    segments: Sequence[Segment],
    y: float,
    callouts_below: bool,
    config: ChartConfig,
) -> None:
    style = config.style
    height = style.bar_height
    left = 0.0
    last_callout = -99.0
    side = -1 if callouts_below else 1
    for count, segment in zip(row.counts, segments, strict=True):
        width = 100 * count / row.n
        if count > 0:
            color = style.color(segment.color)
            ax.barh(
                y,
                width,
                left=left,
                height=height,
                color=color,
                edgecolor=style.color("paper"),
                linewidth=style.segment_gap,
                zorder=2,
            )
            label = mark_label(count, row.n, ChartKind.STACKED_100, config)
            if width >= INLINE_MIN_PERCENT:
                add_text(
                    ax,
                    left + width / 2,
                    y,
                    label.text,
                    config,
                    ha="center",
                    va="center",
                    color=_on_color(color, config),
                    small=label.small,
                    zorder=5,
                )
            else:
                x = max(left + width / 2, last_callout + CALLOUT_GAP_PERCENT)
                last_callout = x
                ax.annotate(
                    label.text,
                    (left + width / 2, y + side * height / 2),
                    (x, y + side * (height / 2 + 0.22)),
                    ha="center",
                    va="bottom" if side > 0 else "top",
                    fontproperties=style.font(
                        "text_italic" if label.small else "text", style.small_size
                    ),
                    color=style.color("ink"),
                    arrowprops={
                        "arrowstyle": "-",
                        "color": style.color("axis"),
                        "linewidth": style.hair,
                        "shrinkA": 0,
                        "shrinkB": 0,
                    },
                    zorder=5,
                )
        left += width
    if row.bracket:
        _draw_bracket(ax, row, y, config)


def _draw_bracket(ax: Axes, row: StackedRow, y: float, config: ChartConfig) -> None:
    style = config.style
    assert row.bracket is not None
    covered = sum(row.counts[: row.bracket.segments])
    if covered == 0:
        return
    end = 100 * covered / row.n
    top = y + style.bar_height / 2 + 0.06
    ax.plot(
        [0, 0, end, end],
        [top, top + 0.07, top + 0.07, top],
        color=style.color("muted"),
        linewidth=style.hair,
        solid_joinstyle="miter",
        zorder=3,
    )
    label = mark_label(covered, row.n, ChartKind.STACKED_100, config)
    add_text(
        ax,
        end + 0.8,
        top + 0.07,
        f"{row.bracket.label}: {label.text}",
        config,
        size=style.small_size,
        ha="left",
        va="center",
    )


def stacked_bars_100(
    rows: Sequence[StackedRow],
    segments: Sequence[Segment],
    *,
    config: ChartConfig | None = None,
    legend_columns: int | None = None,
) -> str:
    """Stacked 100 % bars as SVG, one bar per row, the segment legend below."""
    config = config or default_config()
    entries = [(segment.color, segment.label) for segment in segments]
    columns = legend_columns or min(len(entries), 4)
    pitch_in = 0.62 if any(row.bracket for row in rows) else 0.5
    height = (
        0.9 + pitch_in * len(rows) + LEGEND_LINE_IN * legend_rows(len(entries), columns)
    )

    def draw(figure: Figure) -> None:
        draw_stacked_bars(figure.subplots(), rows, segments, config)
        add_legend(figure, entries, config, columns=columns)

    return render_svg(config.style, height, draw)


# --------------------------------------------------------------------------------------
# Horizontal bars of counts (figure 8)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class BarItem:
    """A horizontal bar: its label and a count (for example mentions of a topic)."""

    label: str
    count: int


_TICK_STEPS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)


def _count_ticks(maximum: int) -> list[int]:
    step = next((s for s in _TICK_STEPS if maximum / s <= 6), _TICK_STEPS[-1])
    return list(range(0, maximum + step, step))


def draw_horizontal_bars(
    ax: Axes,
    items: Sequence[BarItem],
    config: ChartConfig,
    *,
    color: str = "bar",
    axis_label: str | None = None,
) -> None:
    """Draw one horizontal bar per item (first item on top) with its count at the end.

    Counts of 1 to 4 read ``<5`` and the bar is left out; a count of 0 reads ``0``.
    """
    style = config.style
    for item in items:
        if isinstance(item.count, bool) or item.count < 0:
            raise ChartError("counts must be non-negative integers")
    maximum = max((item.count for item in items), default=0)
    limit = max(maximum, 5)
    offset = limit * 0.015
    for index, item in enumerate(items):
        y = len(items) - 1 - index
        label = mark_label(item.count, None, ChartKind.OTHER, config)
        if label.draw and item.count > 0:
            ax.barh(
                y,
                item.count,
                height=style.bar_height,
                color=style.color(color),
                zorder=2,
            )
        add_text(
            ax,
            (item.count if label.draw else 0) + offset,
            y,
            label.text,
            config,
            va="center",
            small=label.small,
        )
    ticks = _count_ticks(limit)
    ax.set_xlim(0, max(ticks[-1], limit * 1.12))
    ax.set_ylim(-0.6, len(items) - 0.4)
    tick_labels = [format_count(t, config.number_format) for t in ticks]
    set_tick_labels(ax, "x", ticks, tick_labels, config)
    set_tick_labels(
        ax, "y", range(len(items)), [item.label for item in reversed(items)], config
    )
    if axis_label:
        ax.set_xlabel(
            axis_label,
            fontproperties=style.font("text", style.label_size),
            color=style.color("muted"),
        )
    ax.grid(axis="x", color=style.color("grid"), linewidth=style.hair)
    style_axes(ax, config)
    ax.spines["left"].set_visible(False)


def horizontal_bars(
    items: Sequence[BarItem],
    *,
    config: ChartConfig | None = None,
    color: str = "bar",
    axis_label: str | None = None,
) -> str:
    """Horizontal bars of counts as SVG (figure 8: mentions per topic)."""
    config = config or default_config()
    height = 0.8 + 0.34 * len(items)

    def draw(figure: Figure) -> None:
        draw_horizontal_bars(
            figure.subplots(), items, config, color=color, axis_label=axis_label
        )

    return render_svg(config.style, height, draw)
