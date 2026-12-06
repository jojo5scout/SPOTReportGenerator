"""The chart review sheet: colour maths, palette flags, and the sheet itself."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from pypdf import PdfReader

from spot_report.present.charts import default_config
from tools.chart_review import (
    GREYSCALE_MIN_RATIO,
    NEIGHBOURS,
    build_figures,
    compute_review_metrics,
    contrast_ratio,
    grey_hex,
    pair_rows,
    palette_rows,
    relative_luminance,
    render_review,
)

ENVIRONMENT_HINT = "Using fontTools instead of HarfBuzz-Subset"
RESPONSES = Path(__file__).resolve().parents[1] / "fixtures/synthetic_2026_2_600.csv"


def test_contrast_ratio_matches_the_wcag_reference_values() -> None:
    assert contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)
    assert contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)
    assert contrast_ratio("#000000", "#FFFFFF") == contrast_ratio("#FFFFFF", "#000000")


def test_relative_luminance_of_pure_colours() -> None:
    assert relative_luminance("#000000") == 0.0
    assert relative_luminance("#FFFFFF") == pytest.approx(1.0)
    assert relative_luminance("#FF0000") == pytest.approx(0.2126)


def test_grey_hex_is_neutral_and_keeps_white_and_black() -> None:
    assert grey_hex("#FFFFFF") == "#FFFFFF"
    assert grey_hex("#000000") == "#000000"
    grey = grey_hex("#C0603A")
    assert grey[1:3] == grey[3:5] == grey[5:7]


def test_palette_table_has_every_colour_and_flags_close_greys() -> None:
    colors = {"light": "#DDDDDD", "lighter": "#E0E0E0", "dark": "#222222"}
    rows = {row.name: row for row in palette_rows(colors)}
    assert set(rows) == set(colors)
    assert rows["dark"].vs_white > 10
    # No pair of these names is a neighbour pair, so nothing is flagged.
    assert not any(row.grey_flag for row in rows.values())


def test_neighbouring_pairs_are_flagged_exactly_below_the_luminance_ratio() -> None:
    # The palette is Johannes's choice; the sheet reports what is hard to tell apart.
    colors = dict(default_config().style.colors)
    rows = pair_rows(colors)
    assert {(first, second) for first, second, *_ in rows} == set(NEIGHBOURS)
    for first, second, ratio, hard in rows:
        assert ratio == contrast_ratio(colors[first], colors[second])
        assert hard == (ratio < GREYSCALE_MIN_RATIO), (first, second)


def test_a_close_pair_is_flagged() -> None:
    colors = dict(default_config().style.colors)
    colors["male_light"] = colors["female_light"]
    flagged = {(a, b) for a, b, _, hard in pair_rows(colors) if hard}
    assert ("female_light", "male_light") in flagged


def test_the_eight_figures_are_built_from_the_fixture_metrics() -> None:
    metrics = compute_review_metrics(RESPONSES)
    figures = build_figures(metrics, default_config())
    assert [figure.number for figure in figures] == list(range(1, 9))
    for figure in figures:
        assert figure.svg.startswith("<?xml")


def test_the_review_sheet_renders_without_weasyprint_warnings(
    tmp_path: Path,
) -> None:
    messages: list[str] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            if ENVIRONMENT_HINT not in record.getMessage():
                messages.append(record.getMessage())

    logger = logging.getLogger("weasyprint")
    handler = Collector(level=logging.WARNING)
    previous = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.WARNING)
    try:
        output = tmp_path / "figures.pdf"
        render_review(output, RESPONSES)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)
    assert messages == []
    pages = [page.extract_text() for page in PdfReader(output).pages]
    assert "figures 1 to 8" in pages[0]  # page 1: all eight figures
    for number in range(1, 9):
        assert f"Figure {number}:" in pages[0]
    assert "Palette" in pages[-1]
