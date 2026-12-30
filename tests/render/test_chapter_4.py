"""Chapter 4, psychological burden (R76): every text variant of the demo template.

The demo template carries the logic of the content pack's template; see
``chapter_testkit`` for the branch markers.
"""

from __future__ import annotations

import pytest

from spot_report.metrics.types import MetricSet
from tests.render.chapter_testkit import (
    HIDDEN,
    distribution,
    markers,
    render_part,
    render_report,
    replaced,
    share,
    text,
)

GRP = "symptoms__groups__burdened_not_diagnosed"
LEVELS = ("gym1", "gym2", "gym3", "gym4")


def burden(metrics: MetricSet | None = None) -> str:
    return render_part("burden", metrics)


def section(html: str, start: str, end: str) -> str:
    """The part of ``html`` from the first ``start`` to the next ``end``."""
    tail = html[html.index(start) :]
    return tail[: tail.index(end)]


def table(html: str, table_id: str) -> str:
    return section(html, f'id="{table_id}"', "</div>")


# --- table 3 -------------------------------------------------------------------------


def test_table_3_reads_the_severity_categories_by_code() -> None:
    rows = table(burden(), "tab-symptoms-ref")
    for cell in (
        "57\u00a0% (340)",
        "25\u00a0% (147)",
        "11\u00a0% (63)",
        "61\u00a0% (368)",
    ):
        assert cell in rows
    # "ausgeprägt/schwer" of the PHQ-9 adds moderately_severe (31) and severe (19).
    assert "8\u00a0% (50)" in rows


def test_table_3_marks_small_cells_and_adds_the_footnote() -> None:
    metrics = replaced(
        symptoms__gad7__severity=distribution("symptoms.gad7.severity", severe=3)
    )
    rows = table(burden(metrics), "tab-symptoms-ref")
    assert '<span class="lt5">&lt;5</span>' in rows
    assert "Platzhalter: Werte unter 5" in rows


@pytest.mark.parametrize(("diverse", "shown"), [(6, True), (0, False)])
def test_table_3_names_divers_only_if_there_are_some(diverse: int, shown: bool) -> None:
    metrics = replaced(
        demography__gender__distribution=distribution(
            "demography.gender.distribution", D=diverse
        )
    )
    marker = "count_raw_demography_gender_distribution_D_gt_0"
    assert (marker in markers(burden(metrics))) is shown


# --- 4.3 combined groups -------------------------------------------------------------


def test_the_combined_counts_are_words_when_small() -> None:
    metrics = replaced(symptoms__combined__both=share(3, 148))
    html = burden(metrics)
    paragraph = section(html, "[count_raw_B_gt_0]", "</p>")
    assert "&lt;5" not in paragraph
    assert "Platzhalter [k_gt_0] 5" in paragraph


def test_without_burdened_respondents_the_combined_counts_are_left_out() -> None:
    metrics = replaced(symptoms__combined__burdened=share(0, 600))
    assert "count_raw_B_gt_0" not in markers(burden(metrics))


def test_the_three_groups_never_print_a_small_count() -> None:
    metrics = replaced(
        symptoms__combined__burdened=share(597, 600),
        symptoms__groups__burdened_diagnosed=share(2, 600),
    )
    groups = section(burden(metrics), "<ul>", "</ul>")
    assert "&lt;5" not in groups
    assert groups.count("[k_gt_0]") == 2


def test_the_chapter_shows_figure_1() -> None:
    html = burden()
    assert 'id="fig-abb_es_ohne_diagnose"' in html
    assert "<img" in section(html, 'id="fig-abb_es_ohne_diagnose"', "</figure>")


@pytest.mark.parametrize(
    ("k", "expected"), [(91, "shown"), (9, "else_shown"), (3, "else_shown")]
)
def test_the_group_without_diagnosis_is_named_only_if_it_is_shown(
    k: int, expected: str
) -> None:
    metrics = replaced(
        **{GRP: share(k, 600)},
        demography__gender__female__burdened_not_diagnosed=share(min(k, 3), k),
    )
    html = burden(metrics)
    assert [m for m in markers(html) if m.endswith("shown")] == [expected]
    note = text(
        section(table(html, "tab-group-profile"), '<p class="table-note">', "</p>")
    )
    assert (f" {k} " in note) is (expected == "shown")


