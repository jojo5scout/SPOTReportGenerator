"""Dot charts: dumbbell of two means (figure 4) and dot panels with reference lines
(figures 6 and 7).

Dots show means (``Summary``), so rule 1 is the only privacy rule that applies: a group
below ``min_group_size`` shows a dash instead of its dot and no group size. Reference
values are passed in (they come from ``references.yaml`` later); the chart draws them as
dashed lines and prints their value with the label given.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from spot_report.metrics.types import Summary
from spot_report.present.charts.common import (
    DASH,
    add_legend,
    add_text,
    axis_number,
    group_visible,
    n_text,
    set_tick_labels,
    style_axes,
)
from spot_report.present.charts.render import render_svg
from spot_report.present.charts.style import ChartConfig, ChartError, default_config
from spot_report.present.formatting import format_mean

__all__ = [
    "DotPanel",
    "DotRow",
    "DumbbellRow",
    "Reference",
    "dot_panels",
    "draw_dot_panels",
    "draw_dumbbell",
    "dumbbell",
]

ROW_HEIGHT_IN = 0.27
PANEL_SPACING = 0.1


def _shown_mean(summary: Summary, config: ChartConfig) -> float | None:
    """The mean if rule 1 allows the group and the mean is defined, else ``None``."""
    if summary.mean is None or not group_visible(summary.n, config):
        return None
    return summary.mean


def _dot(
    ax: Axes, x: float, y: float, color: str, config: ChartConfig, *, zorder: float = 3
) -> None:
    style = config.style
    ax.scatter(
        [x],
        [y],
        s=style.mark_diameter**2,
        color=style.color(color),
        edgecolor=style.color("paper"),
        linewidth=1.2,
        zorder=zorder,
    )


def _label_offset(config: ChartConfig) -> float:
    """Distance in points from a dot's centre to its value label."""
    return config.style.mark_diameter / 2 + 3


# --------------------------------------------------------------------------------------
# Dumbbell (figure 4)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DumbbellRow:
    """One row: the means of two groups for the same item."""

    label: str
    first: Summary
    second: Summary


def draw_dumbbell(
    ax: Axes,
    rows: Sequence[DumbbellRow],
    config: ChartConfig,
    *,
    first_color: str,
    second_color: str,
    lo: float,
    hi: float,
    axis_label: str | None = None,
) -> None:
    """Draw one row per item: two dots joined by a line, the value next to each dot.

    The dot with the lower mean has its value on its left, the other on its right.
    """
    style = config.style
    span = hi - lo
    for index, row in enumerate(rows):
        y = len(rows) - 1 - index
        ax.axhline(y, color=style.color("grid"), linewidth=style.hair, zorder=0)
        shown = []
        for summary, color, shift in (
            (row.first, first_color, 0.16),
            (row.second, second_color, -0.16),
        ):
            mean = _shown_mean(summary, config)
            if mean is None:
                add_text(
                    ax,
                    lo + 0.015 * span,
                    y + shift,
                    DASH,
                    config,
                    color="muted",
                    va="center",
                )
            else:
                shown.append((mean, color))
        if len(shown) == 2:
            ax.plot(
                [shown[0][0], shown[1][0]],
                [y, y],
                color=style.color("connector"),
                linewidth=style.thick,
                solid_capstyle="round",
                zorder=1,
            )
        lowest = min((mean for mean, _ in shown), default=None)
        for mean, color in shown:
            _dot(ax, mean, y, color, config)
            left = len(shown) == 2 and mean == lowest
            offset = _label_offset(config)
            ax.annotate(
                format_mean(mean, config.number_format),
                (mean, y),
                xytext=(-offset if left else offset, 0),
                textcoords="offset points",
                ha="right" if left else "left",
                va="center",
                fontproperties=style.font("text", style.value_size),
                color=style.color("ink"),
                zorder=4,
            )
    ax.set_xlim(lo - 0.04 * span, hi + 0.04 * span)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ticks = (
        [lo + i for i in range(int(span) + 1)]
        if span <= 12
        else [lo, (lo + hi) / 2, hi]
    )
    set_tick_labels(
        ax, "x", ticks, [axis_number(t, config.number_format) for t in ticks], config
    )
    set_tick_labels(
        ax, "y", range(len(rows)), [r.label for r in reversed(rows)], config
    )
    if axis_label:
        ax.set_xlabel(
            axis_label,
            fontproperties=style.font("text", style.label_size),
            color=style.color("muted"),
        )
    style_axes(ax, config)
    ax.spines["left"].set_visible(False)


def dumbbell(
    rows: Sequence[DumbbellRow],
    *,
    series: tuple[tuple[str, str], tuple[str, str]],
    lo: float,
    hi: float,
    axis_label: str | None = None,
    config: ChartConfig | None = None,
) -> str:
    """A dumbbell chart as SVG.

    ``series`` is ``((label, colour), (label, colour))`` for the two groups (palette
    colour names); ``lo`` and ``hi`` are the ends of the scale.
    """
    config = config or default_config()
    height = 1.0 + 0.5 * len(rows) + (0.25 if axis_label else 0.0)

    def draw(figure: Figure) -> None:
        draw_dumbbell(
            figure.subplots(),
            rows,
            config,
            first_color=series[0][1],
            second_color=series[1][1],
            lo=lo,
            hi=hi,
            axis_label=axis_label,
        )
        add_legend(
            figure,
            [(series[0][1], series[0][0]), (series[1][1], series[1][0])],
            config,
            markers=True,
            columns=2,
        )

    return render_svg(config.style, height, draw)


