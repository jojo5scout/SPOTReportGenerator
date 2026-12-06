"""``render_pdf``: PDF bytes, base URL, collected WeasyPrint warnings, errors (R28)."""

from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest
from pypdf import PdfReader

from spot_report.render import pdf as pdf_module
from spot_report.render.environment import DEFAULT_TEMPLATES_DIR
from spot_report.render.pdf import PdfRenderError, render_pdf, templates_base_url

SIMPLE = "<!doctype html><html><body><p>Plain text</p></body></html>"


def test_renders_a_pdf_without_warnings() -> None:
    result = render_pdf(SIMPLE)
    assert result.pdf.startswith(b"%PDF")
    assert result.warnings == ()
    assert result.warning_count == 0
    page = PdfReader(io.BytesIO(result.pdf)).pages[0]
    assert "Plain text" in page.extract_text()


def test_warnings_are_collected_and_counted() -> None:
    html = SIMPLE.replace("<body>", "<style>p { no-such-property: 1; }</style><body>")
    result = render_pdf(html)
    assert result.warning_count == len(result.warnings) >= 1
    assert any("no-such-property" in message for message in result.warnings)


def test_a_missing_stylesheet_is_a_warning(tmp_path: Path) -> None:
    html = SIMPLE.replace("<body>", '<link rel="stylesheet" href="missing.css"><body>')
    result = render_pdf(html, base_url=f"{tmp_path.as_uri()}/")
    assert result.warning_count >= 1


def test_relative_stylesheets_resolve_against_the_base_url(tmp_path: Path) -> None:
    (tmp_path / "page.css").write_text("@page { size: 100mm 50mm; }", encoding="utf-8")
    html = SIMPLE.replace("<body>", '<link rel="stylesheet" href="page.css"><body>')
    result = render_pdf(html, base_url=f"{tmp_path.as_uri()}/")
    assert result.warnings == ()
    box = PdfReader(io.BytesIO(result.pdf)).pages[0].mediabox
    assert round(float(box.width) / 72 * 25.4) == 100
    assert round(float(box.height) / 72 * 25.4) == 50


def test_default_base_url_is_the_template_directory() -> None:
    url = templates_base_url()
    assert url.startswith("file://")
    assert url.endswith("/templates/")
    assert templates_base_url(DEFAULT_TEMPLATES_DIR) == url
    html = SIMPLE.replace(
        "<body>", '<link rel="stylesheet" href="css/fonts.css"><body>'
    )
    assert render_pdf(html).warnings == ()


def test_collection_restores_the_logger() -> None:
    logger = logging.getLogger("weasyprint")
    handlers, level = list(logger.handlers), logger.level
    render_pdf(SIMPLE)
    assert logger.handlers == handlers
    assert logger.level == level


def test_a_second_render_does_not_see_the_warnings_of_the_first() -> None:
    bad = SIMPLE.replace("<body>", "<style>p { no-such-property: 1; }</style><body>")
    assert render_pdf(bad).warning_count >= 1
    assert render_pdf(SIMPLE).warnings == ()


def test_failure_raises_pdf_render_error_with_the_type_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Failing:
        def __init__(self, **kwargs: object) -> None:
            raise ValueError("SECRETVALUE")

    monkeypatch.setattr(pdf_module, "HTML", Failing)
    with pytest.raises(PdfRenderError) as excinfo:
        render_pdf(SIMPLE)
    assert "ValueError" in str(excinfo.value)
    assert "SECRETVALUE" not in str(excinfo.value)
