"""The template context of the report (roadmap R29, ADR 0005 appendix A.5).

:func:`build_context` turns the loaded inputs of a run into the one dictionary that
every template of the report reads: the cover and layout variables of
``templates/base.html``, the chapter structure, and the data of A.5 and of the macros
(``present/macro_context.py``). It is built once, so the chapter tasks of stage 4 only
write templates. It formats and decides; it renders nothing and loads nothing: the
loading of the content pack, the manifest and the metrics stays in ``build.py``. (The
design tokens and the cover choice read the design file and look for the cover photo;
a test can pass ``tokens``.)

Words: no report text is written here. Everything a reader sees comes from the content
pack: the section ``REPORT`` of ``labels.yaml`` (documented at
:func:`load_report_text`), the other labels and the templates of the pack. Numbers that
reach the context pass through ``present/privacy.py`` and ``present/formatting.py``.

Context keys (all always present; ``None`` or an empty value where nothing applies)

Data (A.5 and the macros of R70)
    ``metrics`` and ``m``
        the ``MetricSet`` of the wave; the same object under both names.
    ``school``
        ``name``, ``name_dative``, ``canton`` (the key), ``canton_name`` (the canton's
        ``name``, default the key), ``school_psychology``,
        ``school_psychology_item_text``, ``school_social_work``,
        ``school_psychology_contact``, ``school_social_work_contact``, ``cover_photo``
        (file name or ``None``), ``enrolment`` (level code to number),
        ``enrolment_total``, ``fieldwork_description`` (of the wave) and
        ``specialist_services`` (the canton's services, replaced or extended by the
        school's; entries with ``name``, ``scope`` and ``contact``).
    ``wave``
        ``label``, ``fieldwork_start`` (text, ``None`` if the manifest has none),
        ``fieldwork_end`` and ``report_date`` (texts as shown), ``report_date_iso``
        (``YYYY-MM-DD``, for the document metadata), ``questionnaire_version`` and
        ``incomplete`` (number of unfinished questionnaires from the manifest, or
        ``None``; a count of 1 to 4 must not be printed as is).
    ``contact``
        ``name`` and ``email`` (``pack.yaml``).
    ``references``
        the loaded ``References`` (the macros ``ref_pct`` and ``bibliography`` read it);
        ``ref`` is the template's view: the reference values by key plus
        ``appendix_rows`` and ``bibliography``.
    ``wishes``
        ``None`` (draft, or no wishes file) or ``categories``: the wish categories with
        at least 5 mentions, each with ``key``, ``label``, ``meaning``, ``mentions``
        (text) and ``examples`` (only for categories whose examples may be shown). The
        number of persons who wrote a text and the total of mentions are not passed on:
        they can be 1 to 4.
    ``rules``
        the comparison thresholds (``present/rules.py``, R69).
    ``labels``
        the loaded ``Labels``.
    ``privacy``, ``number_format``
        the ``PrivacyConfig`` and ``NumberFormat`` the macros use.
    ``config``
        ``min_group_size`` (the minimum group size of rule 1).
    ``figures``
        figure key to SVG markup (``present/figures.py``, drawn by the build). A key
        without an entry makes ``figure()`` raise; figure 8 has none in a draft or
        without a wishes file.
    ``draft``
        ``True`` for ``--draft``.
    ``sample``
        ``True`` for ``--sample`` (a report with invented data).

Layout and structure
    ``lang``, ``token_css``, ``color``, ``report_title``, ``school_name``,
    ``page_label``, ``of_label``, ``footer_note``, ``sample_label``, ``assets_url``
        the variables of ``templates/base.html``; ``sample_label`` (running header) is
        empty unless ``sample`` is set; ``color`` is the colour table of the
        design for inline SVG, which cannot read CSS custom properties in WeasyPrint.
    ``cover``
        ``variant`` (``"A"`` or ``"B"``), ``title``, ``subtitle``, ``meta`` (a list of
        ``(label, value)`` rows, used unless the content pack has the template
        ``meta_template``, ``reports/<type>/cover_meta.html``, which writes the rows
        itself with the macros), ``logo_uri`` and ``logo_alt`` (``None`` without a
        logo), ``photo_uri`` (variant B only), ``draft_pill``, ``draft_tagline`` and
        ``sample_notice`` (empty unless ``sample`` is set).
    ``toc_title``, ``draft_placeholder``
        the heading of the table of contents; the text that replaces the content of a
        chapter that needs the wishes file in a draft.
    ``chapters``
        one entry per chapter: ``key``, ``number``, ``number_label`` (two digits),
        ``id`` (``chap-<key>``), ``title``, ``template``, ``shows_wishes`` and
        ``sections`` (entries ``key``, ``number`` such as ``"4.1"``, ``id``
        ``sec-<chapter key>-<section key>`` and ``title``).
    ``appendices``, ``appendix_title``, ``appendix_range``
        one entry per appendix (``key``, ``letter``, ``id`` ``anh-<key>``, ``title``,
        ``template``), the heading of the appendix part and the range of its letters.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from spot_report.contentpack import (
    CantonConfig,
    ContentPackError,
    CoverVariant,
    Labels,
    PackConfig,
    References,
    SchoolConfig,
    WaveConfig,
    resolve_cover,
    resolve_specialist_services,
)
from spot_report.contentpack.fields import FieldChecker
from spot_report.ingest.manifest import Manifest
from spot_report.ingest.wishes import Wishes
from spot_report.metrics.types import MetricSet
from spot_report.present.design import DesignTokens, load_design, render_token_css
from spot_report.present.formatting import (
    DEFAULT_FORMAT,
    NumberFormat,
    format_date,
)
from spot_report.present.macro_values import RawNumber, count_label
from spot_report.present.privacy import (
    PrivacyConfig,
    wish_examples_allowed,
    wish_order,
)
from spot_report.present.rules import RULES
from spot_report.reports.base import ReportDefinition
from spot_report.reports.initial import INITIAL_REPORT

__all__ = [
    "CONTEXT_KEYS",
    "ReportText",
    "build_context",
    "load_report_text",
]

LABELS_FILE = "labels.yaml"
REPORT_SECTION = "REPORT"
MONTHS_SECTION = "MONTHS"

#: Every top-level key of the context (the test of A.5 compares against this list).
CONTEXT_KEYS: tuple[str, ...] = (
    "metrics",
    "m",
    "school",
    "wave",
    "contact",
    "references",
    "ref",
    "wishes",
    "rules",
    "labels",
    "privacy",
    "number_format",
    "config",
    "figures",
    "draft",
    "sample",
    "lang",
    "token_css",
    "color",
    "report_title",
    "school_name",
    "page_label",
    "of_label",
    "footer_note",
    "sample_label",
    "assets_url",
    "cover",
    "toc_title",
    "draft_placeholder",
    "chapters",
    "appendices",
    "appendix_title",
    "appendix_range",
)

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
    "appendix_title",
)
# Only needed for ``--sample``, so a content pack may leave them out.
_SAMPLE_KEYS = ("sample_label", "sample_notice")

_EN_DASH = "\u2013"


@dataclass(frozen=True)
class ReportText:
    """Section ``REPORT`` of ``labels.yaml``: cover, layout, draft marker, headings."""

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
    appendix_title: str
    months: tuple[str, ...]
    chapters: Mapping[str, str]
    sections: Mapping[str, Mapping[str, str]]
    appendices: Mapping[str, str]
    sample_label: str = ""
    sample_notice: str = ""


def load_report_text(
    labels: Labels,
    definition: ReportDefinition = INITIAL_REPORT,
    *,
    sample: bool = False,
) -> ReportText:
    """Read the section ``REPORT`` of ``labels.yaml`` (``Labels.other``) and check it.

    The section is a mapping with the non-empty texts ``lang`` (document language, e.g.
    ``de-CH``), ``title`` and ``subtitle`` of the cover, ``school_label``,
    ``wave_label``, ``fieldwork_end_label`` and ``report_date_label`` (row labels of the
    cover), ``toc_title``, ``page_label`` and ``of_label`` (footer), ``logo_alt``,
    ``draft_pill`` and ``draft_tagline`` (cover marker), ``draft_footer_note`` and
    ``draft_chapter_placeholder``, ``appendix_title`` (heading of the appendix part),
    and the headings of the definition: ``chapters`` (title by chapter key),
    ``sections`` (by chapter key, then section key; only chapters that have sections)
    and ``appendices`` (title by appendix key). The month names are the separate
    top-level section ``MONTHS`` (a list of twelve names, January first), which the
    macros of R70 read too. ``sample_label`` (running header) and ``sample_notice``
    (cover) are the words of a sample report; they are required only if ``sample`` is
    set and may be missing otherwise. Raises :class:`ContentPackError` naming file
    and field.
    """
    check = FieldChecker(LABELS_FILE, ContentPackError)
    if REPORT_SECTION not in labels.other:
        raise check.fail("", f"is missing the required section {REPORT_SECTION}")
    where = REPORT_SECTION
    fields = check.mapping(
        labels.other[REPORT_SECTION],
        where,
        required=(
            *_TEXT_KEYS,
            *(_SAMPLE_KEYS if sample else ()),
            "chapters",
            "sections",
            "appendices",
        ),
        optional=_SAMPLE_KEYS,
    )
    texts = {
        key: check.text(fields[key], f"{where}.{key}")
        for key in (*_TEXT_KEYS, *_SAMPLE_KEYS)
        if key in fields
    }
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
    chapters = check.mapping(
        fields["chapters"],
        f"{where}.chapters",
        required=[chapter.key for chapter in definition.chapters],
    )
    with_sections = [c for c in definition.chapters if c.sections]
    sections = check.mapping(
        fields["sections"],
        f"{where}.sections",
        required=[chapter.key for chapter in with_sections],
    )
    appendices = check.mapping(
        fields["appendices"],
        f"{where}.appendices",
        required=[appendix.key for appendix in definition.appendices],
    )
    return ReportText(
        months=months,
        chapters={
            key: check.text(chapters[key], f"{where}.chapters.{key}")
            for key in chapters
        },
        sections={
            chapter.key: {
                key: check.text(titles[key], f"{where}.sections.{chapter.key}.{key}")
                for key in titles
            }
            for chapter in with_sections
            for titles in (
                check.mapping(
                    sections[chapter.key],
                    f"{where}.sections.{chapter.key}",
                    required=chapter.sections,
                ),
            )
        },
        appendices={
            key: check.text(appendices[key], f"{where}.appendices.{key}")
            for key in appendices
        },
        **texts,
    )


def build_context(
    *,
    manifest: Manifest,
    school: SchoolConfig,
    canton: CantonConfig,
    pack: PackConfig,
    labels: Labels,
    references: References,
    metrics: MetricSet,
    privacy: PrivacyConfig,
    content_dir: Path,
    report_date: date,
    draft: bool,
    sample: bool = False,
    wishes: Wishes | None = None,
    definition: ReportDefinition = INITIAL_REPORT,
    number_format: NumberFormat = DEFAULT_FORMAT,
    tokens: DesignTokens | None = None,
    assets_url: str = "",
    figures: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Build the template context (see the module docstring for the keys).

    ``wishes`` is ignored in a draft: the draft shows a placeholder instead
    (:attr:`~spot_report.reports.base.ChapterSpec.needs_wishes`). Raises
    :class:`ContentPackError` if the section ``REPORT`` of the labels is missing or
    incomplete, a wish category has no label or the school has no entry for the wave.
    """
    text = load_report_text(labels, definition, sample=sample)
    design = load_design() if tokens is None else tokens
    cover = resolve_cover(school, content_dir)
    wave_config = school.wave(manifest.wave.label)
    start_text = (
        None
        if manifest.wave.fieldwork_start is None
        else format_date(manifest.wave.fieldwork_start, text.months)
    )
    end_text = format_date(manifest.wave.fieldwork_end, text.months)
    report_text = format_date(report_date, text.months)
    school_name = manifest.school.name
    counts = manifest.responses.counts
    chapter_entries = [
        {
            "key": chapter.key,
            "number": number,
            "number_label": f"{number:02d}",
            "id": f"chap-{chapter.key}",
            "title": text.chapters[chapter.key],
            "template": chapter.template,
            "shows_wishes": chapter.needs_wishes,
            "sections": [
                {
                    "key": key,
                    "number": f"{number}.{index}",
                    "id": f"sec-{chapter.key}-{key}",
                    "title": text.sections[chapter.key][key],
                }
                for index, key in enumerate(chapter.sections, start=1)
            ],
        }
        for number, chapter in enumerate(definition.chapters, start=1)
    ]
    appendix_entries = [
        {
            "key": appendix.key,
            "letter": chr(ord("A") + index),
            "id": f"anh-{appendix.key}",
            "title": text.appendices[appendix.key],
            "template": appendix.template,
        }
        for index, appendix in enumerate(definition.appendices)
    ]
    letters = [entry["letter"] for entry in appendix_entries]
    appendix_range = (
        ""
        if not letters
        else letters[0]
        if len(letters) == 1
        else f"{letters[0]}{_EN_DASH}{letters[-1]}"
    )
    return {
        "metrics": metrics,
        "m": metrics,
        "school": _school_context(school_name, school, canton, wave_config),
        "wave": {
            "label": manifest.wave.label,
            "fieldwork_start": start_text,
            "fieldwork_end": end_text,
            "report_date": report_text,
            "report_date_iso": report_date.isoformat(),
            "questionnaire_version": manifest.survey.questionnaire_version,
            "incomplete": None if counts is None else counts.incomplete,
        },
        "contact": {"name": pack.contact.name, "email": pack.contact.email},
        "references": references,
        "ref": _ref_context(references),
        "wishes": None if draft else _wishes_context(wishes, labels, number_format),
        "rules": RULES,
        "labels": labels,
        "privacy": privacy,
        "number_format": number_format,
        "config": {"min_group_size": privacy.min_group_size},
        "figures": dict(figures or {}),
        "draft": draft,
        "sample": sample,
        "lang": text.lang,
        "token_css": render_token_css(design),
        "color": dict(design.color),
        "report_title": text.title,
        "school_name": school_name,
        "page_label": text.page_label,
        "of_label": text.of_label,
        "footer_note": text.draft_footer_note if draft else "",
        "sample_label": text.sample_label if sample else "",
        "assets_url": assets_url,
        "cover": {
            "variant": cover.variant.value,
            "title": text.title,
            "subtitle": text.subtitle,
            "meta": [
                (text.school_label, school_name),
                (text.wave_label, manifest.wave.label),
                (text.fieldwork_end_label, end_text),
                (text.report_date_label, report_text),
            ],
            "meta_template": f"reports/{definition.report_type}/cover_meta.html",
            "logo_uri": None if pack.logo is None else pack.logo.resolve().as_uri(),
            "logo_alt": text.logo_alt,
            "photo_uri": (
                cover.photo.resolve().as_uri()
                if cover.variant is CoverVariant.B and cover.photo is not None
                else None
            ),
            "draft_pill": text.draft_pill,
            "draft_tagline": text.draft_tagline,
            "sample_notice": text.sample_notice if sample else "",
        },
        "toc_title": text.toc_title,
        "draft_placeholder": text.draft_chapter_placeholder,
        "chapters": chapter_entries,
        "appendices": appendix_entries,
        "appendix_title": text.appendix_title,
        "appendix_range": appendix_range,
    }


