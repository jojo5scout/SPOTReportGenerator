"""Dot charts and bubble rows: rule 1 (dash), rule 2 (<5), reference lines."""

from __future__ import annotations

import pytest
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from spot_report.metrics.types import Proportion, Summary
from spot_report.present.charts import (
    BubbleRow,
    ChartError,
    ColumnGroup,
    DotPanel,
    DotRow,
    DumbbellRow,
    Reference,
    default_config,
)
from spot_report.present.charts.bubbles import draw_bubble_rows
from spot_report.present.charts.dots import draw_dot_panels, draw_dumbbell
from spot_report.present.charts.style import ChartConfig
from spot_report.present.formatting import NumberFormat

DASH = "\N{EN DASH}"
CONFIG = default_config()


def summary(mean: float | None, n: int) -> Summary:
    return Summary(
        n=n,
        n_missing=0,
        mean=mean,
        sd=None if mean is None else 1.0,
        median=mean,
        q1=mean,
        q3=mean,
        min=mean,
        max=mean,
    )


def texts(ax: Axes) -> list[str]:
    return [text.get_text() for text in ax.texts]


def dot_count(ax: Axes) -> int:
    return sum(len(collection.get_offsets()) for collection in ax.collections)


# --- dumbbell ---------------------------------------------------------------------


def dumbbell_axes(
    first: Summary, second: Summary, config: ChartConfig = CONFIG
) -> Axes:
    ax = Figure().subplots()
    draw_dumbbell(
        ax,
        [DumbbellRow("Item", first, second)],
        config,
        first_color="nonburdened",
        second_color="burdened",
        lo=1,
        hi=10,
    )
    return ax


def test_dumbbell_shows_both_dots_and_their_means() -> None:
    ax = dumbbell_axes(summary(6.5, 452), summary(5.0, 148))
    assert dot_count(ax) == 2
    assert {"6.5", "5.0"} <= set(texts(ax))


def test_dumbbell_group_below_ten_shows_a_dash_instead_of_its_dot() -> None:
    ax = dumbbell_axes(summary(6.5, 452), summary(5.0, 9))
    assert dot_count(ax) == 1
    assert DASH in texts(ax)
    assert "5.0" not in texts(ax)


def test_dumbbell_with_both_groups_hidden_shows_two_dashes() -> None:
    ax = dumbbell_axes(summary(6.5, 3), summary(5.0, 9))
    assert dot_count(ax) == 0
    assert texts(ax).count(DASH) == 2


def test_dumbbell_mean_is_rounded_half_up_and_uses_the_decimal_separator() -> None:
    config = ChartConfig(
        style=CONFIG.style, number_format=NumberFormat(decimal_sep=",")
    )
    ax = dumbbell_axes(summary(24.25, 50), summary(2.675, 50), config)
    assert {"24,3", "2,7"} <= set(texts(ax))  # half-up, not half-even


# --- dot panels -------------------------------------------------------------------


def panels_figure(panel: DotPanel, rows: list[DotRow]) -> Figure:
    figure = Figure()
    draw_dot_panels(figure, rows, [panel], CONFIG)
    return figure


def test_dot_panel_draws_dots_with_means_and_group_sizes_in_the_row_labels() -> None:
    rows = [DotRow("All", "nonburdened"), DotRow("Small", "burdened")]
    panel = DotPanel(None, 0, 40, [summary(25.55, 576), summary(20.0, 7)])
    figure = panels_figure(panel, rows)
    ax = figure.axes[0]
    assert dot_count(ax) == 1  # the group of 7 is hidden
    assert "25.6" in texts(ax)
    assert DASH in texts(ax)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert labels == [
        "Small",
        "All (n = 576)",
    ]  # bottom to top; no n for the hidden group


def test_dot_panel_reference_lines_are_labelled_with_their_values() -> None:
    rows = [DotRow("All", "nonburdened")]
    panel = DotPanel(
        None,
        0,
        40,
        [summary(25.0, 100)],
        [Reference("Placeholder B", 30.0), Reference("Placeholder A", 20.0)],
    )
    ax = panels_figure(panel, rows).axes[0]
    assert {"Placeholder A 20.0", "Placeholder B 30.0"} <= set(texts(ax))
    lines = [line for line in ax.lines if len(set(line.get_xdata())) == 1]
    assert sorted(float(line.get_xdata()[0]) for line in lines) == [20.0, 30.0]