def test_an_empty_group_without_diagnosis_has_its_own_sentence() -> None:
    metrics = replaced(
        **{GRP: share(0, 600)},
        demography__gender__female__burdened_not_diagnosed=share(0, 0),
    )
    html = burden(metrics)
    assert "else_shown" in markers(html)
    assert HIDDEN in text(html)


def test_the_overlap_of_the_questionnaires_needs_a_shown_group() -> None:
    assert HIDDEN not in text(burden())
    metrics = replaced(
        help__need__distribution__burdened=distribution(
            "help.need.distribution.burdened", HJA=4, HNEIN=3, HNOAN=0
        )
    )
    assert HIDDEN in text(burden(metrics))


def test_a_group_without_girls_has_a_singular_sentence() -> None:
    metrics = replaced(demography__gender__female__burdened_not_diagnosed=share(0, 91))
    assert "no_girls" in markers(burden(metrics))
    assert "else_no_girls" in markers(burden())


def test_table_4_reads_the_renamed_help_source_ids() -> None:
    metrics = replaced(
        help__source_group__school__burdened_not_diagnosed_all=share(9, 91)
    )
    rows = table(burden(metrics), "tab-group-profile")
    assert "9 (10\u00a0%)" in rows
    assert "(Platzhalter = 91)" in rows


def test_the_gender_comparison_of_the_group_needs_30_on_each_side() -> None:
    assert "vg" in markers(burden())
    metrics = replaced(**{GRP + "__m": share(3, 29)})
    assert "vg" not in markers(burden(metrics))


def test_the_level_spread_is_left_out_without_a_level_of_5() -> None:
    assert "spread" in markers(burden())
    small = {f"{GRP}__{level}": share(3, 150) for level in LEVELS}
    assert "spread" not in markers(burden(replaced(**small)))


def test_a_single_level_has_no_range() -> None:
    assert "range" in markers(burden())
    small = {f"{GRP}__{level}": share(3, 150) for level in LEVELS[1:]}
    found = markers(burden(replaced(**small)))
    assert "single" in found
    assert "range" not in found


def test_the_level_spread_names_the_genders() -> None:
    html = text(burden())
    assert "13 % (Gym2) bis 18 % (Gym3)" in html
    assert "Schüler nur auf Stufe Gym3 (13 von 78, 17 %)" in html


@pytest.mark.parametrize(
    ("not_diagnosed", "diagnosed", "shown"),
    [
        (share(40, 91), share(13, 57), True),
        (share(40, 91), share(13, 29), False),
    ],
)
def test_v21_compares_help_seeking_by_rule_a(
    not_diagnosed: object, diagnosed: object, shown: bool
) -> None:
    metrics = replaced(
        help__need__none__burdened_not_diagnosed=not_diagnosed,
        help__need__none__burdened_diagnosed=diagnosed,
    )
    assert ("v21a_and_v21b" in markers(burden(metrics))) is shown


def test_v21_uses_the_frequency_words() -> None:
    html = text(burden())
    assert "Platzhalter häufiger Platzhalter Platzhalter Platzhalter (44 %" in html
    assert "Platzhalter seltener Platzhalter (8 % Platzhalter 25 %)" in html


