"""Links in the bibliography: the visible text stays, addresses become clickable."""

from __future__ import annotations

import pytest

from spot_report.present.links import linked


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("No address & <b>", "No address &amp; &lt;b&gt;"),
        (
            "Title. https://doi.org/10.1000/a-b_c(1)2.",
            'Title. <a href="https://doi.org/10.1000/a-b_c(1)2">'
            "https://doi.org/10.1000/a-b_c(1)2</a>.",
        ),
        (
            "(see https://example.org/x?a=1&b=2)",
            '(see <a href="https://example.org/x?a=1&amp;b=2">'
            "https://example.org/x?a=1&amp;b=2</a>)",
        ),
        (
            "https://example.org/1 and https://example.org/2 (accessed)",
            '<a href="https://example.org/1">https://example.org/1</a> and '
            '<a href="https://example.org/2">https://example.org/2</a> (accessed)',
        ),
        (
            "doi:10.1000/182, doi.org/10.1000/183",
            '<a href="https://doi.org/10.1000/182">doi:10.1000/182</a>, '
            '<a href="https://doi.org/10.1000/183">doi.org/10.1000/183</a>',
        ),
    ],
)
def test_linked(text: str, expected: str) -> None:
    assert linked(text) == expected
