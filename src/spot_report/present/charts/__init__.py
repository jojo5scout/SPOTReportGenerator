"""Charts of the report (ADR 0005 section 3.10): SVG text from metrics, no file I/O.

Every helper takes metric objects or plain counts plus labels and returns SVG text.
The look comes from the design tokens (:mod:`spot_report.present.charts.style`);
privacy rules 1 and 2 are applied through ``present/privacy.py``.
"""

from __future__ import annotations

from spot_report.present.charts.bars import (
    BarItem,
    BarSeries,
    Bracket,
    Segment,
    StackedRow,
    grouped_bars,
    horizontal_bars,
    stacked_bars_100,
)
from spot_report.present.charts.bubbles import BubbleRow, ColumnGroup, bubble_rows
from spot_report.present.charts.dots import (
    DotPanel,
    DotRow,
    DumbbellRow,
    Reference,
    dot_panels,
    dumbbell,
)
from spot_report.present.charts.render import render_svg, svg_data_uri
from spot_report.present.charts.style import (
    ChartConfig,
    ChartError,
    ChartStyle,
    chart_style,
    default_config,
)

__all__ = [
    "BarItem",
    "BarSeries",
    "Bracket",
    "BubbleRow",
    "ChartConfig",
    "ChartError",
    "ChartStyle",
    "ColumnGroup",
    "DotPanel",
    "DotRow",
    "DumbbellRow",
    "Reference",
    "Segment",
    "StackedRow",
    "bubble_rows",
    "chart_style",
    "default_config",
    "dot_panels",
    "dumbbell",
    "grouped_bars",
    "horizontal_bars",
    "render_svg",
    "stacked_bars_100",
    "svg_data_uri",
]
