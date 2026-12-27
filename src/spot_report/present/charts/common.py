"""Shared building blocks of the chart helpers: label decisions and text drawing.

Privacy (architecture section 9) is applied here, in one place for all charts:

* rule 1: a group below ``min_group_size`` is not drawn; a dash (``DASH``) stands in its
  place (:func:`group_visible`);
* rule 2 / ADR 0006: a count of 1 to 4 reads ``<5`` (:func:`mark_label`); in stacked
  100 % bars the segment keeps its true width, in other charts the mark is left out and
  only the label remains. The decision comes from ``present/privacy.py``
  (``chart_label``); this module only turns it into text.

All numbers in labels go through ``present/formatting.py``. The characters ``<5``,
``<1 %`` and the dash are technical markers, not report text.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.text import Text

from spot_report.present.charts.style import ChartConfig, ChartError, FontRole
from spot_report.present.formatting import (
    NumberFormat,
    format_count,
    format_median,
    format_percent,
)
from spot_report.present.privacy import (
    ChartKind,
    CountDecision,
    CountDisplay,
    ShareDisplay,
    chart_label,
)

__all__ = [
    "DASH",
    "SMALL_LABEL",
    "MarkLabel",
    "add_legend",
    "add_text",
    "axis_number",
    "decision_text",
    "group_visible",
    "legend_handles",
    "legend_rows",
    "mark_label",
    "n_text",
    "percent_axis_labels",
    "set_tick_labels",
    "style_axes",
    "text_color_on",
]

#: Shown instead of a group that rule 1 does not allow (an en dash).
DASH = "\N{EN DASH}"

#: Label of a count of 1 to 4 (rule 2).
SMALL_LABEL = "<5"


@dataclass(frozen=True)
class MarkLabel:
    """Label text and mark decision of one value.

    ``draw`` says whether the bar, segment or bubble is drawn; ``small`` is true for the
    ``<5`` label (drawn in italics, like the table marker).
    """

    text: str
    draw: bool
    small: bool


def decision_text(decision: CountDecision, fmt: NumberFormat) -> str:
    """The label of a count decision: ``0``, ``<5``, ``<1 %``, ``23 %`` or a number."""
    if decision.display is CountDisplay.ZERO:
        return "0"
    if decision.display is CountDisplay.FEWER_THAN_5:
        return SMALL_LABEL
    if decision.share is ShareDisplay.BELOW_ONE_PERCENT:
        return f"<1{fmt.percent_sep}%"
    if decision.share is ShareDisplay.VALUE and decision.share_fraction is not None:
        return format_percent(decision.share_fraction, fmt=fmt)
    if decision.count is None:  # cannot happen: only FEWER_THAN_5 has no count
        raise ChartError("a displayed count needs its number")
    return format_count(decision.count, fmt)


def mark_label(
    k: int, n: int | None, kind: ChartKind, config: ChartConfig
) -> MarkLabel:
    """Label and mark of count ``k`` of ``n`` (a share) or of a bare count (``n=None``).

    The caller has checked rule 1 for the group (:func:`group_visible`).
    """
    decision = chart_label(k, n, kind=kind)
    return MarkLabel(
        text=decision_text(decision.label, config.number_format),
        draw=decision.draw_mark,
        small=decision.label.is_small,
    )


def group_visible(n: int, config: ChartConfig) -> bool:
    """Rule 1 for a chart value: whether a group of ``n`` valid answers may be shown."""
    return config.privacy.group_shown(n)


def n_text(n: int, fmt: NumberFormat, prefix: str = "n =") -> str:
    """The group size as ``n = 59`` (``prefix`` is the technical marker, not a word)."""
    return f"{prefix} {format_count(n, fmt)}"


def axis_number(value: float, fmt: NumberFormat) -> str:
    """A tick label: whole numbers without, halves with one decimal."""
    return format_median(value, fmt)


def percent_axis_labels(values: Sequence[float], fmt: NumberFormat) -> list[str]:
    """Tick labels of a percent axis; ``values`` are percentages (``20`` is 20 %)."""
    return [format_percent(value / 100, fmt=fmt) for value in values]


def _relative_luminance(color: str) -> float:
    def channel(index: int) -> float:
        value = int(color[index : index + 2], 16) / 255
        if value <= 0.04045:
            return value / 12.92
        return float(((value + 0.055) / 1.055) ** 2.4)

    return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)


def text_color_on(background: str, light: str, dark: str) -> str:
    """The colour of text on ``background``: ``light`` on dark fills, else ``dark``."""
    return light if _relative_luminance(background) < 0.2 else dark


def add_text(
    ax: Axes,
    x: float,
    y: float,
    text: str,
    config: ChartConfig,
    *,
    size: float | None = None,
    color: str = "ink",
    role: FontRole = "text",
    small: bool = False,
    zorder: float = 4,
    **kwargs: object,
) -> Text:
    """Draw ``text`` at data position (x, y) with a bundled font and a palette colour.

    A ``<5`` label (``small=True``) uses the italic face. Extra keyword arguments go to
    ``Axes.text`` (``ha``, ``va``, ``transform``, ...).
    """
    style = config.style
    font = style.font("text_italic" if small else role, size or style.value_size)
    return ax.text(
        x,
        y,
        text,
        fontproperties=font,
        color=style.color(color),
        zorder=zorder,
        **kwargs,  # type: ignore[arg-type]
    )


def set_tick_labels(
    ax: Axes,
    axis: str,
    positions: Sequence[float],
    labels: Sequence[str],
    config: ChartConfig,
    *,
    size: float | None = None,
    color: str | None = None,
    **kwargs: object,
) -> None:
    """Set ticks and labels of ``axis`` (``"x"`` or ``"y"``) with a bundled font."""
    style = config.style
    font = style.font("text", size or style.label_size)
    colour = style.color(color or ("muted" if axis == "x" else "ink"))
    if axis == "x":
        ax.set_xticks(list(positions))
        ax.set_xticklabels(list(labels), fontproperties=font, color=colour, **kwargs)
    elif axis == "y":
        ax.set_yticks(list(positions))
        ax.set_yticklabels(list(labels), fontproperties=font, color=colour, **kwargs)
    else:
        raise ChartError("axis must be 'x' or 'y'")


def legend_handles(
    entries: Sequence[tuple[str, str]], config: ChartConfig
) -> tuple[list[Patch], list[str]]:
    """Legend patches and labels from ``(palette colour, label)`` pairs."""
    handles = [Patch(facecolor=config.style.color(color)) for color, _ in entries]
    return handles, [label for _, label in entries]


def add_legend(
    figure: Figure,
    entries: Sequence[tuple[str, str]],
    config: ChartConfig,
    *,
    columns: int | None = None,
    markers: bool = False,
) -> None:
    """A legend below the plot (outside, so constrained layout makes room for it).

    ``markers=True`` shows circles (dot charts) instead of colour patches (bars).
    """
    style = config.style
    handles: list[Artist]
    if markers:
        handles = [
            Line2D(
                [0],
                [0],
                marker="o",
                linestyle="",
                markersize=style.mark_diameter,
                markerfacecolor=style.color(color),
                markeredgecolor=style.color("paper"),
            )
            for color, _ in entries
        ]
        labels = [label for _, label in entries]
    else:
        handles, labels = legend_handles(entries, config)  # type: ignore[assignment]
    figure.legend(
        handles,
        labels,
        loc="outside lower center",
        ncol=columns or min(len(entries), 4),
        frameon=False,
        prop=style.font("text", style.value_size),
        handlelength=1.2,
        columnspacing=1.4,
    )


def legend_rows(entries: int, columns: int | None = None) -> int:
    """Number of legend lines for ``entries`` entries."""
    per_row = columns or min(entries, 4)
    return -(-entries // per_row)


def style_axes(ax: Axes, config: ChartConfig) -> None:
    """Common look of an axes: no top and right spine, hairline axes, no tick marks."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
