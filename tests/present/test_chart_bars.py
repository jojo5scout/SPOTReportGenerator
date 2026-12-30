"""Bar charts: rule 1 (dash), rule 2 (<5), true widths in stacked bars."""

from __future__ import annotations

import pytest
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from spot_report.metrics.types import Distribution, Proportion
from spot_report.present.charts import (
    BarItem,
    BarSeries,
    Bracket,
    ChartError,
    Segment,
    StackedRow,
    default_config,
)
from spot_report.present.charts.bars import (
    draw_grouped_bars,
    draw_horizontal_bars,
    draw_stacked_bars,
)
from spot_report.present.charts.style import ChartConfig
from spot_report.present.privacy import PrivacyConfig

DASH = "\N{EN DASH}"
CONFIG = default_config()


def new_axes() -> Axes:
    return Figure().subplots()


def texts(ax: Axes) -> list[str]:
    return [text.get_text() for text in ax.texts]


def p(k: int, n: int) -> Proportion:
    return Proportion(k=k, n=n)


def grouped(
    value: Proportion,
    inner: Proportion | None = None,
    config: ChartConfig = CONFIG,
) -> Axes:
    ax = new_axes()
    series = BarSeries(
        "Series",
        "female_light",
        [value],
        "Inner" if inner else None,
        "female_dark" if inner else None,
        [inner] if inner else None,
    )
    draw_grouped_bars(ax, ["Level 1"], [series], config)
    return ax


# --- grouped bars -----------------------------------------------------------------


def test_grouped_bar_is_drawn_with_share_label_and_group_size() -> None:
    ax = grouped(p(29, 86))
    assert len(ax.patches) == 1
    assert ax.patches[0].get_height() == pytest.approx(100 * 29 / 86)
    assert "34\u00a0%" in texts(ax)
    assert "n = 86" in texts(ax)


def test_group_below_ten_shows_a_dash_and_no_bar_or_group_size() -> None:
    ax = grouped(p(5, 9))
    assert not ax.patches
    assert texts(ax) == [DASH]


def test_group_of_exactly_ten_is_shown() -> None:
    ax = grouped(p(6, 10))
    assert len(ax.patches) == 1
    assert "60\u00a0%" in texts(ax)


def test_minimum_group_size_of_the_configuration_applies() -> None:
    config = ChartConfig(style=CONFIG.style, privacy=PrivacyConfig(min_group_size=12))
    assert texts(grouped(p(5, 11), config=config)) == [DASH]
    assert len(grouped(p(5, 12), config=config).patches) == 1


@pytest.mark.parametrize("k", [1, 2, 3, 4])
def test_grouped_bar_of_one_to_four_leaves_the_mark_out_and_shows_the_label(
    k: int,
) -> None:
    ax = grouped(p(k, 59))
    assert not ax.patches  # no bar
    labels = texts(ax)
    assert "<5" in labels
    assert str(k) not in labels  # the exact count is never shown
    assert not any("%" in label for label in labels)


def test_grouped_bar_of_zero_shows_a_true_zero_without_bar() -> None:
    ax = grouped(p(0, 59))
    assert not ax.patches
    assert "0" in texts(ax)


def test_grouped_bar_of_five_is_drawn() -> None:
    ax = grouped(p(5, 59))
    assert len(ax.patches) == 1
    assert "8\u00a0%" in texts(ax)


def test_inner_bar_follows_the_same_rule() -> None:
    ax = grouped(p(29, 86), p(3, 86))
    assert len(ax.patches) == 1  # outer only; the inner count of 3 has no bar
    assert "<5" in texts(ax)
    ax = grouped(p(29, 86), p(20, 86))
    assert len(ax.patches) == 2
    assert "23\u00a0%" in texts(ax)


def test_hidden_outer_group_hides_the_inner_bar_too() -> None:
    ax = grouped(p(5, 9), p(3, 9))
    assert not ax.patches
    assert texts(ax) == [DASH]


def test_series_must_have_one_value_per_category() -> None:
    with pytest.raises(ChartError, match="one value per category"):
        draw_grouped_bars(
            new_axes(),
            ["A", "B"],
            [BarSeries("S", "burdened", [p(1, 20)])],
            CONFIG,
        )


def test_unknown_series_colour_is_an_error() -> None:
    with pytest.raises(ChartError, match="unknown chart colour"):
        draw_grouped_bars(
            new_axes(), ["A"], [BarSeries("S", "teal", [p(10, 20)])], CONFIG
        )


# --- stacked 100 % bars -----------------------------------------------------------

SEGMENTS = [
    Segment("A", "help_no"),
    Segment("B", "help_noans"),
    Segment("C", "help_yes"),
]


def stacked(*rows: StackedRow, config: ChartConfig = CONFIG) -> Axes:
    ax = new_axes()
    draw_stacked_bars(ax, rows, SEGMENTS, config)
    return ax


