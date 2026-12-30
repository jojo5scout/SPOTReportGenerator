"""Measured layout rules of ``report.css`` that the full pass fixed (R38)."""

from __future__ import annotations

from collections.abc import Iterator

from weasyprint import HTML
from weasyprint.formatting_structure.boxes import Box

from spot_report.render.pdf import templates_base_url

PAGE = "@page { size: A4; margin: 24mm 20mm 22mm; }"


def boxes(body: str) -> Iterator[Box]:
    """All layout boxes of the first page of ``body`` with the report stylesheet."""
    html = (
        '<!doctype html><html lang="de"><head>'
        '<link rel="stylesheet" href="css/fonts.css">'
        '<link rel="stylesheet" href="css/report.css">'
        f"<style>:root {{ --space-xs: 4pt; --space-sm: 6pt; --space-md: 9pt;"
        f" --space-lg: 12pt; --space-xl: 18pt; }} {PAGE}</style></head>"
        f"<body>{body}</body></html>"
    )
    document = HTML(string=html, base_url=templates_base_url()).render()

    def walk(box: Box) -> Iterator[Box]:
        yield box
        for child in getattr(box, "children", ()):
            yield from walk(child)

    return walk(document.pages[0]._page_box)


def test_the_wishes_table_stays_inside_the_text_area() -> None:
    cells = "".join(f"<th>Column {i}</th>" for i in range(4))
    row = "".join(f"<td>{'word ' * 30}</td>" for _ in range(4))
    found = list(
        boxes(
            '<table class="data wide" id="tab-wishes">'
            f"<thead><tr>{cells}</tr></thead><tbody><tr>{row}</tr></tbody></table>"
        )
    )
    page = found[0]
    table = next(box for box in found if type(box).__name__ == "TableBox")
    assert table.width <= page.width + 0.5


def test_the_table_before_the_call_box_has_less_space_around_it() -> None:
    table = '<div class="table-block keep"><table class="data" id="{}"></table></div>'
    found = boxes(table.format("tab-item9") + table.format("tab-other"))
    item9, other = (
        box
        for box in found
        if type(box).__name__ == "BlockBox"
        and box.element is not None
        and "table-block" in (box.element.get("class") or "")
    )
    assert item9.margin_top < other.margin_top
    assert item9.margin_bottom < other.margin_bottom