# --------------------------------------------------------------------------------------
# Dot panels with reference lines (figures 6 and 7)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DotRow:
    """One row of the panels: its label, the colour of its dots (palette name) and
    whether a divider line follows below it (to separate groups of rows)."""

    label: str
    color: str
    divider_below: bool = False


@dataclass(frozen=True)
class Reference:
    """A dashed reference line: its value and the label printed above it (the value is
    appended to the label)."""

    label: str
    value: float


@dataclass(frozen=True)
class DotPanel:
    """One panel with its own scale: title, scale ends and one ``Summary`` per row."""

    title: str | None
    lo: float
    hi: float
    values: Sequence[Summary]
    references: Sequence[Reference] = ()


def draw_dot_panels(
    figure: Figure,
    rows: Sequence[DotRow],
    panels: Sequence[DotPanel],
    config: ChartConfig,
    *,
    axis_label: str | None = None,
) -> None:
    """Draw the panels side by side with shared rows (labels on the first panel)."""
    style = config.style
    for panel in panels:
        if len(panel.values) != len(rows):
            raise ChartError("every panel needs one value per row")
    axes = figure.subplots(1, len(panels), sharey=True, squeeze=False)[0]
    engine = figure.get_layout_engine()
    if engine is not None:
        engine.set(wspace=PANEL_SPACING)  # room for the tick labels at the panel ends
    first_values = panels[0].values
    labels = []
    for row, summary in zip(rows, first_values, strict=True):
        visible = group_visible(summary.n, config)
        labels.append(
            f"{row.label} ({n_text(summary.n, config.number_format)})"
            if visible
            else row.label
        )

    for ax, panel in zip(axes, panels, strict=True):
        _draw_panel(ax, rows, panel, config)
    positions = range(len(rows))
    set_tick_labels(axes[0], "y", positions, list(reversed(labels)), config)
    for ax in axes[1:]:
        ax.tick_params(labelleft=False)
    if axis_label:
        figure.supxlabel(
            axis_label,
            fontproperties=style.font("text", style.label_size),
            color=style.color("muted"),
        )


def _draw_panel(
    ax: Axes, rows: Sequence[DotRow], panel: DotPanel, config: ChartConfig
) -> None:
    style = config.style
    span = panel.hi - panel.lo
    count = len(rows)
    for index, (row, summary) in enumerate(zip(rows, panel.values, strict=True)):
        y = count - 1 - index
        ax.axhline(y, color=style.color("grid"), linewidth=style.hair, zorder=0)
        if row.divider_below:
            ax.axhline(y - 0.5, color=style.color("divider"), linewidth=style.hair)
        mean = _shown_mean(summary, config)
        if mean is None:
            add_text(
                ax,
                panel.lo + 0.015 * span,
                y,
                DASH,
                config,
                color="muted",
                va="center",
            )
            continue
        _dot(ax, mean, y, row.color, config)
        ax.annotate(
            format_mean(mean, config.number_format),
            (mean, y),
            xytext=(_label_offset(config), 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontproperties=style.font("text", style.value_size),
            color=style.color("ink"),
            bbox={
                "boxstyle": "square,pad=0.1",
                "facecolor": style.color("paper"),
                "edgecolor": "none",
            },
            zorder=4,
        )
    _draw_references(ax, panel, count, config)
    ax.set_xlim(panel.lo, panel.hi)
    ax.set_ylim(-0.6, count + 0.1)
    ticks = [panel.lo, (panel.lo + panel.hi) / 2, panel.hi]
    set_tick_labels(
        ax, "x", ticks, [axis_number(t, config.number_format) for t in ticks], config
    )
    if panel.title:
        ax.set_title(
            panel.title,
            fontproperties=style.font("heading", style.title_size),
            color=style.color("ink"),
            # Above the reference labels, which reach a little over the top row.
            pad=4 + (style.small_size if panel.references else 0),
        )
    style_axes(ax, config)
    ax.spines["left"].set_visible(False)


def _draw_references(
    ax: Axes, panel: DotPanel, count: int, config: ChartConfig
) -> None:
    style = config.style
    span = panel.hi - panel.lo
    ordered = sorted(panel.references, key=lambda ref: ref.value)
    for position, ref in enumerate(ordered):
        if len(ordered) > 1:
            outward = position == 0  # the lower line's label sits to its left
        else:
            outward = ref.value > panel.lo + 0.6 * span
        ax.plot(
            [ref.value, ref.value],
            [-0.6, count - 0.4],
            color=style.color("reference_line"),
            linewidth=style.medium,
            linestyle=(0, (4, 3)),
            zorder=2,
        )
        add_text(
            ax,
            ref.value + (-0.008 if outward else 0.008) * span,
            count - 0.35,
            f"{ref.label} {format_mean(ref.value, config.number_format)}",
            config,
            size=style.small_size,
            color="reference_line",
            ha="right" if outward else "left",
            va="bottom",
        )


def dot_panels(
    rows: Sequence[DotRow],
    panels: Sequence[DotPanel],
    *,
    axis_label: str | None = None,
    config: ChartConfig | None = None,
) -> str:
    """Dot panels as SVG: one dot per row and panel, optional reference lines."""
    config = config or default_config()
    height = 1.0 + ROW_HEIGHT_IN * len(rows) + (0.25 if axis_label else 0.0)

    def draw(figure: Figure) -> None:
        draw_dot_panels(figure, rows, panels, config, axis_label=axis_label)

    return render_svg(config.style, height, draw)
