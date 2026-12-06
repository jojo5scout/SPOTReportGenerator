"""The demo report renders every chapter, appendix and the table of contents (R29)."""

from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader

from spot_report.build import EXIT_OK, EXIT_RENDER_ERROR, BuildRequest, run_build
from spot_report.ingest.wishes import load_wishes
from spot_report.present.macros import install_report_helpers
from spot_report.render.environment import build_environment, render_two_pass
from spot_report.reports import INITIAL_REPORT
from tests.present.context_testkit import DEMO_PACK, demo_context

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_2026_2_600.csv"
WISHES = DEMO_PACK / "wishes.yaml"
TITLES = {
    "core": "Platzhalter-Kapitel Kernergebnisse",
    "wishes": "Platzhalter-Kapitel Wünsche",
    "conclusion": "Platzhalter-Kapitel Fazit",
}


def render_html(*, draft: bool = False) -> str:
    environment = build_environment(DEMO_PACK)
    install_report_helpers(environment)
    wishes = None if draft else load_wishes(WISHES, yes_count=174)
    context = demo_context(draft=draft, wishes=wishes)
    return render_two_pass(environment, INITIAL_REPORT.template, context)


@pytest.mark.parametrize("draft", [False, True])
def test_every_heading_has_an_anchor_and_a_table_of_contents_entry(draft: bool) -> None:
    html = render_html(draft=draft)
    anchors = set(re.findall(r'\bid="([^"]+)"', html))
    links = re.findall(r'<a href="#([^"]+)">', html)
    assert len(links) == len(set(links))
    assert set(links) <= anchors
    expected = [f"chap-{c.key}" for c in INITIAL_REPORT.chapters]
    expected += [
        f"sec-{c.key}-{s}" for c in INITIAL_REPORT.chapters for s in c.sections
    ]
    expected += [f"anh-{a.key}" for a in INITIAL_REPORT.appendices]
    assert sorted(links) == sorted(expected)


def test_the_table_of_contents_follows_the_order_of_the_report() -> None:
    html = render_html()
    toc = html[html.index('<section class="toc">') : html.index("</section>")]
    order = re.findall(r'<a href="#([^"]+)">', toc)
    body = html[html.index("</section>") :]
    positions = [body.index(f'id="{target}"') for target in order]
    assert positions == sorted(positions)


def test_every_chapter_template_is_rendered_with_its_heading() -> None:
    html = render_html()
    for chapter in INITIAL_REPORT.chapters:
        assert f'<section class="chapter" id="chap-{chapter.key}">' in html
    assert html.count('<div class="chapter-head">') == 10  # nine chapters, the appendix
    for appendix in INITIAL_REPORT.appendices:
        assert f'<h3 id="anh-{appendix.key}">' in html
    for title in TITLES.values():
        assert title in html


def test_the_draft_replaces_the_wishes_chapter_but_keeps_its_heading() -> None:
    final, draft = render_html(), render_html(draft=True)
    assert "Platzhalter Thema A" in final
    assert "Platzhalter Thema A" not in draft
    assert "Dieses Kapitel erscheint erst im endgültigen Bericht" in draft
    assert 'id="chap-wishes"' in draft
    assert "Platzhalter-Kapitel Wünsche" in draft


def test_the_demo_report_uses_the_macros_with_numbering() -> None:
    html = render_html()
    assert "Platzhalter Tabelle 1" in html  # tab("sought") in chapter 5
    assert "Siehe Tabelle 1" in html  # tab_ref("sought") in chapter 7
    assert "Platzhalter Tabelle E1" in html  # tab(..., appendix="E") in appendix E
    assert '<aside class="callout">' in html
    assert '<p class="lit-group">' in html  # bibliography


def build(
    tmp_path: Path, *, draft: bool, content_dir: Path = DEMO_PACK
) -> tuple[int, dict[str, object], Path]:
    out = tmp_path / "out"
    outcome = run_build(
        BuildRequest(
            out=out,
            content_dir=content_dir,
            report_date=date(2026, 12, 6),
            draft=draft,
            store=tmp_path / "store.db",
            no_archive=True,
            responses=FIXTURE,
            school="demo",
            wave="2026",
            fieldwork_end=date(2026, 5, 15),
            questionnaire_version="2026.2",
            wishes=None if draft else WISHES,
        )
    )
    directory = out / "demo" / "2026"
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    return outcome.exit_code, result, directory / "report.pdf"


@pytest.mark.parametrize("draft", [False, True])
def test_the_pdf_has_every_heading_and_page_numbers_in_the_toc(
    tmp_path: Path, draft: bool
) -> None:
    code, result, pdf = build(tmp_path, draft=draft)
    assert code == EXIT_OK
    assert result["warnings"] == 0
    pages = [page.extract_text() for page in PdfReader(pdf).pages]
    toc = pages[1]
    titles = [
        "Platzhalter-Kapitel Kernergebnisse",
        "Platzhalter-Kapitel Einleitung",
        "Platzhalter-Kapitel Teilnahme",
        "Platzhalter-Kapitel Belastung",
        "Platzhalter-Kapitel Hilfesuche",
        "Platzhalter-Kapitel Schulalltag",
        "Platzhalter-Kapitel Resilienz",
        "Platzhalter-Kapitel Wünsche",
        "Platzhalter-Kapitel Fazit",
        "Platzhalter-Abschnitt PHQ-9",
        "Platzhalter-Abschnitt Stigma",
        "Platzhalter-Abschnitt Anlaufstellen",
        "Platzhalter-Anhang Methodik",
        "Platzhalter-Anhang Tabellen",
        "Platzhalter-Anhang Literatur",
    ]
    for title in titles:
        # The page number printed in the table of contents is the page that has the
        # heading (the heading is on a page after the table of contents).
        listed = re.search(rf"{re.escape(title)}\s+(\d+)", toc)
        assert listed, title
        number = int(listed.group(1))
        assert number > 2
        assert title in pages[number - 1]
    assert ("Entwurf" in pages[0]) is draft


def test_the_report_is_longer_than_cover_and_table_of_contents(tmp_path: Path) -> None:
    _, _, pdf = build(tmp_path, draft=False)
    assert len(PdfReader(pdf).pages) > 10


def test_an_error_of_a_report_helper_is_a_rendering_error(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    template = pack / "reports" / "initial" / "intro.html"
    template.write_text('{{ count("no.such.metric") }}', encoding="utf-8")
    code, result, pdf = build(tmp_path, draft=False, content_dir=pack)
    assert code == EXIT_RENDER_ERROR
    assert "no.such.metric" in str(result["message"])
    assert not pdf.exists()
