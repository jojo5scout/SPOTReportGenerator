"""HTML to PDF with WeasyPrint (architecture sections 4 and 10).

:func:`render_pdf` turns the finished HTML of a report into PDF bytes. Stylesheets,
fonts and images are resolved against ``base_url`` (the public ``templates/`` directory,
see :func:`templates_base_url`); images of the content pack are passed to the templates
as absolute ``file:`` URLs.

WeasyPrint reports problems with the stylesheet, fonts or images as log records on the
logger ``weasyprint`` (level WARNING and above). They are collected for the duration of
the call, counted and returned, so that ``build`` can write the number to
``result.json``. A document that renders with warnings is still a result; a document
that cannot be rendered raises :class:`PdfRenderError`.

The messages contain file names, CSS property names and the like, never data from the
responses: the templates only receive metrics, school and content pack data.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from weasyprint import HTML

from spot_report.render.environment import DEFAULT_TEMPLATES_DIR

__all__ = ["PdfRenderError", "PdfResult", "render_pdf", "templates_base_url"]

_LOGGER_NAME = "weasyprint"


class PdfRenderError(RuntimeError):
    """WeasyPrint could not produce a PDF. The message names the exception type only."""


@dataclass(frozen=True)
class PdfResult:
    """The PDF and the WeasyPrint warnings logged while it was rendered."""

    pdf: bytes
    warnings: tuple[str, ...]

    @property
    def warning_count(self) -> int:
        return len(self.warnings)


class _Collector(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


@contextmanager
def _collect_warnings() -> Iterator[list[str]]:
    """Collect the WARNING records of the ``weasyprint`` logger inside the block."""
    logger = logging.getLogger(_LOGGER_NAME)
    collector = _Collector()
    previous_level = logger.level
    logger.addHandler(collector)
    logger.setLevel(logging.WARNING)
    try:
        yield collector.messages
    finally:
        logger.removeHandler(collector)
        logger.setLevel(previous_level)


def templates_base_url(templates_dir: Path | None = None) -> str:
    """The ``file:`` URL of the template directory, with a trailing slash.

    ``base.html`` links ``css/fonts.css``, ``css/page.css`` and ``css/report.css``
    relative to it; the stylesheets in turn find the bundled fonts relative to
    themselves.
    """
    directory = DEFAULT_TEMPLATES_DIR if templates_dir is None else templates_dir
    return f"{directory.resolve().as_uri()}/"


def render_pdf(html: str, *, base_url: str | None = None) -> PdfResult:
    """Render ``html`` to PDF.

    ``base_url`` defaults to :func:`templates_base_url`. Raises
    :class:`PdfRenderError` if WeasyPrint fails (the cause is chained, but the message
    holds only its type).
    """
    url = templates_base_url() if base_url is None else base_url
    with _collect_warnings() as messages:
        try:
            pdf = HTML(string=html, base_url=url).write_pdf()
        except Exception as exc:
            raise PdfRenderError(
                f"WeasyPrint could not render the report ({type(exc).__name__})"
            ) from exc
    if pdf is None:  # write_pdf() returns bytes when no target is given
        raise PdfRenderError("WeasyPrint returned no document")
    return PdfResult(pdf=pdf, warnings=tuple(messages))
