"""Appendices A to F (R80, R39): numbering, small numbers and the variants of the demo
templates.

The demo templates carry the logic of the content pack's templates; see
``chapter_testkit`` for the branch markers.
"""

from __future__ import annotations

import re

import pytest

from spot_report.metrics.types import Distribution
from tests.present.context_testkit import manifest_data
from tests.render.chapter_testkit import (
    HIDDEN,
    fixture_metrics,
    markers,
    render_part,
    render_report,
    replaced,
    share,
    text,
)

D = "diagnoses.diagnosis.distribution"


def section(html: str, start: str, end: str) -> str:
    tail = html[html.index(start) :]
    return tail[: tail.index(end)]


def table(html: str, table_id: str) -> str:
    return section(html, f'id="{table_id}"', "</table>")


# --- numbering ------------------------------------------------------------------------


def test_the_appendix_tables_are_numbered_a1_to_a5_and_e1_to_e11() -> None:
    html = render_report()
    numbers = re.findall(r'<span class="lbl">Platzhalter ([AE]\d+):</span>', html)
    assert numbers == [f"A{i}" for i in range(1, 6)] + [f"E{i}" for i in range(1, 12)]


def test_the_e_captions_name_the_sections_of_the_chapters() -> None:
    html = render_part("tables")
    captions = re.findall(r"<caption>(.*?)</caption>", html, re.S)
    assert len(captions) == 11
    assert "<caption>" not in "".join(captions)  # no nested caption
    tails = [text(c).rsplit("(", 1)[-1] for c in captions[3:]]
    assert tails == [
        "Platzhalter 4.3)",
        "Platzhalter 5.1)",
        "Platzhalter 5.4)",
        "Platzhalter 5.4)",
        "Platzhalter 6.1)",
        "Platzhalter 6.2)",
        "Platzhalter 6.2)",
        "Platzhalter 7)",
    ]


# --- appendix A -----------------------------------------------------------------------


def test_the_method_takes_the_rules_from_the_configuration() -> None:
    html = text(render_part("method"))
    assert "Platzhalter 10 Platzhalter" in html or " 10 " in html  # min_group_size
    for value in ("0.2", "0.5", "0.8"):
        assert value in html


@pytest.mark.parametrize(
    ("start", "marker"),
    [("2026-05-01", "wave_fieldwork_start"), (None, "else_wave_fieldwork_start")],
)
def test_the_start_of_the_fieldwork_is_optional(start: str | None, marker: str) -> None:
    manifest = manifest_data(fieldwork_start=start) if start else None
    found = [
        m for m in markers(render_part("method", manifest=manifest)) if "start" in m
    ]
    assert found == [marker]


@pytest.mark.parametrize(
    ("wishes", "marker"),
    [
        ({"demo_a": 12, "demo_b": 9, "demo_c": 5}, "wishes"),
        ({"demo_a": 12}, "else_wishes"),
        (None, "else_wishes"),
    ],
)
def test_the_number_of_themes_needs_more_than_one_theme(
    wishes: dict[str, int] | None, marker: str
) -> None:
    from tests.render.test_chapters_8_9 import wishes as make_wishes

    html = render_part("method", wishes=make_wishes(**wishes) if wishes else None)
    assert f"{marker}_and_wishes_categories_length_gt_1" in markers(html)


def test_the_bases_leave_out_the_size_of_a_hidden_group() -> None:
    absent = "absences__absence__reported"
    shown = text(render_part("method", replaced(**{absent: share(122, 600)})))
    assert "Platzhalter (122)" in shown
    hidden = text(render_part("method", replaced(**{absent: share(7, 600)})))
    assert "(7)" not in hidden


# --- appendix C -----------------------------------------------------------------------


def test_table_a1_shows_the_rows_of_references_yaml() -> None:
    rows = table(render_part("references"), "tab-ref-values")
    assert rows.count("<tr>") == 3
    assert '<span class="n">(n = 1000)</span>' in rows
    assert "[REFERENZWERT FEHLT]" in rows
    assert rows.count('<span class="dash">\u2013</span>') == 3


# --- appendix D -----------------------------------------------------------------------


def test_the_diagnosis_sentences_belong_to_everybody_above_the_cutoff() -> None:
    cutoff = "symptoms__phq9__cutoff10"
    diagnosis = f"{cutoff}__depression_diagnosis"
    named = text(render_part("items", replaced(**{diagnosis: share(9, 13)})))
    assert "[diagnosed] 113 Platzhalter PHQ-9" in named
    assert "[else_none_diagnosed] 9 " in named
    nobody = render_part("items", replaced(**{diagnosis: share(0, 13)}))
    assert "none_diagnosed" in markers(nobody)
    for hidden in ({diagnosis: share(0, 7)}, {cutoff: share(8, 600)}):
        found = markers(render_part("items", replaced(**hidden)))
        assert found.count("hidden_cutoff") == 1
        assert found.count("diagnosed") == 1
        assert "both_hidden" not in found


def test_two_hidden_cutoff_groups_share_one_sentence() -> None:
    html = render_part(
        "items",
        replaced(
            symptoms__phq9__cutoff10=share(9, 63), symptoms__gad7__cutoff10=share(7, 63)
        ),
    )
    found = markers(html)
    assert found.count("both_hidden") == 1
    assert "hidden_cutoff" not in found
    assert "diagnosed" not in found
    assert HIDDEN not in text(html)


