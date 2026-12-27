"""Clickable URLs and DOIs in the bibliography.

The citations of ``references.yaml`` are plain texts. :func:`linked` turns the web
addresses in them into links; the visible text does not change (nor does its look, see
``.refs a`` in ``templates/css/report.css``).
"""

from __future__ import annotations

import re

from markupsafe import Markup, escape

__all__ = ["linked"]

#: A web address, or a DOI written as ``doi:10.…`` or ``doi.org/10.…``.
_ADDRESS = re.compile(
    r"https?://[^\s<>\"]+|(?:dx\.)?doi\.org/10\.[^\s<>\"]+|doi:\s?10\.\d+/[^\s<>\"]+",
    re.IGNORECASE,
)
#: Marks that end a sentence or a quotation, not an address.
_SENTENCE_MARKS = ".,;:!?'\u00ab\u00bb\u201c\u201d\u2019"
_DOI_PREFIX = re.compile(r"doi:\s?", re.IGNORECASE)


def _trimmed(address: str) -> str:
    """The address without the punctuation of the sentence around it."""
    while address:
        last = address[-1]
        if last in _SENTENCE_MARKS or (
            last in ")]" and address.count(last) > address.count("(["[last == "]"])
        ):
            address = address[:-1]
        else:
            break
    return address


def _target(address: str) -> str:
    if address.lower().startswith(("http://", "https://")):
        return address
    if address.lower().startswith("doi:"):
        return f"https://doi.org/{_DOI_PREFIX.sub('', address, count=1)}"
    return f"https://{address}"


def linked(text: str) -> Markup:
    """``text`` as escaped HTML with its web addresses and DOIs as links."""
    parts: list[Markup] = []
    position = 0
    for match in _ADDRESS.finditer(text):
        address = _trimmed(match.group())
        end = match.start() + len(address)
        parts.append(escape(text[position : match.start()]))
        parts.append(Markup('<a href="{}">{}</a>').format(_target(address), address))
        position = end
    parts.append(escape(text[position:]))
    return Markup("").join(parts)
