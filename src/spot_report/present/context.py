"""The template context of the report (minimal version, roadmap R28).

``build_context`` turns the inputs of a run into the dictionary the templates read: the
layout variables of ``templates/base.html``, the cover, the table of contents and the
chapter list. It only formats and decides; it reads no files except through the
design tokens and the content pack paths it is given, and it renders nothing.

This is the small version that the first report needs (cover, table of contents and one
placeholder chapter). Roadmap R29 extends it into the full context (metrics, references,
rules, labels, configuration) and moves the chapter list into the report definition
(``reports/initial.py``).

Words: no report text is written here. Everything a reader sees comes from the content
pack: the section ``REPORT`` of ``labels.yaml`` (documented at
:func:`load_report_text`), the other labels and the templates of the pack. Numbers that
reach the context pass through ``present/privacy.py`` and ``present/formatting.py``.

Context keys (all always present; ``None`` or an empty string where nothing applies):

``lang``, ``token_css``, ``color``, ``report_title``, ``school_name``, ``page_label``,
``of_label``, ``footer_note``, ``assets_url``
    the variables of ``templates/base.html``; ``color`` is the colour table of the
    design for inline SVG, which cannot read CSS custom properties in WeasyPrint.
``draft``
    ``True`` for ``--draft``.
``cover``
    ``variant`` (``"A"`` or ``"B"``), ``title``, ``subtitle``, ``meta`` (a list of
    ``(label, value)`` rows), ``logo_uri`` and ``logo_alt`` (``None`` without a logo),
    ``photo_uri`` (variant B only), ``draft_pill`` and ``draft_tagline``.
``toc_title``, ``draft_placeholder``
    the heading of the table of contents; the text that replaces the content of a
    chapter that needs the wishes file in a draft.
``chapters``
    one entry per chapter: ``key``, ``number``, ``id``, ``title``, ``template`` and
    ``shows_wishes``.
``wishes``
    ``None`` (draft, or no wishes file) or ``categories``: the wish categories with at
    least 5 mentions, each with ``key``, ``label``, ``mentions`` (text) and ``examples``
    (only for categories whose examples may be shown).
``school``, ``wave``
    names and dates as shown (texts): ``school.name``, ``school.name_dative``,
    ``wave.label``, ``wave.fieldwork_end``, ``wave.report_date`` and
    ``wave.report_date_iso`` (``YYYY-MM-DD``, for the document metadata).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from spot_report.contentpack import (
    ContentPackError,
    CoverVariant,
    Labels,
    PackConfig,
    SchoolConfig,
    resolve_cover,
)
from spot_report.contentpack.fields import FieldChecker
from spot_report.ingest.wishes import Wishes
from spot_report.present.design import DesignTokens, load_design, render_token_css
from spot_report.present.formatting import format_count, format_date
from spot_report.present.privacy import ranked_list_entries, wish_examples_allowed

__all__ = [
    "INITIAL_CHAPTERS",
    "ChapterSpec",
    "ReportText",
    "build_context",
    "load_report_text",
]

LABELS_FILE = "labels.yaml"
REPORT_SECTION = "REPORT"
MONTHS_SECTION = "MONTHS"

_TEXT_KEYS = (
    "lang",
    "title",
    "subtitle",
    "school_label",
    "wave_label",
    "fieldwork_end_label",
    "report_date_label",
    "toc_title",
    "page_label",
    "of_label",
    "logo_alt",
    "draft_pill",
    "draft_tagline",
    "draft_footer_note",
    "draft_chapter_placeholder",
)


@dataclass(frozen=True)
class ChapterSpec:
    """A chapter of the report: key, template of the content pack, wishes dependence.

    ``shows_wishes`` marks a chapter that needs the wishes file; in a draft its content
    is replaced by a placeholder (ADR 0005 §3.17, Q15).
    """

    key: str
    template: str
    shows_wishes: bool = False


# Minimal chapter list of R28: one placeholder chapter that stands for the chapter with
# the wishes (chapter 8 of the report). R29 replaces it by chapters 1 to 9 and the
# appendices.
INITIAL_CHAPTERS = (ChapterSpec("wishes", "reports/initial/wishes.html", True),)


@dataclass(frozen=True)
class ReportText:
    """Section ``REPORT`` of ``labels.yaml``: words of cover, layout, draft marker."""

    lang: str
    title: str
    subtitle: str
    school_label: str
    wave_label: str
    fieldwork_end_label: str
    report_date_label: str
    toc_title: str
    page_label: str
    of_label: str
    logo_alt: str
    draft_pill: str
    draft_tagline: str
    draft_footer_note: str
    draft_chapter_placeholder: str
    months: tuple[str, ...]
    chapters: Mapping[str, str]


def load_report_text(
    labels: Labels, chapters: tuple[ChapterSpec, ...] = INITIAL_CHAPTERS
) -> ReportText:
    """Read the section ``REPORT`` of ``labels.yaml`` (``Labels.other``) and check it.

    The section is a mapping with the non-empty texts ``lang`` (document language, e.g.
    ``de-CH``), ``title`` and ``subtitle`` of the cover, ``school_label``,
    ``wave_label``, ``fieldwork_end_label`` and ``report_date_label`` (row labels of the
    cover), ``toc_title``, ``page_label`` and ``of_label`` (footer), ``logo_alt``,
    ``draft_pill`` and ``draft_tagline`` (cover marker), ``draft_footer_note`` and
    ``draft_chapter_placeholder``, and ``chapters`` (title by chapter key, one per
    chapter of the report). The month names are the separate top-level section
    ``MONTHS`` (a list of twelve names, January first), which the macros of R70 read
    too. Raises
    :class:`ContentPackError` naming file and field.
    """
    check = FieldChecker(LABELS_FILE, ContentPackError)
    if REPORT_SECTION not in labels.other:
        raise check.fail("", f"is missing the required section {REPORT_SECTION}")
    where = REPORT_SECTION
    fields = check.mapping(
        labels.other[REPORT_SECTION],
        where,
        required=(*_TEXT_KEYS, "chapters"),
    )
    texts = {key: check.text(fields[key], f"{where}.{key}") for key in _TEXT_KEYS}
    if MONTHS_SECTION not in labels.other:
        raise check.fail("", f"is missing the required section {MONTHS_SECTION}")
    months = tuple(
        check.text(name, f"{MONTHS_SECTION}[{index}]")
        for index, name in enumerate(
            check.sequence(labels.other[MONTHS_SECTION], MONTHS_SECTION)
        )
    )
    if len(months) != 12:
        raise check.fail(MONTHS_SECTION, "must have exactly 12 names")
    titles = check.mapping(
        fields["chapters"],
        f"{where}.chapters",
        required=[chapter.key for chapter in chapters],
    )
    return ReportText(
        months=months,
        chapters={
            key: check.text(titles[key], f"{where}.chapters.{key}") for key in titles
        },
        **texts,
    )


def build_context(
    *,
    school_name: str,
    school: SchoolConfig,
    wave_label: str,
    fieldwork_end: date,
    pack: PackConfig,
    labels: Labels,
    content_dir: Path,
    report_date: date,
    draft: bool,
    wishes: Wishes | None = None,
    chapters: tuple[ChapterSpec, ...] = INITIAL_CHAPTERS,
    tokens: DesignTokens | None = None,
    assets_url: str = "",
) -> dict[str, Any]:
    """Build the template context (see the module docstring for the keys).

    ``wishes`` is ignored in a draft: the draft shows a placeholder instead
    (:class:`ChapterSpec.shows_wishes`). Raises :class:`ContentPackError` if
    the section ``REPORT`` of the labels is missing or incomplete or a wish category has
    no label.
    """
    text = load_report_text(labels, chapters)
    design = load_design() if tokens is None else tokens
    cover = resolve_cover(school, content_dir)
    end_text = format_date(fieldwork_end, text.months)
    report_text = format_date(report_date, text.months)
    chapter_entries = [
        {
            "key": chapter.key,
            "number": number,
            "id": f"chap-{chapter.key}",
            "title": text.chapters[chapter.key],
            "template": chapter.template,
            "shows_wishes": chapter.shows_wishes,
        }
        for number, chapter in enumerate(chapters, start=1)
    ]
    return {
        "lang": text.lang,
        "token_css": render_token_css(design),
        "color": dict(design.color),
        "report_title": text.title,
        "school_name": school_name,
        "page_label": text.page_label,
        "of_label": text.of_label,
        "footer_note": text.draft_footer_note if draft else "",
        "assets_url": assets_url,
        "draft": draft,
        "cover": {
            "variant": cover.variant.value,
            "title": text.title,
            "subtitle": text.subtitle,
            "meta": [
                (text.school_label, school_name),
                (text.wave_label, wave_label),
                (text.fieldwork_end_label, end_text),
                (text.report_date_label, report_text),
            ],
            "logo_uri": None if pack.logo is None else pack.logo.resolve().as_uri(),
            "logo_alt": text.logo_alt,
            "photo_uri": (
                cover.photo.resolve().as_uri()
                if cover.variant is CoverVariant.B and cover.photo is not None
                else None
            ),
            "draft_pill": text.draft_pill,
            "draft_tagline": text.draft_tagline,
        },
        "toc_title": text.toc_title,
        "draft_placeholder": text.draft_chapter_placeholder,
        "chapters": chapter_entries,
        "wishes": None if draft else _wishes_context(wishes, labels),
        "school": {"name": school_name, "name_dative": school.name_dative},
        "wave": {
            "label": wave_label,
            "fieldwork_end": end_text,
            "report_date": report_text,
            "report_date_iso": report_date.isoformat(),
        },
    }


def _wishes_context(wishes: Wishes | None, labels: Labels) -> dict[str, Any] | None:
    """The wish categories to show: at least 5 mentions, examples only if allowed.

    The number of persons who wrote a text is not passed on: it may be 1 to 4 and
    would then break the small-count rule.
    """
    if wishes is None:
        return None
    missing = [c.key for c in wishes.categories if c.key not in labels.wish_categories]
    if missing:
        raise ContentPackError(
            f"labels.yaml: WISH_CATEGORIES has no entry for {len(missing)} "
            "category key(s) of the wishes file"
        )
    by_key = {category.key: category for category in wishes.categories}
    shown = ranked_list_entries((c.key, c.mentions) for c in wishes.categories)
    return {
        "categories": [
            {
                "key": key,
                "label": labels.wish_categories[key].label,
                "mentions": format_count(mentions),
                "examples": list(by_key[key].examples)
                if wish_examples_allowed(mentions)
                else [],
            }
            for key, mentions in shown
        ]
    }