@pytest.mark.parametrize(
    ("absence", "impairment", "marker"),
    [
        (share(35, 60), share(22, 60), "v22a_similar_and_v22b_similar"),
        (share(50, 91), share(32, 91), "v22a_and_v22b"),
        (share(10, 20), share(32, 91), None),
    ],
)
def test_v22_compares_absences_and_impairment(
    absence: object, impairment: object, marker: str | None
) -> None:
    metrics = replaced(
        absences__absence__reported__burdened_diagnosed=share(34, 57),
        symptoms__impairment__cutoff2__burdened_diagnosed=share(21, 57),
        absences__absence__reported__burdened_not_diagnosed=absence,
        symptoms__impairment__cutoff2__burdened_not_diagnosed=impairment,
    )
    found = [m for m in markers(burden(metrics)) if m.startswith("v22")]
    assert found == ([] if marker is None else [marker])


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (share(113, 332), share(35, 262), "v_higher"),
        (share(35, 332), share(80, 262), "v_lower"),
        (share(60, 332), share(50, 262), "v_similar"),
        (share(60, 332), share(5, 29), None),
    ],
)
def test_v1_compares_girls_and_boys(w: object, m: object, marker: str | None) -> None:
    metrics = replaced(
        symptoms__combined__burdened__w=w, symptoms__combined__burdened__m=m
    )
    found = [x for x in markers(burden(metrics)) if x.startswith("v_")]
    assert found == ([] if marker is None else [marker])


def test_the_reference_to_appendix_e_resolves_in_the_whole_report() -> None:
    html = render_report()
    chapter = section(html, 'id="chap-burden"', "</section>")
    assert "Platzhalter E4 Platzhalter" in text(chapter)


# --- 4.4 impairment ------------------------------------------------------------------


def test_impairment_shares_of_the_groups_name_the_counts() -> None:
    html = text(burden())
    assert "36 % (53 Platzhalter [k_ge_5_or_k_0] 148)" in html


def test_impairment_never_prints_a_small_count_in_text() -> None:
    metrics = replaced(symptoms__impairment__cutoff2__nonburdened=share(3, 452))
    html = burden(metrics)
    paragraph = section(html, "Platzhalter-Abschnitt Beeinträchtigung", "<div")
    assert "&lt;5" not in paragraph
    assert "[else_k_ge_5_or_k_0] 5 Platzhalter 452" in text(paragraph)


def test_table_5_lists_the_answers_of_the_label_section() -> None:
    rows = table(burden(), "tab-impairment")
    assert rows.count("<tr>") == 5
    assert "360 (60\u00a0%)" in rows


# --- 4.5 thoughts of self-harm -------------------------------------------------------


Q9 = "symptoms.phq9_item9.distribution"


@pytest.mark.parametrize(
    ("none", "marker"),
    [(498, "2_k_none_gt_m_Q9_n"), (100, "else_2_k_none_gt_m_Q9_n")],
)
def test_item_9_says_majority_only_above_half(none: int, marker: str) -> None:
    answers = distribution(Q9, **{"0": none})
    metrics = replaced(symptoms__phq9_item9__distribution=answers)
    assert marker in markers(burden(metrics))


def test_item_9_has_no_second_sentence_if_nobody_had_such_thoughts() -> None:
    metrics = replaced(
        symptoms__phq9_item9__distribution=distribution(
            Q9, **{"0": 600, "1": 0, "2": 0, "3": 0}
        ),
        symptoms__phq9_item9__cutoff1=share(0, 600),
        symptoms__phq9_item9__cutoff2=share(0, 600),
    )
    found = markers(burden(metrics))
    assert "count_raw_symptoms_phq9_item9_cutoff1_gt_0" not in found


def test_item_9_writes_small_counts_as_words() -> None:
    metrics = replaced(
        symptoms__phq9_item9__distribution=distribution(Q9, **{"2": 2, "3": 1}),
        symptoms__phq9_item9__cutoff2=share(3, 600),
    )
    html = burden(metrics)
    paragraph = section(html, "[count_raw_symptoms_phq9_item9_cutoff1_gt_0]", "</p>")
    assert "&lt;5" not in paragraph
    assert "weniger als 5" in paragraph.lower()
    assert '<span class="lt5">&lt;5</span>' in table(html, "tab-item9")


def test_the_support_box_is_always_shown() -> None:
    metrics = replaced(
        symptoms__phq9_item9__cutoff1=share(0, 600),
        symptoms__phq9_item9__cutoff2=share(0, 600),
    )
    html = burden(metrics)
    assert '<aside class="callout">' in html
    assert html.count('<span class="hl-no">') == 3
