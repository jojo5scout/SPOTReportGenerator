"""The definition of a report: its chapters, appendices, templates and metric needs.

Architecture section 7. A :class:`ReportDefinition` lists what a report consists of, in
order: the chapters (each with its subsections, the template of the content pack and
the metric ids it needs) and the appendices. ``reports/initial.py`` defines the initial
report; the follow-up report gets its own module later.

The definition holds **technical keys only**. Titles are words and live in the content
pack (section ``REPORT`` of ``labels.yaml``, read by ``present/context.py``). Numbers
are not stored either: chapters are numbered 1, 2, ... in order, subsections 4.1, 4.2,
... and appendices are lettered A, B, ... in order. The ids of the HTML elements are
built from the keys (never from numbers, so a chapter can move without breaking links
or the stylesheet): ``chap-<key>``, ``sec-<chapter key>-<section key>`` and
``anh-<key>``.

Templates are names inside the content pack (and, as a fallback, ``templates/``), for
example ``reports/initial/core.html``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from string import ascii_uppercase

__all__ = [
    "MAX_APPENDICES",
    "AppendixSpec",
    "ChapterSpec",
    "ReportDefinition",
    "ReportDefinitionError",
]

MAX_APPENDICES = len(ascii_uppercase)

_KEY = re.compile(r"[a-z][a-z0-9_]*")


class ReportDefinitionError(ValueError):
    """A report definition is inconsistent (a programming error, not an input error)."""


def _check_key(key: str, what: str) -> None:
    if not _KEY.fullmatch(key):
        raise ReportDefinitionError(f"{what} key {key!r} must match [a-z][a-z0-9_]*")


def _check_unique(keys: Iterable[str], what: str) -> None:
    seen: set[str] = set()
    for key in keys:
        _check_key(key, what)
        if key in seen:
            raise ReportDefinitionError(f"duplicate {what} key {key!r}")
        seen.add(key)


@dataclass(frozen=True)
class ChapterSpec:
    """A chapter: key, template, subsection keys, metric ids and wishes dependence.

    ``sections`` are the keys of the subsections that appear in the table of contents
    (``4.1``, ``4.2``, ...). ``metrics`` are the metric ids the chapter's template
    reads (the chapter tasks of stage 4 fill them in). ``needs_wishes`` marks a chapter
    that needs the wishes file; in a draft its content is replaced by a placeholder
    (ADR 0005 section 3.17).
    """

    key: str
    template: str
    sections: tuple[str, ...] = ()
    metrics: tuple[str, ...] = ()
    needs_wishes: bool = False

    def __post_init__(self) -> None:
        _check_key(self.key, "chapter")
        _check_unique(self.sections, f"section of chapter {self.key!r}")


@dataclass(frozen=True)
class AppendixSpec:
    """An appendix: key, template and the metric ids its template reads."""

    key: str
    template: str
    metrics: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _check_key(self.key, "appendix")


@dataclass(frozen=True)
class ReportDefinition:
    """The chapters and appendices of one report type, in order.

    ``template`` is the top-level template (cover, table of contents, loop over the
    chapters and appendices).
    """

    report_type: str
    chapters: tuple[ChapterSpec, ...]
    appendices: tuple[AppendixSpec, ...] = ()
    template: str = "report.html"

    def __post_init__(self) -> None:
        _check_unique((chapter.key for chapter in self.chapters), "chapter")
        _check_unique((appendix.key for appendix in self.appendices), "appendix")
        if len(self.appendices) > MAX_APPENDICES:
            raise ReportDefinitionError(
                f"at most {MAX_APPENDICES} appendices can be lettered"
            )

    @property
    def templates(self) -> tuple[str, ...]:
        """Every chapter and appendix template, in report order."""
        return (
            *(chapter.template for chapter in self.chapters),
            *(appendix.template for appendix in self.appendices),
        )

    def required_metrics(self) -> tuple[str, ...]:
        """Every metric id some chapter or appendix needs, once, in report order."""
        wanted: dict[str, None] = {}
        for part in (*self.chapters, *self.appendices):
            wanted.update(dict.fromkeys(part.metrics))
        return tuple(wanted)

    def missing_metrics(self, available: Iterable[str]) -> tuple[str, ...]:
        """The needed metric ids that are not in ``available`` (sorted)."""
        have = set(available)
        return tuple(sorted(m for m in self.required_metrics() if m not in have))