def widths(ax: Axes) -> list[float]:
    return [patch.get_width() for patch in ax.patches]


def test_stacked_segments_add_up_to_100_with_percent_labels() -> None:
    ax = stacked(StackedRow("Row", (50, 20, 30), 100))
    assert widths(ax) == pytest.approx([50, 20, 30])
    assert {"50\u00a0%", "20\u00a0%", "30\u00a0%"} <= set(texts(ax))


@pytest.mark.parametrize("k", [1, 2, 3, 4])
def test_stacked_segment_of_one_to_four_keeps_its_true_width_and_reads_less_than_5(
    k: int,
) -> None:
    ax = stacked(StackedRow("Row", (k, 100 - k - 40, 40), 100))
    assert widths(ax)[0] == pytest.approx(float(k))  # true width
    assert sum(widths(ax)) == pytest.approx(100)  # the bar still adds up to 100 %
    labels = texts(ax)
    assert "<5" in labels
    assert str(k) not in labels
    assert f"{k}\u00a0%" not in labels


def test_stacked_small_segment_in_a_wide_enough_bar_is_labelled_inline() -> None:
    ax = stacked(StackedRow("Row", (4, 6, 10), 20))  # 4 of 20 is 20 % wide
    assert widths(ax)[0] == pytest.approx(20.0)
    assert "<5" in texts(ax)
    assert "30\u00a0%" in texts(ax)


def test_stacked_zero_segment_is_not_drawn() -> None:
    ax = stacked(StackedRow("Row", (0, 40, 60), 100))
    assert widths(ax) == pytest.approx([40, 60])


def test_stacked_share_below_one_percent_reads_less_than_one_percent() -> None:
    ax = stacked(StackedRow("Row", (5, 600, 495), 1100))  # 0.45 %
    assert "<1\u00a0%" in texts(ax)


def test_stacked_group_below_ten_shows_a_dash_and_no_group_size() -> None:
    ax = stacked(StackedRow("Row", (3, 2, 4), 9))
    assert not ax.patches
    assert texts(ax) == [DASH]
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Row"]


def test_stacked_row_label_carries_the_group_size() -> None:
    ax = stacked(StackedRow("Row", (50, 20, 30), 100))
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Row\n(n = 100)"]


def test_stacked_bracket_label_follows_rule_two() -> None:
    row = StackedRow("Row", (4, 10, 86), 100, Bracket("Absent", 1))
    ax = stacked(row)
    assert "Absent: <5" in texts(ax)
    row = StackedRow("Row", (10, 10, 80), 100, Bracket("Absent", 2))
    assert "Absent: 20\u00a0%" in texts(stacked(row))


def test_stacked_row_counts_must_add_up_to_n() -> None:
    with pytest.raises(ChartError, match="add up to 99, expected n = 100"):
        StackedRow("Row", (50, 20, 29), 100)
    with pytest.raises(ChartError, match="non-negative integers"):
        StackedRow("Row", (50, -20, 70), 100)
    with pytest.raises(ChartError, match="bracket"):
        StackedRow("Row", (50, 20, 30), 100, Bracket("Absent", 4))


def test_stacked_rows_need_one_count_per_segment() -> None:
    with pytest.raises(ChartError, match="one count per segment"):
        stacked(StackedRow("Row", (50, 50), 100))


def test_row_from_distribution_follows_the_given_category_order() -> None:
    distribution = Distribution(("HJA", "HNEIN", "HNOAN"), (43, 13, 1))
    row = StackedRow.from_distribution("Row", distribution, ("HNEIN", "HNOAN", "HJA"))
    assert row.counts == (13, 1, 43)
    assert row.n == 57
    with pytest.raises(ChartError, match="categories of the distribution"):
        StackedRow.from_distribution("Row", distribution, ("HJA", "HNEIN"))


# --- horizontal bars --------------------------------------------------------------


def hbars(*counts: int) -> Axes:
    ax = new_axes()
    items = [BarItem(f"Topic {i}", count) for i, count in enumerate(counts)]
    draw_horizontal_bars(ax, items, CONFIG)
    return ax


def test_horizontal_bar_counts_and_marks() -> None:
    ax = hbars(42, 5, 4, 1, 0)
    assert widths(ax) == pytest.approx([42, 5])  # 4, 1 and 0 have no bar
    labels = texts(ax)
    assert labels.count("<5") == 2
    assert "42" in labels
    assert "0" in labels
    assert "4" not in labels
    assert "1" not in labels


def test_horizontal_bars_list_the_first_item_on_top() -> None:
    ax = hbars(3, 20)
    top_to_bottom = [t.get_text() for t in reversed(ax.get_yticklabels())]
    assert top_to_bottom == ["Topic 0", "Topic 1"]


def test_horizontal_bar_counts_must_not_be_negative() -> None:
    with pytest.raises(ChartError):
        draw_horizontal_bars(new_axes(), [BarItem("A", -1)], CONFIG)
