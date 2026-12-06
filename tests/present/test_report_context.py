"""The minimal template context of the report (R28)."""

from __future__ import annotations

import copy
import shutil
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from spot_report.contentpack import (
    ContentPackError,
    Labels,
    load_labels,
    load_pack_config,
    load_school_config,
)
from spot_report.ingest.wishes import WishCategory, Wishes
from spot_report.present.context import (
    INITIAL_CHAPTERS,
    ChapterSpec,
    build_context,
    load_report_text,
)

DEMO_PACK = Path(__file__).resolve().parents[2] / "examples" / "content-demo"


def context(
    pack_dir: Path = DEMO_PACK,
    *,
    draft: bool = False,
    wishes: Wishes | None = None,
    labels: Labels | None = None,
    chapters: tuple[ChapterSpec, ...] = INITIAL_CHAPTERS,
) -> dict[str, Any]:
    return build_context(
        school_name="Platzhalter Schule",
        school=load_school_config(pack_dir, "demo"),
        wave_label="2026",
        fieldwork_end=date(2026, 5, 15),
        pack=load_pack_config(pack_dir),
        labels=labels or load_labels(pack_dir),
        content_dir=pack_dir,
        report_date=date(2026, 12, 6),
        draft=draft,
        wishes=wishes,
        chapters=chapters,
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
    (chapter,) = context()["chapters"]
    assert chapter == {
        "key": "wishes",
        "number": 1,
        "id": "chap-wishes",
        "title": "Platzhalter-Kapitel",
        "template": "reports/initial/wishes.html",
        "shows_wishes": True,
    }


def test_wishes_show_only_categories_with_at_least_five_mentions() -> None:
    shown = context(wishes=wishes(12, 4, 5))["wishes"]["categories"]
    assert [c["key"] for c in shown] == ["demo_a", "demo_c"]
    assert [c["mentions"] for c in shown] == ["12", "5"]
    assert shown[0]["label"] == "Platzhalter Thema A"
    assert shown[0]["examples"] == ["Beispiel"]


def test_no_number_below_five_and_no_persons_count_reaches_the_context() -> None:
    ctx = context(wishes=wishes(12, 4, 1))
    text = repr(ctx["wishes"])
    assert "persons_with_text" not in text
    assert "demo_b" not in text
    assert "demo_c" not in text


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
    assert text.chapters == {"wishes": "Platzhalter-Kapitel"}


def test_every_chapter_needs_a_title() -> None:
    extra = (*INITIAL_CHAPTERS, ChapterSpec("more", "reports/initial/more.html"))
    with pytest.raises(ContentPackError, match=r"chapters\.more"):
        context(chapters=extra)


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
