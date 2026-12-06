"""Hand-made placeholder inputs for every chart type (test page and tests).

The numbers are invented and the labels are English placeholder words; nothing here is
survey data. Each sample also exercises the display rules: a group below the minimum
group size (a dash), a count of 1 to 4 (``<5``) and a true zero.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from types import MappingProxyType

from spot_report.metrics.types import Distribution, Proportion, Summary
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
from spot_report.present.charts.bubbles import (
    BubbleRow,
    ColumnGroup,
    bubble_rows,
)
from spot_report.present.charts.dots import (
    DotPanel,
    DotRow,
    DumbbellRow,
    Reference,
    dot_panels,
    dumbbell,
)
from spot_report.present.charts.style import ChartConfig, default_config

__all__ = ["SAMPLE_CHARTS", "sample_chart"]


def _p(k: int, n: int) -> Proportion:
    return Proportion(k=k, n=n)


def _s(mean: float, n: int) -> Summary:
    return Summary(
        n=n,
        n_missing=0,
        mean=mean,
        sd=1.0,
        median=mean,
        q1=mean,
        q3=mean,
        min=mean,
        max=mean,
    )


def sample_grouped_bars(config: ChartConfig) -> str:
    levels = ["Level 1", "Level 2", "Level 3", "Level 4", "All levels"]
    girls = BarSeries(
        "Girls: all with elevated burden",
        "female_light",
        [_p(29, 86), _p(28, 97), _p(24, 76), _p(32, 73), _p(113, 332)],
        "Girls: of these without a diagnosis",
        "female_dark",
        [_p(20, 86), _p(19, 97), _p(15, 76), _p(16, 73), _p(70, 332)],
    )
    boys = BarSeries(
        "Boys: all with elevated burden",
        "male_light",
        [_p(9, 79), _p(3, 59), _p(16, 78), _p(5, 8), _p(33, 262)],
        "Boys: of these without a diagnosis",
        "male_dark",
        [_p(3, 79), _p(2, 59), _p(13, 78), _p(3, 8), _p(21, 262)],
    )
    return grouped_bars(levels, [girls, boys], config=config)


def sample_stacked_bars(config: ChartConfig) -> str:
    segments = [
        Segment("No help sought", "help_no"),
        Segment("No answer", "help_noans"),
        Segment("Help sought", "help_yes"),
    ]
    rows = [
        StackedRow.from_distribution(
            "Without elevated burden",
            Distribution(("HJA", "HNEIN", "HNOAN"), (83, 356, 13)),
            ("HNEIN", "HNOAN", "HJA"),
        ),
        StackedRow.from_distribution(
            "Elevated burden, diagnosis given",
            Distribution(("HJA", "HNEIN", "HNOAN"), (43, 13, 1)),
            ("HNEIN", "HNOAN", "HJA"),
        ),
        StackedRow.from_distribution(
            "Elevated burden, no diagnosis",
            Distribution(("HJA", "HNEIN", "HNOAN"), (44, 40, 7)),
            ("HNEIN", "HNOAN", "HJA"),
        ),
        StackedRow("Small group", (3, 2, 4), 9),
    ]
    return stacked_bars_100(rows, segments, config=config)


def sample_bubble_rows(config: ChartConfig) -> str:
    columns = [f"Source\n{letter}" for letter in "ABCDEFGHIJ"]
    without = BubbleRow(
        "Without elevated burden",
        "nonburdened",
        [_p(k, 83) for k in (50, 47, 12, 3, 9, 14, 0, 6, 8, 20)],
    )
    with_burden = BubbleRow(
        "With elevated burden",
        "burdened",
        [_p(k, 87) for k in (44, 52, 21, 14, 8, 25, 2, 11, 17, 30)],
    )
    small = BubbleRow("Small group", "burdened", [_p(1, 6)] * 10)
    groups = [
        ColumnGroup("Private", 0, 1),
        ColumnGroup("School", 2, 4),
        ColumnGroup("Professional", 5, 8),
        ColumnGroup("Nobody", 9, 9),
    ]
    return bubble_rows(
        columns, [without, with_burden, small], groups=groups, config=config
    )


def sample_dumbbell(config: ChartConfig) -> str:
    rows = [
        DumbbellRow(f"Question {i}", _s(a, 452), _s(b, 148))
        for i, (a, b) in enumerate(
            [(6.5, 5.0), (7.1, 5.6), (6.2, 4.8), (7.4, 6.3), (6.9, 5.2)], start=1
        )
    ]
    rows.append(DumbbellRow("Small group", _s(6.0, 452), _s(5.0, 7)))
    return dumbbell(
        rows,
        series=(
            ("Without elevated burden", "nonburdened"),
            ("With elevated burden", "burdened"),
        ),
        lo=1,
        hi=10,
        axis_label="Mean on the scale from 1 to 10",
        config=config,
    )


def sample_stacked_absences(config: ChartConfig) -> str:
    segments = [
        Segment("More than 20 days", "absence_20"),
        Segment("6 to 20 days", "absence_6"),
        Segment("1 to 5 days", "absence_1"),
        Segment("No days", "absence_none"),
    ]
    bracket = Bracket("Was absent", 3)
    rows = [
        StackedRow("Without elevated burden", (4, 4, 30, 414), 452, bracket),
        StackedRow("With elevated burden", (23, 29, 32, 64), 148, bracket),
    ]
    return stacked_bars_100(rows, segments, config=config)


def sample_dot_panels(config: ChartConfig) -> str:
    rows = [
        DotRow("All", "nonburdened", divider_below=True),
        DotRow("Level 1", "nonburdened"),
        DotRow("Level 2", "nonburdened"),
        DotRow("Level 3", "nonburdened"),
        DotRow("Level 4", "nonburdened", divider_below=True),
        DotRow("Without elevated burden", "nonburdened"),
        DotRow("With elevated burden", "burdened"),
    ]
    sizes = (600, 166, 157, 156, 121, 452, 148)
    panels = [
        DotPanel(
            "Placeholder scale A (4-24)",
            4,
            24,
            [
                _s(m, n)
                for m, n in zip(
                    (15.1, 15.1, 14.2, 15.8, 15.6, 13.9, 18.9), sizes, strict=True
                )
            ],
            [Reference("Placeholder", 12.0)],
        ),
        DotPanel(
            "Placeholder scale B (5-30)",
            5,
            30,
            [
                _s(m, n)
                for m, n in zip(
                    (17.0, 16.5, 17.2, 17.9, 16.4, 15.1, 21.0), sizes, strict=True
                )
            ],
            [Reference("Placeholder", 15.0)],
        ),
        DotPanel(
            "Placeholder total (9-54)",
            9,
            54,
            [
                _s(m, n)
                for m, n in zip(
                    (32.0, 31.6, 31.4, 33.7, 32.0, 29.0, 39.9), sizes, strict=True
                )
            ],
            [Reference("Placeholder", 26.0)],
        ),
    ]
    return dot_panels(rows, panels, config=config)


def sample_dot_panel_two_references(config: ChartConfig) -> str:
    rows = [
        DotRow("All", "nonburdened", divider_below=True),
        DotRow("Girls", "nonburdened"),
        DotRow("Boys", "nonburdened", divider_below=True),
        DotRow("Without elevated burden", "nonburdened"),
        DotRow("With elevated burden", "burdened"),
        DotRow("Small group", "burdened"),
    ]
    values = [
        _s(m, n)
        for m, n in zip(
            (25.6, 24.8, 26.7, 27.6, 19.4, 20.0),
            (576, 318, 252, 437, 139, 7),
            strict=True,
        )
    ]
    panel = DotPanel(
        None,
        0,
        40,
        values,
        [Reference("Placeholder A", 20.0), Reference("Placeholder B", 30.0)],
    )
    return dot_panels(
        rows, [panel], axis_label="Sum score (0 to 40 points)", config=config
    )


def sample_horizontal_bars(config: ChartConfig) -> str:
    items = [
        BarItem("Placeholder topic A", 42),
        BarItem("Placeholder topic B", 31),
        BarItem("Placeholder topic C", 27),
        BarItem("Placeholder topic D", 19),
        BarItem("Placeholder topic E", 8),
        BarItem("Placeholder topic F", 3),
        BarItem("Placeholder topic G", 0),
    ]
    return horizontal_bars(items, axis_label="Number of mentions", config=config)


#: Sample builders by chart kind (the ``kind`` of a test page figure).
SAMPLE_CHARTS: Mapping[str, Callable[[ChartConfig], str]] = MappingProxyType(
    {
        "grouped_bars": sample_grouped_bars,
        "stacked_bars": sample_stacked_bars,
        "bubble_rows": sample_bubble_rows,
        "dumbbell": sample_dumbbell,
        "stacked_absences": sample_stacked_absences,
        "dot_panels": sample_dot_panels,
        "dot_panels_two_references": sample_dot_panel_two_references,
        "horizontal_bars": sample_horizontal_bars,
    }
)


def sample_chart(kind: str, config: ChartConfig | None = None) -> str:
    """The sample chart of ``kind`` as SVG (see :data:`SAMPLE_CHARTS`)."""
    return SAMPLE_CHARTS[kind](config or default_config())
