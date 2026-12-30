"""Chapter 5, support, help-seeking and stigma (R77): every text variant of the demo
template.

The demo template carries the logic of the content pack's template; see
``chapter_testkit`` for the branch markers.
"""

from __future__ import annotations

import re

import pytest

from spot_report.metrics.types import MetricSet
from tests.render.chapter_testkit import (
    distribution,
    markers,
    render_part,
    render_report,
    replaced,
    share,
    summary,
    text,
)

HELP = "help.need.distribution"
DIAG = "diagnoses.diagnosis.distribution"
MED = "association.medium.diagnosis_status"
MILD = "association.mildnone.diagnosis_status"


def chapter(metrics: MetricSet | None = None) -> str:
    return render_part("help", metrics)


def section(html: str, start: str, end: str) -> str:
    """The part of ``html`` from the first ``start`` to the next ``end``."""
    tail = html[html.index(start) :]
    return tail[: tail.index(end)]


# --- key finding and 5.1 -------------------------------------------------------------


def test_the_key_finding_writes_small_counts_as_words() -> None:
    metrics = replaced(
        help__need__distribution__burdened=distribution(HELP + ".burdened", HNEIN=3),
        help__source_group__school__burdened_all=share(0, 148),
    )
    finding = section(chapter(metrics), '<div class="key-finding">', "</div>")
    assert "&lt;5" not in finding
    assert "[k_gt_0]" in finding
    assert "[else_k_gt_0]" in finding
    assert "%" not in finding


def test_table_7_has_the_three_answers() -> None:
    rows = section(chapter(), 'id="tab-help-seeking"', "</table>")
    assert rows.count("<tr>") == 4
    for cell in ("170 (28\u00a0%)", "356 (79\u00a0%)", "8 (5\u00a0%)"):
        assert cell in rows


def test_the_chapter_shows_figures_2_3_and_4() -> None:
    html = chapter()
    for key in (
        "abb_hilfesuche_diagnose",
        "abb_quellen_blasen",
        "abb_stigma_mittelwerte",
    ):
        assert f'id="fig-{key}"' in html


@pytest.mark.parametrize(
    ("not_diagnosed", "diagnosed", "marker"),
    [
        (share(40, 91), share(13, 57), "v23_higher"),
        (share(10, 91), share(30, 57), "v23"),
        (share(13, 57), share(13, 57), "v23"),
        (share(10, 29), share(13, 57), None),
    ],
)
def test_v23_compares_the_groups_without_and_with_diagnosis(
    not_diagnosed: object, diagnosed: object, marker: str | None
) -> None:
    metrics = replaced(
        help__need__none__burdened_not_diagnosed=not_diagnosed,
        help__need__none__burdened_diagnosed=diagnosed,
    )
    found = [m for m in markers(chapter(metrics)) if m.startswith("v23")]
    assert found == ([] if marker is None else [marker])


def test_v23_names_counts_with_their_group() -> None:
    assert "40 Platzhalter [k_ge_5] 91 (44 %)" in text(chapter())


def test_v23_writes_small_counts_as_words() -> None:
    metrics = replaced(
        help__need__none__burdened_not_diagnosed=share(4, 91),
        help__need__none__burdened_diagnosed=share(0, 57),
    )
    paragraph = section(chapter(metrics), "[v23]", "</p>")
    assert "&lt;5" not in paragraph
    assert "[k_ge_5]" not in paragraph


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (share(117, 332), share(52, 262), "help_higher"),
        (share(80, 332), share(62, 262), "help_similar"),
        (share(52, 332), share(117, 262), "help_lower"),
        (share(117, 332), share(5, 29), None),
    ],
)
def test_v9_compares_help_seeking_of_girls_and_boys(
    w: object, m: object, marker: str | None
) -> None:
    metrics = replaced(help__need__sought__w=w, help__need__sought__m=m)
    found = [x for x in markers(chapter(metrics)) if x.startswith("help_")]
    assert found == ([] if marker is None else [marker])


# --- 5.2 sources ---------------------------------------------------------------------


def test_the_sources_name_the_most_frequent_professional_source() -> None:
    assert "(43; 25 %)" in text(chapter())


@pytest.mark.parametrize(
    ("k", "marker"),
    [(0, "k_nobody_0"), (3, "k_nobody_lt_5"), (10, "else_k_nobody_lt_5")],
)
def test_the_nobody_answer_has_three_variants(k: int, marker: str) -> None:
    metrics = replaced(help__source__niem__seekers=share(k, 170))
    found = [m for m in markers(chapter(metrics)) if "k_nobody" in m]
    assert found == [marker]


def test_the_nobody_answer_writes_the_burdened_count_as_words() -> None:
    metrics = replaced(help__source__niem__seekers_burdened=share(2, 87))
    item = section(chapter(metrics), "[else_k_nobody_lt_5]", "</li>")
    assert "&lt;5" not in item
    assert "[k_gt_0]" in item


