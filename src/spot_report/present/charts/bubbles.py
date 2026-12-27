"""Bubble rows: the share of each answer option as a circle, one row per group.

Figure 3. The area of a circle is proportional to the share; the label below it is the
percentage. A group below ``min_group_size`` shows a dash in every cell. A count of 1 to
4 leaves the circle out and shows only ``<5``; a count of 0 shows ``0`` (architecture
section 9, ADR 0006).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from spot_report.metrics.types import Proportion
from spot_report.present.charts.common import (
    DASH,
    add_text,
    group_visible,
    mark_label,
    n_text,
    set_tick_labels,
)
from spot_report.present.charts.render import render_svg
from spot_report.present.charts.style import ChartConfig, ChartError, default_config
from spot_report.present.privacy import ChartKind

__all__ = ["BubbleRow", "ColumnGroup", "bubble_rows", "draw_bubble_rows"]

#: Circle area in square points per percentage point of the share.
AREA_PER_PERCENT = 20.0
ROW_HEIGHT_IN = 0.95


@dataclass(frozen=True)
class BubbleRow:
    """One row: a group, its colour (palette name) and one ``Proportion`` per column.

    All values of a row refer to the same group; the group size shown in the row label
    is the ``n`` of the first value.
    """

    label: str
    color: str
    values: Sequence[Proportion]


@dataclass(frozen=True)
class ColumnGroup:
    """A named span of columns (``first`` to ``last``, zero-based, inclusive)."""

    label: str
    first: int
    last: int


def draw_bubble_rows(
    ax: Axes,
    columns: Sequence[str],
    rows: Sequence[BubbleRow],
    config: ChartConfig,
    *,
    groups: Sequence[ColumnGroup] = (),
) -> None:
    """Draw the bubble rows into ``ax`` (column labels on top, first row at the top)."""
    style = config.style
    for row in rows:
        if len(row.values) != len(columns):
            raise ChartError("every row needs one value per column")
    labels: list[str] = []
    for index, row in enumerate(rows):
        y = len(rows) - 1 - index
        n = row.values[0].n if row.values else 0
        visible = group_visible(n, config)
        labels.append(
            f"{row.label}\n({n_text(n, config.number_format)})"
            if visible
            else row.label
        )
        for x, value in enumerate(row.values):
            if not visible:
                add_text(
                    ax, x, y, DASH, config, color="muted", ha="center", va="center"
                )
                continue
            label = mark_label(value.k, value.n, ChartKind.OTHER, config)
            if not label.draw or value.k == 0:
                add_text(
                    ax,
                    x,
                    y,
                    label.text,
                    config,
                    color="muted",
                    ha="center",
                    va="center",
                    small=label.small,
                )
                continue
            area = 100 * value.k / value.n * AREA_PER_PERCENT
            ax.scatter(
                [x],
                [y],
                s=area,
                color=style.color(row.color),
                edgecolor=style.color("paper"),
                linewidth=1.0,
                zorder=2,
            )
            ax.annotate(
                label.text,
                (x, y),
                xytext=(0, -(math.sqrt(area) / 2 + 2)),
                textcoords="offset points",
                ha="center",
                va="top",
                fontproperties=style.font("text", style.value_size),
                color=style.color("ink"),
            )

    for group in groups:
        if not 0 <= group.first <= group.last < len(columns):
            raise ChartError("a column group must lie within the columns")
        if group.first > 0:
            ax.axvline(
                group.first - 0.5, color=style.color("divider"), linewidth=style.hair
            )
        ax.annotate(
            group.label,
            ((group.first + group.last) / 2, 0),
            xycoords=ax.get_xaxis_transform(),
            xytext=(0, -6),
            textcoords="offset points",
            ha="center",
            va="top",
            fontproperties=style.font("text", style.small_size),
            color=style.color("muted"),
        )
    ax.set_xlim(-0.6, len(columns) - 0.4)
    ax.set_ylim(-0.75, len(rows) - 0.35)
    set_tick_labels(
        ax, "x", range(len(columns)), columns, config, size=style.small_size
    )
    set_tick_labels(ax, "y", range(len(rows)), list(reversed(labels)), config)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)


def bubble_rows(
    columns: Sequence[str],
    rows: Sequence[BubbleRow],
    *,
    groups: Sequence[ColumnGroup] = (),
    config: ChartConfig | None = None,
) -> str:
    """Bubble rows as SVG. ``columns`` are the labels of the answer options (they may
    contain line breaks); ``groups`` name spans of columns below the chart."""
    config = config or default_config()
    height = 0.7 + ROW_HEIGHT_IN * len(rows) + (0.25 if groups else 0.0)

    def draw(figure: Figure) -> None:
        draw_bubble_rows(figure.subplots(), columns, rows, config, groups=groups)

    return render_svg(config.style, height, draw)