@pytest.mark.parametrize(
    ("k", "n", "marker"),
    [
        (0, 6, "treatment_hidden"),
        (3, 77, "table_has_lt5"),
        (8, 77, "else_table_has_lt5"),
    ],
)
def test_the_note_of_table_a5_says_only_what_applies(
    k: int, n: int, marker: str
) -> None:
    codes = ("ther", "medi", "other", "notrn")
    metrics = replaced(
        **{f"diagnoses__treatment__{code}__diagnosed": share(k, n) for code in codes}
    )
    html = render_part("items", metrics)
    note = html[html.index('id="tab-treatment"') :].split('class="table-note"')[1]
    assert markers(note) == [marker]


def test_a_small_count_has_no_share() -> None:
    rows = table(render_part("items"), "tab-diagnoses-list")
    for row in re.findall(r"<tr>.*?</tr>", rows):
        if '<span class="lt5">' in row:
            assert row.endswith(
                '<td class="num"><span class="dash">\u2013</span></td></tr>'
            )
            assert "%" not in row


def test_the_sentence_after_a4_writes_small_counts_as_words() -> None:
    metrics = replaced(
        symptoms__phq9__cutoff10__depression_diagnosis=_share_of_fixture(
            "symptoms.phq9.cutoff10.depression_diagnosis", 3
        )
    )
    html = render_part("items", metrics)
    after = section(html, 'id="tab-diagnoses-list"', 'id="tab-treatment"')
    paragraph = after[after.index("<p>") :]
    assert "&lt;5" not in paragraph
    assert "[k_gt_0]" in paragraph or "[value_gt_0]" in paragraph or "5" in paragraph


def _share_of_fixture(metric_id: str, k: int) -> object:
    from tests.render.chapter_testkit import share

    return share(k, fixture_metrics()[metric_id].n)


# --- appendix E -----------------------------------------------------------------------


def test_e1_has_a_row_per_group_and_option() -> None:
    rows = table(render_part("tables"), "tab-sources-detail")
    assert rows.count('class="grouprow"') == 5
    assert rows.count('class="sub"') == 9


def test_e2_prints_its_totals_bold_and_never_as_escaped_markup() -> None:
    rows = table(render_part("tables"), "tab-absence-detail")
    assert "&lt;td" not in rows
    assert '<td class="num"><strong>84 (57\u00a0%)</strong></td>' in rows


@pytest.mark.parametrize("with_no_answer", [True, False])
def test_e3_shows_the_no_answer_column_only_if_the_questionnaire_has_it(
    with_no_answer: bool,
) -> None:
    metrics = None
    if not with_no_answer:
        base = fixture_metrics()[D]
        assert isinstance(base, Distribution)
        metrics = replaced(
            diagnoses__diagnosis__distribution=Distribution(
                categories=("Ja", "Nein"),
                counts=(base.counts[0], base.counts[1] + base.counts[2]),
            ),
            **{
                f"association__{c}__diagnosis_status": _without_no_answer(c)
                for c in ("severe", "medium", "mildnone")
            },
        )
    rows = table(render_part("tables", metrics), "tab-diagnosis-detail")
    assert ("with_no_answer" in rows) is with_no_answer
    assert rows.count("</th>") == (6 if with_no_answer else 5)


def _without_no_answer(category: str) -> Distribution:
    base = fixture_metrics()[f"association.{category}.diagnosis_status"]
    assert isinstance(base, Distribution)
    counts = dict(zip(base.categories, base.counts, strict=True))
    return Distribution(
        categories=("diagnosed_treated", "diagnosed_untreated", "not_diagnosed"),
        counts=(
            counts["diagnosed_treated"],
            counts["diagnosed_untreated"],
            counts["not_diagnosed"] + counts["no_answer"],
        ),
        n_missing=base.n_missing,
    )


def test_e3_sums_the_diagnosed_from_treated_and_untreated() -> None:
    rows = table(render_part("tables"), "tab-diagnosis-detail")
    first = re.findall(r"<tr><td>.*?</tr>", rows)[0]
    cells = re.findall(r'<td class="num">([^<]*)</td>', first)
    assert cells[:3] == ["148", "57", "47"]


@pytest.mark.parametrize(
    ("k", "shown"), [(5, "5"), (3, '<span class="lt5">&lt;5</span>'), (0, "0")]
)
def test_e3_shows_the_total_in_treatment_as_a_count(k: int, shown: str) -> None:
    metrics = replaced(diagnoses__treatment__any__diagnosed=share(k, 6))
    rows = table(render_part("tables", metrics), "tab-diagnosis-detail")
    total = rows[rows.index('<tr class="total">') :]
    cells = re.findall(r'<td class="num">(.*?)</td>', total)
    assert shown in cells[2]
    assert "\u2013" not in cells[2]


def test_e9_lists_all_levels_and_both_groups() -> None:
    rows = table(render_part("tables"), "tab-sbi-groups")
    assert rows.count("<tr>") == 1 + 1 + 4 + 2


# --- appendix F -----------------------------------------------------------------------


def test_the_bibliography_has_the_three_sections_in_order() -> None:
    html = render_part("literature")
    groups = re.findall(r'<p class="lit-group">(.*?)</p>', html)
    assert groups == ["Instrumente", "Referenzwerte", "Weitere Literatur"]