def test_the_source_shares_never_print_a_small_count() -> None:
    metrics = replaced(help__source_group__school__seekers=share(2, 170))
    sources = section(chapter(metrics), "<ul>", "</ul>")
    assert "&lt;5" not in sources
    assert "weniger als 5" in sources.lower()


# --- 5.3 diagnoses -------------------------------------------------------------------


def test_a_small_diagnosis_group_gets_the_short_text() -> None:
    metrics = replaced(
        diagnoses__diagnosis__distribution=distribution(DIAG, Ja=9, Nein=574)
    )
    found = markers(chapter(metrics))
    assert "else_kD_ge_config_min_group_size" in found
    assert "kD_ge_config_min_group_size" not in found


def test_the_diagnosis_section_names_the_top_diagnoses() -> None:
    html = chapter()
    assert "kD_ge_config_min_group_size" in markers(html)
    paragraph = section(html, "[kD_ge_config_min_group_size]", "</p>")
    assert "(45 " in paragraph


def test_the_association_sum_adds_treated_and_untreated() -> None:
    # medium 11 + 3, mild or none 2 + 4: 20 with a diagnosis, 13 of them treated
    html = chapter()
    assert "20 Platzhalter [k_mild_dx_ge_5]" in text(html)
    assert "13 Platzhalter" in text(section(html, "[k_mild_dx_ge_5]", "</p>"))


def test_the_association_sentence_needs_5_with_a_diagnosis() -> None:
    metrics = replaced(
        association__medium__diagnosis_status=distribution(
            MED, diagnosed_treated=1, diagnosed_untreated=1
        ),
        association__mildnone__diagnosis_status=distribution(
            MILD, diagnosed_treated=1, diagnosed_untreated=1
        ),
    )
    assert "k_mild_dx_ge_5" not in markers(chapter(metrics))


def test_the_treated_count_of_the_association_is_a_word_when_small() -> None:
    metrics = replaced(
        association__medium__diagnosis_status=distribution(
            MED, diagnosed_treated=2, diagnosed_untreated=12
        ),
        association__mildnone__diagnosis_status=distribution(
            MILD, diagnosed_treated=1, diagnosed_untreated=5
        ),
    )
    paragraph = section(chapter(metrics), "[k_mild_dx_ge_5]", "</p>")
    assert "&lt;5" not in paragraph
    assert "[k_gt_0]" not in paragraph  # amount() has its own markers
    assert "[value_gt_0]" in paragraph


def test_the_support_of_the_diagnosed_is_left_out_if_nobody_sought_help() -> None:
    metrics = replaced(
        help__need__distribution__diagnosed=distribution(
            HELP + ".diagnosed", HJA=0, HNEIN=74
        )
    )
    assert "count_raw_H_HJA_gt_0" not in markers(chapter(metrics))


# --- 5.4 stigma ----------------------------------------------------------------------


def test_every_stig_item_gets_a_comparison_sentence() -> None:
    html = chapter()
    assert "lines" in markers(html)
    items = section(html, "[lines]", "</ul>")
    assert items.count("<li>") == 5


def test_the_stig_comparison_is_left_out_below_30() -> None:
    small = {
        f"stigma__stig__item{i}__burdened": summary(5.0, 25, sd=2.0)
        for i in range(1, 6)
    }
    assert "lines" not in markers(chapter(replaced(**small)))


@pytest.mark.parametrize(
    ("burdened", "shown"), [(summary(3.9, 148, 2.2), True), (summary(5.0, 148), False)]
)
def test_the_use_of_the_service_is_named_if_item_5_is_lower(
    burdened: object, shown: bool
) -> None:
    metrics = replaced(stigma__stig__item5__burdened=burdened)
    assert ("v2_lower" in markers(chapter(metrics))) is shown


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (4.5, 5.0, "stig5_lower"),
        (5.0, 5.0, "stig5_similar"),
        (5.5, 4.5, "stig5_higher"),
    ],
)
def test_v10_compares_item_5_of_girls_and_boys(w: float, m: float, marker: str) -> None:
    metrics = replaced(
        stigma__stig__item5__w=summary(w, 332, 2.3),
        stigma__stig__item5__m=summary(m, 262, 2.3),
    )
    found = [x for x in markers(chapter(metrics)) if x.startswith("stig5_")]
    assert found == [marker]


def test_v11_adds_the_tail_of_its_variant() -> None:
    html = text(chapter())
    assert (
        "Platzhalter [stig1_lower] (5.9 gegenüber 6.5); Platzhalter [tail_lower]"
        in html
    )


def test_the_school_service_name_replaces_its_placeholder() -> None:
    html = chapter()
    assert "{SCHULPSYCHOLOGIE}" not in html


def test_the_references_to_appendices_resolve_in_the_whole_report() -> None:
    html = render_report()
    part = text(section(html, 'id="chap-help"', "</section>"))
    found = re.findall(r"\b[AE]\d+\b", part)
    assert found == ["E5", "E1", "A4", "E3", "E6", "E7"]