def test_dot_panel_row_without_mean_shows_a_dash() -> None:
    rows = [DotRow("All", "nonburdened")]
    panel = DotPanel(None, 0, 40, [summary(None, 0)])
    ax = panels_figure(panel, rows).axes[0]
    assert dot_count(ax) == 0
    assert texts(ax) == [DASH]


def test_dot_panels_share_the_rows_and_have_their_own_titles() -> None:
    rows = [DotRow("A", "nonburdened"), DotRow("B", "burdened")]
    figure = Figure()
    panels = [
        DotPanel("First", 0, 10, [summary(2.0, 50), summary(3.0, 50)]),
        DotPanel("Second", 0, 20, [summary(12.0, 50), summary(13.0, 50)]),
    ]
    draw_dot_panels(figure, rows, panels, CONFIG)
    assert [ax.get_title() for ax in figure.axes] == ["First", "Second"]
    assert [ax.get_xlim() for ax in figure.axes] == [(0, 10), (0, 20)]


def test_dot_panel_needs_one_value_per_row() -> None:
    with pytest.raises(ChartError, match="one value per row"):
        draw_dot_panels(
            Figure(),
            [DotRow("A", "burdened"), DotRow("B", "burdened")],
            [DotPanel(None, 0, 10, [summary(1.0, 50)])],
            CONFIG,
        )


# --- bubble rows ------------------------------------------------------------------


def bubble_axes(row: BubbleRow, columns: list[str]) -> Axes:
    ax = Figure().subplots()
    draw_bubble_rows(ax, columns, [row], CONFIG)
    return ax


def test_bubble_area_is_proportional_to_the_share() -> None:
    row = BubbleRow(
        "Row", "burdened", [Proportion(k=20, n=100), Proportion(k=40, n=100)]
    )
    ax = bubble_axes(row, ["A", "B"])
    areas = [float(collection.get_sizes()[0]) for collection in ax.collections]
    assert areas[1] == pytest.approx(2 * areas[0])
    assert {"20\u00a0%", "40\u00a0%"} <= set(texts(ax))


@pytest.mark.parametrize("k", [1, 2, 3, 4])
def test_bubble_of_one_to_four_leaves_the_mark_out_and_shows_the_label(k: int) -> None:
    row = BubbleRow("Row", "burdened", [Proportion(k=k, n=80)])
    ax = bubble_axes(row, ["A"])
    assert dot_count(ax) == 0
    assert "<5" in texts(ax)
    assert str(k) not in texts(ax)
    assert not any("%" in text for text in texts(ax))


def test_bubble_of_zero_shows_a_true_zero_without_mark() -> None:
    ax = bubble_axes(BubbleRow("Row", "burdened", [Proportion(k=0, n=80)]), ["A"])
    assert dot_count(ax) == 0
    assert "0" in texts(ax)


def test_bubble_row_below_ten_shows_dashes_only() -> None:
    row = BubbleRow("Row", "burdened", [Proportion(k=3, n=9), Proportion(k=0, n=9)])
    ax = bubble_axes(row, ["A", "B"])
    assert dot_count(ax) == 0
    assert texts(ax) == [DASH, DASH]
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Row"]  # no group size


def test_bubble_row_label_carries_the_group_size() -> None:
    row = BubbleRow("Row", "burdened", [Proportion(k=20, n=83)])
    ax = bubble_axes(row, ["A"])
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Row\n(n = 83)"]


def test_bubble_rows_need_one_value_per_column() -> None:
    with pytest.raises(ChartError, match="one value per column"):
        bubble_axes(BubbleRow("Row", "burdened", [Proportion(k=20, n=83)]), ["A", "B"])


def test_column_groups_must_lie_within_the_columns() -> None:
    ax = Figure().subplots()
    row = BubbleRow("Row", "burdened", [Proportion(k=20, n=83)])
    with pytest.raises(ChartError, match="column group"):
        draw_bubble_rows(ax, ["A"], [row], CONFIG, groups=[ColumnGroup("G", 0, 1)])
