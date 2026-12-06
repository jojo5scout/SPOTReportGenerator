"""The design test page renders without WeasyPrint warnings and embeds both fonts."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

from tools.render_test_page import main, render_test_page, render_test_page_html

EXPECTED_FONT_FAMILIES = {"Inter", "Jost"}


@pytest.fixture(scope="module")
def test_page_pdf(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[str]]:
    """Render the test page once; return the PDF and the WeasyPrint log messages."""
    output = tmp_path_factory.mktemp("test_page") / "test-page.pdf"
    messages: list[str] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            messages.append(f"{record.levelname}: {record.getMessage()}")

    logger = logging.getLogger("weasyprint")
    handler = Collector(level=logging.WARNING)
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.WARNING)
    try:
        render_test_page(output)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
    return output, messages


def page_texts(pdf: Path) -> list[str]:
    return [page.extract_text() for page in PdfReader(pdf).pages]


def embedded_fonts(pdf: Path) -> dict[str, bool]:
    """Map every font name used in the PDF to whether its font file is embedded."""
    fonts: dict[str, bool] = {}
    for page in PdfReader(pdf).pages:
        for font in page["/Resources"].get("/Font", {}).values():
            font = font.get_object()
            descendants = font.get("/DescendantFonts")
            base = descendants[0].get_object() if descendants else font
            descriptor = base["/FontDescriptor"].get_object()
            name = str(font["/BaseFont"]).split("+")[-1].lstrip("/")
            fonts[name] = any(
                key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3")
            )
    return fonts


def test_renders_without_weasyprint_warnings_or_errors(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    pdf, messages = test_page_pdf
    assert pdf.stat().st_size > 10_000
    assert messages == []


def test_both_fonts_are_embedded_and_nothing_else(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    fonts = embedded_fonts(test_page_pdf[0])
    assert all(fonts.values()), fonts
    families = {name.split("-")[0] for name in fonts}
    assert families == EXPECTED_FONT_FAMILIES, fonts
    # Every weight the CSS uses has its own face: Inter 400, 400 italic, 500, 600 and
    # Jost 500, 600, 700, 800 (no synthesised faces).
    assert len(fonts) == 8, sorted(fonts)


def test_cover_has_no_header_or_footer_and_other_pages_have_both(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    texts = page_texts(test_page_pdf[0])
    assert "Test report · Demo School" not in texts[0]
    assert "Page 1 of" not in texts[0]
    total = len(texts)
    for number, text in enumerate(texts[1:], start=2):
        assert "Test report · Demo School" in text
        assert f"Page {number} of {total}" in text
        assert "Draft with placeholder data" in text


def test_running_chapter_name_follows_the_chapter(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    texts = page_texts(test_page_pdf[0])
    assert "Table of contents" in texts[1].splitlines()[-2]
    assert any(line.endswith("Participation") for line in texts[2].splitlines())
    assert texts[3].count("Support and help-seeking") >= 2
    assert "Appendix" in texts[-1]


def test_toc_page_numbers_match_the_pages_of_the_targets(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    texts = page_texts(test_page_pdf[0])
    toc = texts[1]

    def page_of(marker: str) -> int:
        return next(i for i, t in enumerate(texts[2:], start=3) if marker in t)

    expected = {
        "Participation": page_of("Table 1:"),
        "Support and help-seeking": page_of("Table 3:"),
        "Help-seeking in the last 12 months": page_of("Table 3:"),
        "Further tables": page_of("Table E1:"),
    }
    for title, page in expected.items():
        assert re.search(rf"{re.escape(title)} {page}$", toc, re.MULTILINE), title


def test_every_element_of_the_design_is_on_the_page(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    text = "\n".join(page_texts(test_page_pdf[0]))
    for needle in (
        "KEY FINDING",
        "Table 1:",
        "Table 2:",
        "Level 3 or higher",
        "Figure 1:",
        "Placeholder callout title",
        "Draft with placeholder data",
    ):
        assert needle in text, needle


def test_command_line_writes_the_pdf(tmp_path: Path) -> None:
    output = tmp_path / "out" / "page.pdf"
    assert main([str(output), "--no-draft"]) == 0
    texts = page_texts(output)
    assert not any("Draft with placeholder data" in t for t in texts)


def test_every_chart_type_is_on_the_page_with_its_figure_box(
    test_page_pdf: tuple[Path, list[str]],
) -> None:
    text = "\n".join(page_texts(test_page_pdf[0]))
    for number in range(1, 9):
        assert f"Figure {number}:" in text, number
    html = render_test_page_html()
    assert html.count('<figure class="fig"') == 8
    assert html.count('<img src="data:image/svg+xml;base64,') == 8


def test_charts_add_no_font_to_the_pdf(test_page_pdf: tuple[Path, list[str]]) -> None:
    # The chart text is outlines, so the font list of the page is unchanged by them.
    fonts = embedded_fonts(test_page_pdf[0])
    assert {name.split("-")[0] for name in fonts} == EXPECTED_FONT_FAMILIES
