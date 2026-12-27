"""Chapters 6 and 7, school life and resilience (R78): every text variant of the demo
templates.

The demo templates carry the logic of the content pack's templates; see
``chapter_testkit`` for the branch markers. The demo reference values (demo_study_a to
demo_study_d) are placeholders.
"""

from __future__ import annotations

import re

import pytest

from spot_report.metrics.types import MetricSet, Summary
from tests.render.chapter_testkit import (
    distribution,
    fixture_metrics,
    markers,
    render_part,
    render_report,
    replaced,
    share,
    summary,
    text,
)

DAYS = "absences.days.distribution"


def school_life(metrics: MetricSet | None = None) -> str:
    return render_part("school_life", metrics)


def resilience(metrics: MetricSet | None = None) -> str:
    return render_part("resilience", metrics)


def section(html: str, start: str, end: str) -> str:
    """The part of ``html`` from the first ``start`` to the next ``end``."""
    tail = html[html.index(start) :]
    return tail[: tail.index(end)]


def with_n_missing(metric_id: str, n_missing: int) -> Summary:
    base = fixture_metrics()[metric_id]
    assert isinstance(base, Summary)
    return Summary(
        n=base.n + base.n_missing - n_missing,
        n_missing=n_missing,
        mean=base.mean,
        sd=base.sd,
        median=base.median,
        q1=base.q1,
        q3=base.q3,
        min=base.min,
        max=base.max,
    )


# --- 6.1 absences --------------------------------------------------------------------


def test_the_key_finding_writes_small_counts_as_words() -> None:
    metrics = replaced(absences__absence__reported__nonburdened=share(3, 452))
    finding = section(school_life(metrics), '<div class="key-finding">', "</div>")
    assert "&lt;5" not in finding
    assert "weniger als 5" in finding


@pytest.mark.parametrize(
    ("long", "marker"),
    [
        ({}, "k6_ge_5"),
        ({"FE06": 2, "FE11": 1, "FE20": 0}, "k6_gt_0"),
        ({"FE06": 0, "FE11": 0, "FE20": 0}, "else_k6_gt_0"),
    ],
)
def test_the_long_absences_have_three_variants(
    long: dict[str, int], marker: str
) -> None:
    metrics = replaced(absences__days__distribution=distribution(DAYS, **long))
    found = [m for m in markers(school_life(metrics)) if "k6" in m]
    assert found == [marker]


def test_the_long_absences_are_a_share_of_all_participants() -> None:
    assert "60 Platzhalter [k6_ge_5] (10 % Platzhalter)" in text(school_life())


@pytest.mark.parametrize(
    ("burdened", "nonburdened", "expected"),
    [
        (share(84, 148), share(38, 452), ["v17_higher", "v17"]),
        (share(20, 148), share(84, 452), ["v17_lower", "v17"]),
        (share(30, 148), share(90, 452), ["v17_similar", "v17"]),
        # a group below the minimum for comparisons: no comparison
        (share(84, 148), share(10, 25), []),
    ],
)
def test_v17_compares_absences_with_and_without_burden(
    burdened: object, nonburdened: object, expected: list[str]
) -> None:
    metrics = replaced(
        absences__absence__reported__burdened=burdened,
        absences__absence__reported__nonburdened=nonburdened,
    )
    found = [m for m in markers(school_life(metrics)) if m.startswith("v17")]
    assert found == expected


@pytest.mark.parametrize(
    ("absent", "long", "marker"),
    [
        # long absences (6 or more days) as a share of the whole group: 35 % and 2 %
        (84, {}, "long_higher_and_v17_higher"),
        # longer, but not more often absent than the others: no "also"
        (20, {}, "long_higher"),
        # more often absent, but not longer: the neutral sentence
        (84, {"FE06": 2, "FE11": 1, "FE20": 0}, "else_long_higher"),
    ],
)
def test_longer_absences_have_their_own_comparison(
    absent: int, long: dict[str, int], marker: str
) -> None:
    metrics = replaced(
        absences__absence__reported__burdened=share(absent, 148),
        absences__absence__reported__nonburdened=share(84, 452)
        if absent == 20
        else share(38, 452),
        absences__days__distribution__burdened=distribution(DAYS + ".burdened", **long),
    )
    found = [m for m in markers(school_life(metrics)) if "long_higher" in m]
    assert found == [marker]


def test_nobody_with_long_absences_takes_the_singular_verb() -> None:
    metrics = replaced(
        absences__days__distribution__nonburdened=distribution(
            DAYS + ".nonburdened", FE06=0, FE11=0, FE20=0
        )
    )
    assert "[singular] Platzhalter [else_k_gt_0]" in text(school_life(metrics))