def _school_context(
    name: str,
    school: SchoolConfig,
    canton: CantonConfig,
    wave: WaveConfig,
) -> dict[str, Any]:
    """The school as the templates read it (A.5): names, services, wave data."""
    services = resolve_specialist_services(school, canton)
    return {
        "name": name,
        "name_dative": school.name_dative,
        "canton": school.canton,
        "canton_name": canton.name or school.canton,
        "school_psychology": school.school_psychology,
        "school_psychology_item_text": school.school_psychology_item_text,
        "school_social_work": school.school_social_work,
        "school_psychology_contact": school.school_psychology_contact,
        "school_social_work_contact": school.school_social_work_contact,
        "cover_photo": school.cover_photo,
        "enrolment": dict(wave.enrolment),
        "enrolment_total": wave.enrolment_total,
        "fieldwork_description": wave.fieldwork_description,
        "specialist_services": [
            {"name": s.name, "scope": s.scope, "contact": s.contact} for s in services
        ],
    }


def _ref_context(references: References) -> dict[str, Any]:
    """``ref``: reference values by key, plus the table rows and the bibliography."""
    ref: dict[str, Any] = {key: dict(values) for key, values in references.ref.items()}
    for extra, value in (
        ("appendix_rows", references.appendix_rows),
        ("bibliography", references.bibliography),
    ):
        if extra in ref:
            raise ContentPackError(
                f"references.yaml: ref must not have an entry named {extra!r}"
            )
        ref[extra] = value
    return ref


