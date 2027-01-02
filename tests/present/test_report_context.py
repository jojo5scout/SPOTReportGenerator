"""The minimal template context of the report (R28)."""

from __future__ import annotations

import copy
import itertools
import shutil
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from spot_report.contentpack import (
    ContentPackError,
    Labels,
    load_labels,
)
from spot_report.ingest.wishes import WishCategory, Wishes
from spot_report.present.context import load_report_text
from spot_report.present.macro_values import RawNumber
from spot_report.reports import INITIAL_REPORT, ChapterSpec, ReportDefinition
from tests.present.context_testkit import DEMO_PACK, demo_context


def context(
    pack_dir: Path = DEMO_PACK,
    *,
    draft: bool = False,
    wishes: Wishes | None = None,
    labels: Labels | None = None,
    definition: ReportDefinition = INITIAL_REPORT,
) -> dict[str, Any]:
    return demo_context(
        pack_dir, draft=draft, wishes=wishes, labels=labels, definition=definition
    )


def wishes(*mentions: int, examples: tuple[str, ...] = ("Beispiel",)) -> Wishes:
    keys = ("demo_a", "demo_b", "demo_c")
    categories = tuple(
        WishCategory(key, count, examples if count else ())
        for key, count in zip(keys, mentions, strict=False)
    )
    return Wishes(
        persons_with_text=sum(mentions),
        mentions_total=sum(mentions),
        categories=categories,
    )


def test_layout_variables_of_the_base_template() -> None:
    ctx = context()
    assert ctx["lang"] == "de-CH"
    assert ctx["report_title"] == "Platzhalter-Berichtstitel"
    assert ctx["school_name"] == "Platzhalter Schule"
    assert (ctx["page_label"], ctx["of_label"]) == ("Seite", "von")
    assert ctx["footer_note"] == ""
    assert ":root {" in ctx["token_css"]
    assert "@page {" in ctx["token_css"]
    assert ctx["color"]["green"].startswith("#")


def test_draft_adds_footer_note_and_flag() -> None:
    ctx = context(draft=True)
    assert ctx["draft"] is True
    assert ctx["footer_note"] == "Platzhalter: Entwurf"
    assert context()["draft"] is False


def test_sample_adds_the_header_label_and_the_cover_notice() -> None:
    ctx = demo_context(sample=True)
    assert ctx["sample"] is True
    assert ctx["sample_label"] == "Platzhalter-Beispielbericht"
    assert "erfunden" in ctx["cover"]["sample_notice"]
    plain = context()
    assert plain["sample"] is False
    assert plain["sample_label"] == plain["cover"]["sample_notice"] == ""


def test_cover_of_the_demo_pack_is_variant_a_with_logo() -> None:
    cover = context()["cover"]
    assert cover["variant"] == "A"
    assert cover["photo_uri"] is None
    assert cover["logo_uri"].startswith("file://")
    assert cover["logo_uri"].endswith("/assets/logo.svg")
    assert [label for label, _ in cover["meta"]] == [
        "Platzhalter Schule",
        "Platzhalter Erhebung",
        "Platzhalter Ende der Befragung",
        "Platzhalter Berichtsdatum",
    ]
    values = [value for _, value in cover["meta"]]
    assert values == ["Platzhalter Schule", "2026", "15. Mai 2026", "6. Dezember 2026"]


def test_dates_are_formatted_with_the_month_names_of_the_pack() -> None:
    ctx = context()
    assert ctx["wave"]["fieldwork_end"] == "15. Mai 2026"
    assert ctx["wave"]["report_date"] == "6. Dezember 2026"
    assert ctx["wave"]["report_date_iso"] == "2026-12-06"


def test_chapters_have_numbers_key_based_ids_and_titles() -> None:
    chapter = context()["chapters"][7]
    assert chapter == {
        "key": "wishes",
        "number": 8,
        "number_label": "08",
        "id": "chap-wishes",
        "title": "Platzhalter-Kapitel Wünsche",
        "template": "reports/initial/wishes.html",
        "shows_wishes": True,
        "sections": [],
    }


def test_wishes_show_every_category_with_a_mention() -> None:
    shown = context(wishes=wishes(5, 4, 12))["wishes"]["categories"]
    assert [c["key"] for c in shown] == ["demo_c", "demo_a", "demo_b"]
    assert [c["mentions"] for c in shown] == ["12", "5", "<5"]
    assert [bool(c["examples"]) for c in shown] == [True, True, False]