def test_the_absences_of_more_than_20_days_need_5_persons() -> None:
    assert "count_raw_AB_FE20_ge_5" in markers(school_life())
    metrics = replaced(
        absences__days__distribution__burdened=distribution(DAYS + ".burdened", FE20=3)
    )
    assert "count_raw_AB_FE20_ge_5" not in markers(school_life(metrics))


def test_the_long_absences_by_group_never_print_a_small_count() -> None:
    metrics = replaced(
        absences__days__distribution__nonburdened=distribution(
            DAYS + ".nonburdened", FE06=2, FE11=1, FE20=0
        )
    )
    paragraph = section(school_life(metrics), "[v17", "</p>")
    assert "&lt;5" not in paragraph
    assert "[k_gt_0]" in paragraph


def test_the_long_absences_name_their_group() -> None:
    assert "52 Platzhalter (35 %)" in text(school_life())


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (share(93, 332), share(29, 262), "higher"),
        (share(29, 332), share(93, 262), "lower"),
        (share(60, 332), share(50, 262), "similar"),
    ],
)
def test_v6_compares_absences_of_girls_and_boys(
    w: object, m: object, marker: str
) -> None:
    metrics = replaced(
        absences__absence__reported__w=w, absences__absence__reported__m=m
    )
    found = [x for x in markers(school_life(metrics)) if x.startswith("abs_")]
    assert found == [f"abs_{marker}"]


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (32.9, 29.5, "sbi_higher"),
        (31.0, 31.2, "sbi_similar"),
        (29.5, 32.9, "sbi_lower"),
    ],
)
def test_v7_compares_burnout_of_girls_and_boys(w: float, m: float, marker: str) -> None:
    metrics = replaced(
        burnout__sbi__total__w=summary(w, 332, 10.0),
        burnout__sbi__total__m=summary(m, 262, 10.0),
    )
    found = [x for x in markers(school_life(metrics)) if x.startswith("sbi_")]
    assert found == [marker]


# --- 6.2 burnout ---------------------------------------------------------------------


def test_table_8_shows_mean_and_sd_of_the_three_scores() -> None:
    rows = section(school_life(), 'id="tab-sbi"', "</table>")
    assert rows.count("<tr>") == 4
    assert "15.1" in rows
    assert "31.4" in rows


def test_the_level_spread_of_burnout_uses_means() -> None:
    assert "30.3 (Gym2) bis 32.4 (Gym3)" in text(school_life())


@pytest.mark.parametrize(
    ("burdened", "nonburdened", "expected"),
    [
        (summary(38.4, 148, 9.0), summary(29.2, 452, 9.0), ["v18_higher", "v18"]),
        (summary(29.0, 148, 9.0), summary(29.2, 452, 9.0), ["v18_similar", "v18"]),
        (summary(22.0, 148, 9.0), summary(29.2, 452, 9.0), ["v18_lower", "v18"]),
        (summary(38.4, 25, 9.0), summary(29.2, 452, 9.0), ["else_v18"]),
    ],
)
def test_v18_compares_burnout_with_and_without_burden(
    burdened: object, nonburdened: object, expected: list[str]
) -> None:
    metrics = replaced(
        burnout__sbi__total__burdened=burdened,
        burnout__sbi__total__nonburdened=nonburdened,
    )
    found = [m for m in markers(school_life(metrics)) if "v18" in m]
    assert found == expected


@pytest.mark.parametrize(
    ("exhaustion", "cynicism", "expected"),
    [
        # demo_study_b: exhaustion 14.0 (sd 4.0), cynicism 17.0 (sd 5.0)
        (15.1, 16.3, ["else_zE", "else_zZ", "else_eE_eZ"]),
        (14.0, 16.3, ["zE", "else_zZ", "eE_eZ"]),
        (15.1, 17.0, ["else_zE", "zZ", "else_eE_eZ"]),
        (14.0, 17.0, ["zE", "zZ", "eE_eZ"]),
    ],
)
def test_v24_places_the_burnout_means_against_the_reference(
    exhaustion: float, cynicism: float, expected: list[str]
) -> None:
    metrics = replaced(
        burnout__sbi__exhaustion=summary(exhaustion, 600, 5.1),
        burnout__sbi__cynicism=summary(cynicism, 600, 6.1),
    )
    found = [m for m in markers(school_life(metrics)) if re.search(r"z[EZ]|eE_eZ", m)]
    assert found == expected


def test_v24_compares_the_shown_mean() -> None:
    # 13.96 is shown as 14.0, the demo reference value: "on the reference"
    metrics = replaced(burnout__sbi__exhaustion=summary(13.96, 600, 5.1))
    assert "zE" in markers(school_life(metrics))