def _wishes_context(
    wishes: Wishes | None, labels: Labels, number_format: NumberFormat
) -> dict[str, Any] | None:
    """The wish categories to show: at least 1 mention, examples only if allowed.

    The order is ``privacy.wish_order``: from 5 mentions on by number, then the
    categories with 1 to 4 (``mentions`` is ``<5``, no examples) in the order of
    ``WISH_CATEGORIES`` in ``labels.yaml``, whatever the order of the wishes file. A
    category without a mention is left out.

    ``persons_with_text`` and ``mentions_total`` (ADR 0005 appendix A.5) are passed as
    :class:`~spot_report.present.macro_values.RawNumber`: usable in conditions, but
    printing them raises, because they may be 1 to 4 (ADR 0006); a chapter prints them
    only through a count macro.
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
    shown = wish_order(
        {key: category.mentions for key, category in by_key.items()},
        labels.wish_categories,
    )
    return {
        "persons_with_text": RawNumber(wishes.persons_with_text),
        "mentions_total": RawNumber(wishes.mentions_total),
        "categories": [
            {
                "key": key,
                "label": labels.wish_categories[key].label,
                "meaning": labels.wish_categories[key].meaning,
                "mentions": count_label(by_key[key].mentions, number_format),
                "examples": list(by_key[key].examples)
                if wish_examples_allowed(by_key[key].mentions)
                else [],
            }
            for key in shown
        ],
    }
