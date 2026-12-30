"""Cover rows and chapters 1 to 3 (R75): every text variant of the demo templates.

The demo templates carry the logic of the content pack's templates; see
``chapter_testkit`` for the branch markers.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from spot_report.reports import INITIAL_REPORT
from tests.present.context_testkit import DEMO_PACK, demo_context, manifest_data
from tests.render.chapter_testkit import (
    HIDDEN,
    blocks,
    distribution,
    fixture_metrics,
    markers,
    only,
    render_part,
    render_report,
    replaced,
    share,
    summary,
    text,
)

# --- the metric lists of the report definition ---------------------------------------


@pytest.mark.parametrize(
    "chapter", [c for c in INITIAL_REPORT.chapters if c.metrics], ids=lambda c: c.key
)
def test_a_chapter_renders_with_only_its_listed_metrics(chapter: object) -> None:
    html = render_part(chapter.key, only(chapter.metrics))  # type: ignore[attr-defined]
    assert f'id="chap-{chapter.key}"' in html  # type: ignore[attr-defined]


def test_the_listed_metric_ids_exist() -> None:
    metrics = fixture_metrics()
    for chapter in INITIAL_REPORT.chapters:
        assert set(chapter.metrics) <= set(metrics), chapter.key


# --- cover ---------------------------------------------------------------------------


def cover(html: str) -> str:
    return html[html.index('<table class="cover-meta">') : html.index("</table>")]


def test_the_cover_rows_come_from_the_pack_template() -> None:
    rows = cover(render_report())
    assert rows.count("<tr>") == 8
    assert "75 % (600 Platzhalter 800)" in text(rows)
    assert "[wave_fieldwork_start]" not in rows


def test_the_cover_names_the_start_of_the_fieldwork_if_known() -> None:
    manifest = manifest_data(fieldwork_start="2026-05-04")
    assert "[wave_fieldwork_start]" in cover(render_report(manifest=manifest))


def test_without_a_cover_template_the_default_rows_are_shown(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    (pack / "reports" / "initial" / "cover_meta.html").unlink()
    rows = cover(render_report(pack=pack))
    assert rows.count("<tr>") == len(demo_context(pack)["cover"]["meta"])


# --- chapter 1 -----------------------------------------------------------------------


def statements(metrics: object = None) -> list[str]:
    return blocks(render_part("core", metrics), "core")  # type: ignore[arg-type]


def test_core_has_six_statements_and_the_selection_note() -> None:
    html = render_part("core")
    assert len(blocks(html, "core")) == 6
    assert '<div class="note-box">' in html


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (share(113, 332), share(34, 262), "v_higher"),
        (share(34, 332), share(80, 262), "v_lower"),
        (share(60, 332), share(50, 262), "v_similar"),
    ],
)
def test_statement_3_compares_girls_and_boys_by_rule_a(
    w: object, m: object, marker: str
) -> None:
    metrics = replaced(
        symptoms__combined__burdened__w=w, symptoms__combined__burdened__m=m
    )
    assert markers(statements(metrics)[2]) == [marker]


def test_statement_3_has_no_comparison_below_30() -> None:
    metrics = replaced(symptoms__combined__burdened__m=share(10, 29))
    assert markers(statements(metrics)[2]) == []


def test_statement_1_and_4_never_print_a_small_count() -> None:
    metrics = replaced(
        symptoms__combined__burdened=share(3, 600),
        absences__absence__reported=share(0, 600),
    )
    first, _, _, fourth, _, _ = statements(metrics)
    assert "&lt;5" not in first.split('class="core-text">')[1].split("</p>")[0]
    assert "[k_gt_0]" in first
    assert "[else_k_gt_0]" in fourth


def title(statement: str) -> str:
    return statement.split('class="core-title">')[1].split("</p>")[0]


def body(statement: str) -> str:
    return statement.split('class="core-text">')[1].split("</p>")[0]


HB = "help.need.distribution.burdened"


def test_statement_5_uses_rule_d_or_the_sentence_for_nobody() -> None:
    assert markers(title(statements()[4])) == ["else_count_raw_HB_HNEIN_0"]
    nobody = replaced(help__need__distribution__burdened=distribution(HB, HNEIN=0))
    assert markers(title(statements(nobody)[4])) == ["count_raw_HB_HNEIN_0"]


def test_statement_5_with_a_hidden_group_has_the_replacement_sentence_once() -> None:
    hidden = replaced(
        help__need__distribution__burdened=distribution(HB, HJA=3, HNEIN=3, HNOAN=0)
    )
    fifth = statements(hidden)[4]
    assert text(title(fifth)) == HIDDEN
    assert text(fifth).count(HIDDEN) == 1
    assert 'class="core-text"' not in fifth
    assert " \u2013 " not in text(fifth)


def test_statement_5_splits_those_without_support_by_diagnosis() -> None:
    fifth = body(statements()[4])
    assert markers(fifth) == ["burdened", "some", "with", "split", "without"]
    found = text(fifth)
    assert found.startswith("148 Platzhalter")
    assert "53 Platzhalter [some] (36 %)" in found
    assert "13 Platzhalter 57 Platzhalter [with] (23 %)" in found
    assert "40 Platzhalter 91 Platzhalter [without] (44 %)." in found


@pytest.mark.parametrize("group", ["burdened_diagnosed", "burdened_not_diagnosed"])
def test_statement_5_has_no_split_if_one_group_is_hidden(group: str) -> None:
    metric_id = f"help.need.distribution.{group}"
    small = distribution(metric_id, HJA=4, HNEIN=5, HNOAN=0)
    metrics = replaced(**{metric_id.replace(".", "__"): small})
    fifth = body(statements(metrics)[4])
    assert markers(fifth) == ["burdened", "some", "no_split"]
    assert HIDDEN not in text(fifth)


def test_statement_5_has_no_split_if_nobody_went_without_support() -> None:
    nobody = replaced(help__need__distribution__burdened=distribution(HB, HNEIN=0))
    assert markers(body(statements(nobody)[4])) == ["burdened", "nobody"]


def test_statement_4_uses_the_singular_verb_for_nobody() -> None:
    assert "[singular]" not in body(statements()[3])
    nobody = replaced(absences__absence__reported__burdened=share(0, 148))
    assert "[singular]" in body(statements(nobody)[3])


def test_statement_3_replaces_a_hidden_gender_in_the_title() -> None:
    hidden = replaced(symptoms__combined__burdened__m=share(2, 7))
    assert text(title(statements(hidden)[2])) == HIDDEN


def test_statement_5_writes_small_counts_as_words() -> None:
    metrics = replaced(
        help__need__distribution__burdened=distribution(
            "help.need.distribution.burdened", HNEIN=3
        ),
        help__need__distribution__burdened_not_diagnosed=distribution(
            "help.need.distribution.burdened_not_diagnosed", HNEIN=0
        ),
    )
    fifth = statements(metrics)[4]
    assert "&lt;5" not in body(fifth)
    assert "%" not in body(fifth).split("[split]")[1]
    assert "Platzhalter [k_gt_0]" in body(fifth)


@pytest.mark.parametrize(
    ("burdened", "marker"),
    [
        (summary(19.4, 139), "v_in_lower_higher_and_e"),
        (summary(27.0, 139), "v_similar"),
        (summary(35.0, 139), "v_in_lower_higher_and_e"),
    ],
)
def test_statement_6_describes_the_resilience_difference(
    burdened: object, marker: str
) -> None:
    metrics = replaced(resilience__res__total__burdened=burdened)
    assert markers(statements(metrics)[5])[0] == marker


def test_statement_6_has_no_difference_sentence_below_30() -> None:
    metrics = replaced(resilience__res__total__burdened=summary(19.4, 25))
    assert markers(statements(metrics)[5])[0] == "else_mu_is_none"


@pytest.mark.parametrize(
    ("mean", "marker"),
    [
        (20.0, "mu_lt_a"),
        (24.0, "a_le_mu_le_b"),
        (26.0, "a_le_mu_le_b"),
        (26.1, "else_mu_lt_a"),
    ],
)
def test_statement_6_places_the_mean_against_the_references(
    mean: float, marker: str
) -> None:
    metrics = replaced(resilience__res__total=summary(mean, 576, sd=6.0))
    assert marker in markers(statements(metrics)[5])


def test_statement_6_compares_the_rounded_mean() -> None:
    # 21.96 is shown as 22.0, which equals the lower demo reference value: "between".
    metrics = replaced(resilience__res__total=summary(21.96, 576, sd=6.0))
    assert "a_le_mu_le_b" in markers(statements(metrics)[5])


def test_statement_6_with_a_hidden_group_has_no_comparison() -> None:
    metrics = replaced(resilience__res__total=summary(25.0, 8))
    sixth = statements(metrics)[5]
    assert "else_mu_is_none" not in markers(sixth)
    assert HIDDEN in text(sixth)


# --- chapter 2 -----------------------------------------------------------------------


@pytest.mark.parametrize(("diverse", "shown"), [(6, True), (0, True), (12, False)])
def test_intro_explains_the_total_column_while_divers_is_small(
    diverse: int, shown: bool
) -> None:
    metrics = replaced(
        demography__gender__distribution=distribution(
            "demography.gender.distribution", D=diverse
        )
    )
    found = markers(render_part("intro", metrics))
    assert (
        found == ["count_raw_demography_gender_distribution_D_lt_config_min_group_size"]
    ) is shown


def test_intro_names_the_minimum_group_size() -> None:
    html = render_part("intro", privacy=None)
    assert " 10 " in text(html)


# --- chapter 3 -----------------------------------------------------------------------


def test_participation_with_every_level_above_half_has_no_caution() -> None:
    assert "low" not in markers(render_part("participation"))


def test_participation_names_the_levels_below_half() -> None:
    metrics = replaced(
        demography__level__distribution=distribution(
            "demography.level.distribution", Gym2=90, Gym4=80
        )
    )
    html = render_part("participation", metrics)
    assert "low" in markers(html)
    assert "Gym2 Platzhalter Gym4" in text(html) or "Gym2 und Gym4" in text(html)


@pytest.mark.parametrize(
    ("diverse", "expected"),
    [
        (0, []),
        (3, ["nd_lt_config_min_group_size"]),
        (6, ["nd_lt_config_min_group_size"]),
        (12, ["else_nd_lt_config_min_group_size"]),
    ],
)
def test_participation_describes_divers_by_size(
    diverse: int, expected: list[str]
) -> None:
    metrics = replaced(
        demography__gender__distribution=distribution(
            "demography.gender.distribution", D=diverse
        )
    )
    found = [
        m
        for m in markers(render_part("participation", metrics))
        if m.startswith(("nd_", "else_nd"))
    ]
    assert found == expected


def test_participation_never_prints_a_small_divers_count_in_text() -> None:
    metrics = replaced(
        demography__gender__distribution=distribution(
            "demography.gender.distribution", D=3
        )
    )
    html = render_part("participation", metrics)
    paragraph = html.split("[nd_lt_config_min_group_size]")[0].rsplit("<p>", 1)[1]
    assert "&lt;5" not in paragraph
    assert "[k_gt_0]" in html


def test_participation_mentions_english_answers_only_if_there_are_some() -> None:
    marker = "count_raw_demography_language_distribution_en_gt_0"
    assert marker in markers(render_part("participation"))
    metrics = replaced(
        demography__language__distribution=distribution(
            "demography.language.distribution", en=0
        )
    )
    assert marker not in markers(render_part("participation", metrics))


def test_participation_tables_mark_small_cells_and_add_the_footnote() -> None:
    html = render_part("participation")
    assert '<span class="lt5">&lt;5</span>' in html
    assert 'class="table-note"' in html
    assert '<span class="lbl">Platzhalter 1:</span>' in html


def test_participation_rates_per_level_are_shown_even_below_5() -> None:
    metrics = replaced(
        demography__level__distribution=distribution(
            "demography.level.distribution", Gym4=3
        )
    )
    html = render_part("participation", metrics)
    row = html.split("<td>Gym4</td>")[1].split("</tr>")[0]
    assert '<span class="lt5">&lt;5</span>' in row
    assert "2&nbsp;%" in row
