"""Chapters 8 and 9, wishes and conclusion (R79): every text variant of the demo
templates.

The demo templates carry the logic of the content pack's templates; see
``chapter_testkit`` for the branch markers. The wishes are built here; the chapter
receives only the categories with at least 5 mentions, ranked by mentions.
"""

from __future__ import annotations

import pytest

from spot_report.ingest.wishes import WishCategory, Wishes
from tests.render.chapter_testkit import markers, render_part, render_report, text


def wishes(persons: int = 20, total: int = 26, **mentions: int) -> Wishes:
    """A wishes file with the given categories (``key=mentions``)."""
    mentions = mentions or {"demo_a": 12, "demo_b": 9, "demo_c": 5}
    return Wishes(
        persons_with_text=persons,
        mentions_total=total,
        categories=tuple(
            WishCategory(key, k, (f"Platzhalter-Beispiel {key}",))
            for key, k in mentions.items()
        ),
    )


def chapter(w: Wishes | None) -> str:
    return render_part("wishes", wishes=w)


def section(html: str, start: str, end: str) -> str:
    tail = html[html.index(start) :]
    return tail[: tail.index(end)]


# --- chapter 8 -----------------------------------------------------------------------


def test_without_a_wishes_file_the_chapter_has_only_its_heading() -> None:
    html = chapter(None)
    assert '<div class="key-finding">' not in html
    assert 'id="tab-wishes"' not in html


def test_the_chapter_names_the_three_most_frequent_themes() -> None:
    finding = section(chapter(wishes()), '<div class="key-finding">', "</div>")
    assert "Platzhalter Thema A (12 Nennungen)" in finding
    assert "Platzhalter Thema C (5)" in finding


def test_the_table_shows_the_ranked_themes_with_examples() -> None:
    rows = section(chapter(wishes()), 'id="tab-wishes"', "</table>")
    assert rows.count("<tr>") == 4
    assert rows.index("Platzhalter Thema A") < rows.index("Platzhalter Thema B")
    assert "Platzhalter-Beispiel demo_a" in rows


def test_themes_with_fewer_than_5_mentions_have_no_number_and_no_examples() -> None:
    html = chapter(wishes(total=26, demo_a=12, demo_b=10, demo_c=4))
    rows = section(html, 'id="tab-wishes"', "</table>")
    small = section(rows, "Platzhalter Thema C", "</tr>")
    assert "&lt;5" in small
    assert "Beispiel" not in small
    assert rows.count("<tr>") == 4
    assert "Platzhalter-Beispiel demo_c" not in html


@pytest.mark.parametrize(("persons", "shown"), [(20, True), (26, False)])
def test_the_number_of_mentions_is_named_if_it_exceeds_the_persons(
    persons: int, shown: bool
) -> None:
    found = "wishes_mentions_total_gt_wishes_persons_with_text" in markers(
        chapter(wishes(persons=persons))
    )
    assert found is shown


def test_the_key_finding_fits_the_number_of_themes() -> None:
    assert "else_top_top_categories_cats_1" in markers(chapter(wishes()))
    assert "top_top_categories_cats_1" in markers(chapter(wishes(demo_a=12)))
    small = markers(chapter(wishes(persons=2, total=2, demo_a=2)))
    assert "top_labels_TOP_LISTS_categories_none" in small


def test_without_a_theme_the_chapter_has_no_examples_sentence() -> None:
    empty = chapter(wishes(persons=0, total=0, demo_a=0))
    assert "cats" not in markers(empty)
    assert "[singular]" in empty


def test_small_numbers_of_persons_and_mentions_are_words() -> None:
    html = chapter(wishes(persons=3, total=5, demo_a=5))
    after_finding = html.split('<div class="key-finding">')[1].split("</div>", 1)[1]
    paragraph = text(after_finding[: after_finding.index("</p>")])
    assert "Platzhalter [value_gt_0] 5" in paragraph
    assert "&lt;5" not in html
    assert " 3 " not in paragraph


@pytest.mark.parametrize(
    ("mentions", "expected"),
    [
        ({"visibility": 8, "counselling": 6}, ["visibility_and_counselling"]),
        ({"visibility": 8, "demo_a": 6}, ["one"]),
        ({"demo_a": 8, "counselling": 6}, ["one"]),
        ({"demo_a": 8, "demo_b": 6}, []),
        # a theme below 5 mentions is shown and named, one without a mention is not
        ({"visibility": 8, "counselling": 4}, ["visibility_and_counselling"]),
        ({"visibility": 8, "counselling": 0, "demo_a": 6}, ["one"]),
    ],
)
def test_themes_linked_to_chapter_5_have_three_variants(
    mentions: dict[str, int], expected: list[str]
) -> None:
    found = [
        m
        for m in markers(chapter(wishes(total=30, **mentions)))
        if m in ("visibility_and_counselling", "one")
    ]
    assert found == expected


def test_the_single_linked_theme_is_named_by_its_label() -> None:
    html = chapter(wishes(total=30, counselling=7, demo_a=9))
    assert "Platzhalter Thema Beratung (7 Platzhalter)" in text(html)


def test_the_chapter_shows_figure_8() -> None:
    assert 'id="fig-abb_wuensche"' in chapter(wishes())


# --- chapter 9 -----------------------------------------------------------------------


def test_the_conclusion_names_the_canton_and_its_services() -> None:
    html = render_part("conclusion")
    services = section(html, 'id="tab-specialist-services"', "</table>")
    assert "(Platzhalter Platzhalter-Kanton)" in services
    assert "Platzhalter Fachstelle A" in services
    assert "Platzhalter Fachstelle B" in services


def test_the_contacts_table_names_the_school_services() -> None:
    contacts = section(render_part("conclusion"), 'id="tab-contacts"', "</table>")
    assert "Platzhalter Schulpsychologie" in contacts
    assert "schulsozialarbeit@example.org" in contacts


def test_the_conclusion_refers_forward_to_its_second_table() -> None:
    html = render_report(wishes=wishes())
    part = text(section(html, 'id="chap-conclusion"', "</section>"))
    numbers = [int(x) for x in __import__("re").findall(r"Platzhalter (\d+):", part)]
    assert len(numbers) == 2
    assert f"Platzhalter {numbers[1]})" in part