def test_small_wish_categories_have_the_order_of_the_labels() -> None:
    for counts in [(1, 4, 12), (4, 1, 12), (2, 2, 12)]:
        given = wishes(*counts)
        for order in itertools.permutations(given.categories):
            data = replace(given, categories=order)
            shown = context(wishes=data)["wishes"]["categories"]
            assert [c["key"] for c in shown] == ["demo_c", "demo_a", "demo_b"]


def test_wishes_leave_out_a_category_without_a_mention() -> None:
    shown = context(wishes=wishes(12, 0, 1))["wishes"]["categories"]
    assert [c["key"] for c in shown] == ["demo_a", "demo_c"]
    assert shown[0]["label"] == "Platzhalter Thema A"
    assert shown[0]["examples"] == ["Beispiel"]


def test_the_totals_of_the_wishes_are_raw_numbers() -> None:
    ctx = context(wishes=wishes(12, 4, 1))
    # The totals (ADR 0005 A.5) are raw numbers: a chapter prints them only
    # through a count macro, which applies the small-number rule.
    assert isinstance(ctx["wishes"]["persons_with_text"], RawNumber)
    assert isinstance(ctx["wishes"]["mentions_total"], RawNumber)


def test_wishes_are_not_in_a_draft_or_without_a_file() -> None:
    assert context(draft=True, wishes=wishes(12))["wishes"] is None
    assert context(wishes=None)["wishes"] is None


def test_a_category_without_a_label_is_a_content_pack_error() -> None:
    unknown = Wishes(6, 6, (WishCategory("unknown_key", 6, ()),))
    with pytest.raises(ContentPackError, match="WISH_CATEGORIES"):
        context(wishes=unknown)


def labels_with_report(change: Callable[[dict[str, Any]], None]) -> Labels:
    """The demo labels with the section REPORT changed by ``change``."""
    labels = load_labels(DEMO_PACK)
    report = copy.deepcopy(dict(labels.other["REPORT"]))
    change(report)
    return replace(labels, other={**labels.other, "REPORT": report})


def test_the_section_report_must_exist() -> None:
    labels = replace(load_labels(DEMO_PACK), other={})
    with pytest.raises(ContentPackError, match="REPORT"):
        load_report_text(labels)


@pytest.mark.parametrize(
    "key", ["title", "toc_title", "chapters", "draft_pill", "lang"]
)
def test_every_word_of_the_section_report_is_required(key: str) -> None:
    labels = labels_with_report(lambda report: report.pop(key))
    with pytest.raises(ContentPackError, match=key):
        load_report_text(labels)


def test_twelve_month_names_are_required() -> None:
    labels = load_labels(DEMO_PACK)
    short = replace(
        labels, other={**labels.other, "MONTHS": labels.other["MONTHS"][:11]}
    )
    with pytest.raises(ContentPackError, match="12"):
        load_report_text(short)


def test_the_section_months_must_exist() -> None:
    labels = load_labels(DEMO_PACK)
    other = {k: v for k, v in labels.other.items() if k != "MONTHS"}
    with pytest.raises(ContentPackError, match="MONTHS"):
        load_report_text(replace(labels, other=other))


def test_the_words_of_the_section_report_must_be_text() -> None:
    labels = labels_with_report(lambda report: report.update(title=""))
    with pytest.raises(ContentPackError, match="title"):
        load_report_text(labels)


def test_the_section_report_rejects_unknown_keys() -> None:
    labels = labels_with_report(lambda report: report.update(surprise="x"))
    with pytest.raises(ContentPackError, match="unknown keys"):
        load_report_text(labels)


def test_the_demo_report_text_loads() -> None:
    text = load_report_text(load_labels(DEMO_PACK))
    assert text.title == "Platzhalter-Berichtstitel"
    assert len(text.months) == 12
    assert text.chapters["wishes"] == "Platzhalter-Kapitel Wünsche"


def test_every_chapter_needs_a_title() -> None:
    extra = ReportDefinition(
        "initial",
        (*INITIAL_REPORT.chapters, ChapterSpec("more", "reports/initial/more.html")),
        INITIAL_REPORT.appendices,
    )
    with pytest.raises(ContentPackError, match=r"chapters\.more"):
        context(definition=extra)


def test_cover_variant_b_when_the_photo_exists(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    (pack / "schools" / "demo").mkdir()
    (pack / "schools" / "demo" / "cover.jpg").write_bytes(b"not a real image")
    school = pack / "schools" / "demo.yaml"
    school.write_text(
        school.read_text(encoding="utf-8") + '\ncover_photo: "cover.jpg"\n',
        encoding="utf-8",
    )
    cover = context(pack)["cover"]
    assert cover["variant"] == "B"
    assert cover["photo_uri"].endswith("/schools/demo/cover.jpg")
