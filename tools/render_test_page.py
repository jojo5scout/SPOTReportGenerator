"""Render the design test page to a PDF (R24).

    uv run python tools/render_test_page.py <output.pdf> [--no-draft]

The page (``tools/test_page/``) has English placeholder words and made-up numbers; it
shows every element of the design and is what Johannes reviews. It uses Jinja2 and
WeasyPrint directly; the report renderer (R25, R28) is separate.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from weasyprint import HTML

from spot_report.present.charts import default_config, svg_data_uri
from spot_report.present.charts.samples import sample_chart
from spot_report.present.design import (
    TEMPLATES_DIR,
    load_design,
    render_token_css,
)

TEST_PAGE_DIR = Path(__file__).resolve().parent / "test_page"


def load_placeholder_data() -> dict[str, Any]:
    with (TEST_PAGE_DIR / "data.yaml").open(encoding="utf-8") as handle:
        data: dict[str, Any] = yaml.safe_load(handle)
    return data


def render_test_page_html(*, draft: bool = True) -> str:
    """Return the test page as HTML (stylesheets are linked relative to templates/)."""
    environment = Environment(
        loader=FileSystemLoader([TEST_PAGE_DIR, TEMPLATES_DIR]),
        autoescape=True,
        undefined=StrictUndefined,
    )
    context = load_placeholder_data()
    tokens = load_design()
    context["token_css"] = render_token_css(tokens)
    # Inline SVG cannot read CSS custom properties in WeasyPrint: pass the colours.
    context["color"] = dict(tokens.color)
    context["draft"] = draft
    # Charts: SVG with outlined glyphs, so they need no font and add none to the PDF.
    config = default_config(tokens)
    for figure in context["figures"]:
        figure["svg_uri"] = svg_data_uri(sample_chart(figure["kind"], config))
    if not draft:
        context["footer_note"] = ""
    return environment.get_template("test_page.html").render(context)


def render_test_page(output: Path, *, draft: bool = True) -> None:
    """Render the test page to ``output`` (a PDF file)."""
    html = render_test_page_html(draft=draft)
    output.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=f"{TEMPLATES_DIR.as_uri()}/").write_pdf(output)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, help="PDF file to write")
    parser.add_argument(
        "--no-draft", action="store_true", help="leave out the draft marker"
    )
    args = parser.parse_args(argv)
    render_test_page(args.output, draft=not args.no_draft)
    return 0


if __name__ == "__main__":
    sys.exit(main())