@pytest.mark.parametrize(
    ("cynicism", "expected"),
    [
        # demo_study_b: exhaustion 14.0, cynicism 17.0; exhaustion above the reference
        (18.0, "1.0 Platzhalter [else_zZ] Platzhalter."),
        (16.0, "1.0 Platzhalter [else_zZ] darunter."),
    ],
)
def test_v24_always_names_the_direction_of_the_second_domain(
    cynicism: float, expected: str
) -> None:
    metrics = replaced(
        burnout__sbi__exhaustion=summary(15.1, 600, 5.1),
        burnout__sbi__cynicism=summary(cynicism, 600, 6.1),
    )
    paragraph = text(section(school_life(metrics), "[else_zE]", "</p>"))
    assert expected in paragraph


# --- chapter 7 -----------------------------------------------------------------------


@pytest.mark.parametrize(("missing", "shown"), [(24, True), (0, False)])
def test_the_base_is_named_only_with_missing_answers(missing: int, shown: bool) -> None:
    metrics = replaced(
        resilience__res__total=with_n_missing("resilience.res.total", missing)
    )
    assert ("m_R_n_missing_gt_0" in markers(resilience(metrics))) is shown


def test_the_base_names_those_who_answered_not_those_who_did_not() -> None:
    metrics = replaced(resilience__res__total=with_n_missing("resilience.res.total", 3))
    paragraph = text(section(resilience(metrics), "[m_R_n_missing_gt_0]", "</p>"))
    assert re.findall(r"\d+", paragraph) == ["0", "597"]


def test_table_9_has_five_groups_and_the_reference_row() -> None:
    rows = section(resilience(), 'id="tab-res"', "</table>")
    assert rows.count("<tr>") == 6
    assert '<tr class="ref">' in rows
    assert "2 000" in rows or "2000" in rows


@pytest.mark.parametrize(
    ("burdened", "marker"),
    [
        (summary(19.4, 139, 7.6), "v_lower"),
        (summary(27.0, 139, 7.6), "v_similar"),
        (summary(35.0, 139, 7.6), "v_higher"),
    ],
)
def test_v3_describes_the_resilience_difference(burdened: object, marker: str) -> None:
    metrics = replaced(resilience__res__total__burdened=burdened)
    found = [m for m in markers(resilience(metrics)) if m.startswith("v_")]
    assert found == [marker]


@pytest.mark.parametrize(
    ("mean", "expected"),
    [
        # demo_study_c: 22.0 (sd 6), demo_study_d: 26.0 (sd 6)
        (25.6, ["else_z1", "else_z2", "else_e1_e2"]),
        (22.0, ["z1", "else_z2", "else_e1_e2"]),
        (26.0, ["else_z1", "z2", "else_e1_e2"]),
        (
            24.0,
            [
                "else_z1",
                "else_z2",
                "e1_e2",
                "e1_in_very_small_small_and_e2_in_very_small_small",
            ],
        ),
    ],
)
def test_v19_places_the_resilience_mean_against_the_references(
    mean: float, expected: list[str]
) -> None:
    metrics = replaced(resilience__res__total=summary(mean, 576, 7.9))
    found = [m for m in markers(resilience(metrics)) if re.search(r"z[12]|e1", m)]
    assert found == expected


def test_v19_is_left_out_for_a_hidden_group() -> None:
    metrics = replaced(resilience__res__total=summary(25.0, 8))
    assert not [m for m in markers(resilience(metrics)) if "z1" in m]


@pytest.mark.parametrize(
    ("w", "m", "marker"),
    [
        (24.8, 26.7, "res_lower"),
        (25.6, 25.7, "res_similar"),
        (26.7, 24.8, "res_higher"),
    ],
)
def test_v8_compares_resilience_of_girls_and_boys(
    w: float, m: float, marker: str
) -> None:
    metrics = replaced(
        resilience__res__total__w=summary(w, 318, 7.5),
        resilience__res__total__m=summary(m, 252, 8.2),
    )
    found = [x for x in markers(resilience(metrics)) if x.startswith("res_")]
    assert found == [marker]


def test_the_chapters_show_figures_5_6_and_7() -> None:
    html = school_life() + resilience()
    for key in ("abb_fehltage_gruppe", "abb_burnout_gruppen", "abb_resilienz_gruppen"):
        assert f'id="fig-{key}"' in html


def test_the_references_to_appendix_e_resolve_in_the_whole_report() -> None:
    html = render_report()
    part = text(section(html, 'id="chap-school_life"', "</section>"))
    assert re.findall(r"\b[AE]\d+\b", part) == ["E2", "E8", "E9", "E10"]
    part = text(section(html, 'id="chap-resilience"', "</section>"))
    assert re.findall(r"\b[AE]\d+\b", part) == ["E11"]
