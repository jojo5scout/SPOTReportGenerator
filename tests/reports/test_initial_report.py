"""The report definition of the initial report (R29)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.contentpack import load_labels
from spot_report.present.context import load_report_text
from spot_report.reports import (
    INITIAL_REPORT,
    AppendixSpec,
    ChapterSpec,
    ReportDefinition,
    ReportDefinitionError,
)

DEMO_PACK = Path(__file__).resolve().parents[2] / "examples" / "content-demo"


def test_nine_chapters_in_order() -> None:
    assert [c.key for c in INITIAL_REPORT.chapters] == [
        "core",
        "intro",
        "participation",
        "burden",
        "help",
        "school_life",
        "resilience",
        "wishes",
        "conclusion",
    ]


def test_six_appendices_in_order() -> None:
    assert [a.key for a in INITIAL_REPORT.appendices] == [
        "method",
        "instruments",
        "references",
        "items",
        "tables",
        "literature",
    ]


def test_the_keys_of_the_stylesheet_exist() -> None:
    # templates/css/report.css has rules for #chap-core and #anh-tables.
    assert "core" in {c.key for c in INITIAL_REPORT.chapters}
    assert "tables" in {a.key for a in INITIAL_REPORT.appendices}


def test_chapter_5_has_four_sections_and_chapter_9_is_the_conclusion() -> None:
    chapters = {c.key: c for c in INITIAL_REPORT.chapters}
    help_chapter = INITIAL_REPORT.chapters[4]
    assert help_chapter.key == "help"
    assert len(help_chapter.sections) == 4  # 5.1 to 5.4
    assert INITIAL_REPORT.chapters[8] is chapters["conclusion"]


def test_only_the_wishes_chapter_needs_the_wishes_file() -> None:
    assert [c.key for c in INITIAL_REPORT.chapters if c.needs_wishes] == ["wishes"]


def test_one_template_per_chapter_and_appendix_under_reports_initial() -> None:
    templates = INITIAL_REPORT.templates
    assert len(templates) == 15
    assert len(set(templates)) == 15
    assert all(t.startswith("reports/initial/") for t in templates)


def test_the_demo_pack_has_exactly_these_templates() -> None:
    on_disk = {
        p.relative_to(DEMO_PACK).as_posix()
        for p in (DEMO_PACK / "reports" / "initial").glob("*.html")
        if not p.name.startswith("_")  # partials imported by the chapters
    }
    cover_rows = "reports/initial/cover_meta.html"
    assert on_disk == {*INITIAL_REPORT.templates, cover_rows}


def test_the_demo_pack_has_a_title_for_every_heading() -> None:
    text = load_report_text(load_labels(DEMO_PACK), INITIAL_REPORT)
    assert set(text.chapters) == {c.key for c in INITIAL_REPORT.chapters}
    assert set(text.appendices) == {a.key for a in INITIAL_REPORT.appendices}
    for chapter in INITIAL_REPORT.chapters:
        if chapter.sections:
            assert set(text.sections[chapter.key]) == set(chapter.sections)
        else:
            assert chapter.key not in text.sections


def test_metrics_of_the_parts_are_listed_once_in_report_order() -> None:
    definition = ReportDefinition(
        "t",
        (
            ChapterSpec("a", "t/a.html", metrics=("x.y.z", "x.y.w")),
            ChapterSpec("b", "t/b.html", metrics=("x.y.z",)),
        ),
        (AppendixSpec("c", "t/c.html", metrics=("q.r.s",)),),
    )
    assert definition.required_metrics() == ("x.y.z", "x.y.w", "q.r.s")
    assert definition.missing_metrics(["x.y.z", "other"]) == ("q.r.s", "x.y.w")
    assert definition.missing_metrics(definition.required_metrics()) == ()
    parts = (*INITIAL_REPORT.chapters, *INITIAL_REPORT.appendices)
    listed = [m for part in parts for m in part.metrics]
    assert INITIAL_REPORT.required_metrics() == tuple(dict.fromkeys(listed))


@pytest.mark.parametrize("key", ["", "Core", "1core", "core-x", "a b", "kernä"])
def test_a_key_must_be_a_plain_lowercase_word(key: str) -> None:
    with pytest.raises(ReportDefinitionError, match="key"):
        ChapterSpec(key, "t.html")
    with pytest.raises(ReportDefinitionError, match="key"):
        AppendixSpec(key, "t.html")
    with pytest.raises(ReportDefinitionError, match="key"):
        ChapterSpec("ok", "t.html", sections=(key,))


def test_duplicate_keys_are_rejected() -> None:
    with pytest.raises(ReportDefinitionError, match="duplicate chapter key 'a'"):
        ReportDefinition("t", (ChapterSpec("a", "1"), ChapterSpec("a", "2")))
    with pytest.raises(ReportDefinitionError, match="duplicate appendix key 'a'"):
        ReportDefinition(
            "t",
            (ChapterSpec("a", "1"),),
            (AppendixSpec("a", "1"), AppendixSpec("a", "2")),
        )
    with pytest.raises(ReportDefinitionError, match="duplicate section"):
        ChapterSpec("a", "1", sections=("s", "s"))


def test_an_appendix_and_a_chapter_may_share_a_key() -> None:
    # The ids differ by prefix (chap-x, anh-x).
    ReportDefinition("t", (ChapterSpec("x", "1"),), (AppendixSpec("x", "2"),))


def test_at_most_26_appendices() -> None:
    many = tuple(AppendixSpec(f"a{i}", f"t{i}.html") for i in range(27))
    with pytest.raises(ReportDefinitionError, match="26"):
        ReportDefinition("t", (ChapterSpec("a", "1"),), many)
