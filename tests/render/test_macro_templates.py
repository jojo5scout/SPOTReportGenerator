"""The report macros rendered from templates, with hand-made metric sets."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Any

import jinja2
import pytest

from spot_report.metrics.types import MetricSet
from spot_report.present.charts.render import svg_data_uri
from spot_report.present.formatting import DEFAULT_FORMAT
from spot_report.present.macro_context import (
    MacroError,
    MissingContextError,
    UnknownMetricError,
)
from spot_report.present.macro_values import RawValueError
from spot_report.present.macros import install_report_helpers
from spot_report.present.privacy import PrivacyConfig
from spot_report.present.rules import RULES
from spot_report.render.environment import (
    DEFAULT_TEMPLATES_DIR,
    ReportEnvironment,
    build_environment,
    render_two_pass,
)
from tests.present.macro_testkit import (
    dist,
    full_crosstab,
    gender_distribution,
    make_labels,
    make_references,
    prop,
    respondents,
    summ,
)

ID = "symptoms.combined.burdened"


def context(extra: dict[str, Any] | None = None, **override: Any) -> dict[str, Any]:  # noqa: ANN401
    metrics = {
        **respondents(600),
        **gender_distribution(4),
        **full_crosstab(ID, diverse=False),
        "a.b.p25": prop(148, 600),
        "a.b.p4": prop(4, 600),
        "a.b.p0": prop(0, 600),
        "a.b.p1pct": prop(5, 1100),
        "a.b.hidden": prop(3, 9),
        "a.b.dist": dist(HJA=57, HNEIN=3, HNOAN=0),
        "a.b.mean": summ(576, 25.64, 6.04),
        "a.b.small_mean": summ(9, 20.0),
        "a.b.share.w": prop(34, 100),
        "a.b.share.m": prop(13, 100),
        "a.b.share_s.w": prop(10, 29),
        "a.b.share_s.m": prop(9, 100),
        **(extra or {}),
    }
    values: dict[str, Any] = {
        "ID": ID,
        "metrics": MetricSet(metrics),
        "labels": make_labels(),
        "privacy": PrivacyConfig(),
        "number_format": DEFAULT_FORMAT,
        "rules": RULES,
        "school": {
            "school_psychology": "School psychology",
            "school_social_work": "SSW",
        },
        "references": make_references(),
    }
    values.update(override)
    return values


def render(tmp_path: Path, source: str, ctx: dict[str, Any] | None = None) -> str:
    """Render ``source`` as a chapter template in a fresh environment."""
    (tmp_path / "chapter.html").write_text(source, encoding="utf-8")
    env = build_environment(tmp_path)
    install_report_helpers(env)
    return render_two_pass(env, "chapter.html", ctx if ctx is not None else context())


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# -- value macros --------------------------------------------------------------------


def test_value_macros_render(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ count('a.b.p25') }}|{{ pct('a.b.p25') }}|{{ kp('a.b.p25') }}|"
        "{{ pk('a.b.p25') }}|{{ cell('a.b.p25') }}|{{ n('a.b.p25') }}|"
        "{{ mean('a.b.mean') }}|{{ sd('a.b.mean') }}|{{ median('a.b.mean') }}|"
        "{{ mcell('a.b.mean') }}|{{ num(61.24, 1) }}|{{ ref_pct('study.female', 1) }}",
    )
    assert out == (
        "148|25\u00a0%|148 (25\u00a0%)|25\u00a0% (148)|25\u00a0% (n = 600)|600|"
        "25.6|6.0|25.6|25.6 (n = 576)|61.2|25.6\u00a0%"
    )


def test_groups_below_ten_show_a_dash(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ count('a.b.hidden') }}|{{ kp('a.b.hidden') }}|{{ cell('a.b.hidden') }}|"
        "{{ n('a.b.hidden') }}|{{ mean('a.b.small_mean') }}|"
        "{{ mcell('a.b.small_mean') }}",
    )
    assert out == "\u2013|\u2013|\u2013|\u2013|\u2013|\u2013"


def test_counts_of_one_to_four_zero_and_a_share_of_zero(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ count('a.b.p4') }}|{{ kp('a.b.p4') }}|{{ pk('a.b.p4') }}|"
        "{{ pct('a.b.p4') }}|"
        "{{ kp_words('a.b.p4') }}|{{ count('a.b.p0') }}|{{ kp('a.b.p0') }}|"
        "{{ kp_words('a.b.p0') }}|{{ pct('a.b.p1pct') }}|{{ kp('a.b.p1pct') }}",
    )
    # the autoescaper writes < as &lt;
    assert out == (
        "&lt;5|&lt;5|&lt;5|&lt;5|fewer than five|0|0|nobody|"
        "&lt;1\u00a0%|5 (&lt;1\u00a0%)"
    )


def test_distribution_categories_and_sums(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ kp('a.b.dist', 'HJA') }}|{{ kp('a.b.dist', 'HNEIN') }}|"
        "{{ count_sum('a.b.dist', ['HNEIN', 'HNOAN']) }}|"
        "{{ pk_sum('a.b.dist', ['HJA', 'HNEIN']) }}|"
        "{{ kp_of('a.b.dist', 'HJA', 600) }}|"
        "{{ pct_sum_of('a.b.dist', ['HJA'], 'a.b.p25') }}|"
        "{{ kp_not('a.b.p25') }}|{{ kp_of_all('a.b.dist', 'HJA') }}",
    )
    assert out == (
        "57 (95\u00a0%)|&lt;5|&lt;5|100\u00a0% (60)|57 (10\u00a0%)|"
        "10\u00a0%|452 (75\u00a0%)|57 (10\u00a0%)"
    )


def test_filters(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ 8 | zahlwort }}|{{ 0 | lt5 }}|{{ 3 | lt5 }}|{{ 7 | lt5 }}|"
        "{{ d | date }}|{{ iso | date }}|{{ ['A', 'B', 'C'] | join_de }}|"
        "{{ join_de(['A', 'B']) }}",
        context(d=date(2026, 11, 2), iso="2026-05-15"),
    )
    assert out == ("eight|0|&lt;5|7|2. month11 2026|15. month5 2026|A, B and C|A and B")


def test_a_template_may_not_print_a_raw_count(tmp_path: Path) -> None:
    with pytest.raises(RawValueError):
        render(tmp_path, "{{ count_raw('a.b.p4') }}")
    with pytest.raises(RawValueError):
        render(tmp_path, "{{ sd_raw('a.b.mean') }}")
    # but it can be used in conditions and in arithmetic for shares
    out = render(
        tmp_path,
        "{% if count_raw('a.b.p4') < 5\u00a0%}few{% endif %}|"
        "{{ num(100 * count_raw('a.b.p25') / 600) }}",
    )
    assert out == "few|25"


def test_unknown_metric_id_names_the_id(tmp_path: Path) -> None:
    with pytest.raises(UnknownMetricError, match=r"no\.such\.id"):
        render(tmp_path, "{{ kp('no.such.id') }}")


def test_missing_context_key_is_named(tmp_path: Path) -> None:
    ctx = context()
    del ctx["privacy"]
    with pytest.raises(MissingContextError, match="privacy"):
        render(tmp_path, "{{ count('a.b.p25') }}", ctx)


def test_a_larger_minimum_group_size_from_the_context(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ n('a.b.share.w') }}|{{ pct('a.b.share.w') }}",
        context(privacy=PrivacyConfig(150)),
    )
    assert out == "\u2013|\u2013"


# -- comparisons ---------------------------------------------------------------------


def test_comparison_macros(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ cmp_share('a.b.share.w', 'a.b.share.m') }}|"
        "{{ cmp_share('a.b.share_s.w', 'a.b.share_s.m') }}|"
        "{{ share_phrase('a.b.p25').text }} {{ share_phrase('a.b.p25').verb }}|"
        "{{ share_phrase('a.b.hidden') }}|{{ effect_value(0.9) }}|"
        "{{ cmp_word('effect', 'large') }}",
    )
    assert out == "higher|None|[from_20_to_29] has|None|large|big"


def test_gender_sentence_renders_and_is_left_out_for_none(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ gender_sentence('a.b.share', 'share', 'H', 'S', 'L') }}|"
        "{{ gender_sentence('a.b.share_s', 'share', 'H', 'S', 'L') }}|",
    )
    assert out == "H (34\u00a0% versus 13\u00a0%).||"


# -- text helpers ---------------------------------------------------------------------


def test_text_helpers_render(tmp_path: Path) -> None:
    extra = {
        "a.b.k": prop(32, 600),
        "diagnoses.type.depr": prop(45, 600),
        "diagnoses.type.angs": prop(32, 600),
        "diagnoses.type.adhs": prop(3, 600),
        "diagnoses.type.other": prop(99, 600),
        "help.source.psyo.seekers": prop(43, 170),
        "help.source.bera.seekers": prop(17, 170),
    }
    out = render(
        tmp_path,
        "{{ sentence_count('a.b.k') }}|{{ sentence_nobody('a.b.p0') }}|"
        "{{ top_diagnoses(3) }}|{{ diagnosis_codes_sorted() | join(',') }}|"
        "{{ top_source('professional', 'seekers') }}|{{ help_label('SCHU') }}|"
        "{{ level_subgroups(labels.levels) | map('first') | join(',') }}",
        context(extra),
    )
    assert out == (
        "That is 32 pupils.||Depression (45 persons) and Anxiety (32)|"
        "DEPR,ANGS,ADHS,other|to a psychologist (43; 25\u00a0%)|School psychology|"
        ".gym1,.gym2,.gym3,.gym4"
    )


# -- HTML macros -----------------------------------------------------------------------


def test_crosstab_without_the_diverse_column(tmp_path: Path) -> None:
    html = collapse(render(tmp_path, "{{ crosstab(ID, 'share') }}"))
    assert '<table class="data sg">' in html
    assert "<th>Level</th>" in html
    assert 'class="num">Girls</th>' in html
    assert "Diverse" not in html
    assert '<tr class="total"><td><strong>All levels</strong></td>' in html
    assert '<td class="num">40 % <span class="n">(n = 100)</span></td>' in html
    assert "table-note" not in html  # no <5, no footnote


def test_crosstab_with_the_diverse_column_from_ten(tmp_path: Path) -> None:
    ctx = context(
        {**gender_distribution(10), **full_crosstab(ID, diverse=True)},
    )
    html = collapse(render(tmp_path, "{{ crosstab(ID, 'share') }}", ctx))
    assert 'class="num">Diverse</th>' in html
    assert html.count('<td class="num">') == 5 * 4  # five rows, four value cells


def test_crosstab_marks_small_counts_hidden_groups_and_adds_the_footnote(
    tmp_path: Path,
) -> None:
    ctx = context(
        full_crosstab(ID, diverse=False, small={".gym2_m": (3, 59), ".gym4_w": (2, 9)})
    )
    html = collapse(render(tmp_path, "{{ crosstab(ID, 'share') }}", ctx))
    assert '<span class="lt5">&lt;5</span> <span class="n">(n = 59)</span>' in html
    assert '<td class="num"><span class="dash">\u2013</span></td>' in html
    assert (
        '<p class="table-note"><em>Values below 5 are shown as &lt;5.</em></p>' in html
    )


def test_crosstab_mean_and_caption(tmp_path: Path) -> None:
    score = "resilience.res.total"
    extra: dict[str, Any] = {}
    for suffix in ("", ".w", ".m"):
        extra[f"{score}{suffix}"] = summ(576, 25.64)
    for level in ("gym1", "gym2", "gym3", "gym4"):
        for suffix in ("", "_w", "_m"):
            extra[f"{score}.{level}{suffix}"] = summ(90, 24.5)
    html = collapse(
        render(
            tmp_path,
            "{{ crosstab(SCORE, 'mean', caption='A <caption>') }}",
            context(extra, SCORE=score),
        )
    )
    assert "<caption>A &lt;caption&gt;</caption>" in html
    assert '<td class="num">24.5 <span class="n">(n = 90)</span></td>' in html


def test_box(tmp_path: Path) -> None:
    html = collapse(
        render(
            tmp_path,
            "{% call box('The title') %}<p>Body {{ count('a.b.p25') }}</p>"
            "{% endcall %}",
        )
    )
    assert html == (
        '<aside class="callout"> <p class="callout-title">The title</p> '
        "<p>Body 148</p> </aside>"
    )


def test_figure_numbers_and_forward_references(tmp_path: Path) -> None:
    out = collapse(
        render(
            tmp_path,
            "See figure {{ fig_ref('second') }}. "
            "{{ figure('first', 'T1', 'Legend <1>') }}"
            "{{ figure('second', 'T2', '') }}",
        )
    )
    assert "See figure 2." in out
    assert (
        '<figure class="fig" id="fig-first"> '
        '<figcaption><strong><span class="lbl">Figure 1:</span> T1</strong> '
        "Legend &lt;1&gt;</figcaption>" in out
    )
    assert '<span class="lbl">Figure 2:</span> T2</strong></figcaption>' in out


def test_figure_graphic_comes_from_the_context(tmp_path: Path) -> None:
    ctx = context(figures={"first": "<svg>chart</svg>"})
    out = collapse(render(tmp_path, "{{ figure('first', 'T', 'C') }}", ctx))
    uri = svg_data_uri("<svg>chart</svg>")
    assert (
        f'<figure class="fig" id="fig-first"> <img alt="" src="{uri}"> <figcaption>'
        in out
    )
    with pytest.raises(MacroError, match="second"):
        render(tmp_path, "{{ figure('second', 'T', 'C') }}", ctx)


def test_bibliography(tmp_path: Path) -> None:
    out = collapse(
        render(
            tmp_path,
            "{{ bibliography(ref, sections=['Further', 'Empty', 'Instruments']) }}",
            context(ref={"study": {"female": 1}}),
        )
    )
    assert out == (
        '<p class="lit-group">Further</p> '
        '<ul class="refs"> <li>Citation &lt;B&gt;</li> </ul> '
        '<p class="lit-group">Empty</p> '
        '<p class="lit-group">Instruments</p> '
        '<ul class="refs"> <li>Citation A</li> </ul>'
    )


def test_bibliography_links_keep_the_look_of_the_text() -> None:
    css = (DEFAULT_TEMPLATES_DIR / "css" / "report.css").read_text(encoding="utf-8")
    assert ".refs a { color: inherit; }" in css


def test_bibliography_without_sections_lists_all_in_order(tmp_path: Path) -> None:
    out = render(tmp_path, "{{ bibliography(ref) }}", context(ref=None))
    assert out.index("Instruments") < out.index("Further") < out.index("Empty")


def test_bibliography_unknown_section_is_named(tmp_path: Path) -> None:
    with pytest.raises(MacroError, match="Missing section"):
        render(
            tmp_path,
            "{{ bibliography(ref, sections=['Missing section']) }}",
            context(ref=1),
        )


# -- sentences with a hidden group -----------------------------------------------------

REPLACEMENT = "This group has fewer than 10 pupils."


def test_a_sentence_without_a_hidden_group_is_printed_as_it_is(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "One.{% call sentence() %} There are {{ kp('a.b.p25') }} <b>x</b>."
        "{% endcall %}",
    )
    assert out == "One. There are 148 (25\u00a0%) <b>x</b>."


@pytest.mark.parametrize(
    "value",
    [
        "count('a.b.hidden')",
        "pct_words('a.b.hidden')",
        "kp_words('a.b.hidden')",
        "n('a.b.hidden')",
        "mean('a.b.small_mean')",
        "mcell('a.b.small_mean')",
        "sentence_count('a.b.hidden')",
        "kp_not('a.b.hidden')",
        "pct_of('a.b.p25', none, 'a.b.hidden')",
    ],
)
def test_a_hidden_value_replaces_the_whole_sentence(tmp_path: Path, value: str) -> None:
    out = render(
        tmp_path,
        "One.{% call sentence() %} There are {{ " + value + " }} of 600.{% endcall %}"
        "{% call sentence() %} Then {{ count('a.b.p25') }}.{% endcall %}",
    )
    assert out == f"One. {REPLACEMENT} Then 148."


def test_the_replacement_names_the_configured_minimum(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{% call sentence() %}{{ count('a.b.share_s.w') }}.{% endcall %}",
        context(privacy=PrivacyConfig(min_group_size=30)),
    )
    assert out == "This group has fewer than 30 pupils."


def test_a_hidden_value_before_the_sentence_does_not_count(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ count('a.b.hidden') }}{% call sentence() %}{{ n('a.b.p25') }}{% endcall %}",
    )
    assert out == "\u2013600"


def test_a_sentence_in_a_sentence_is_replaced_alone(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{% call sentence() %}{{ n('a.b.p25') }}: "
        "{% call sentence() %}{{ n('a.b.hidden') }}{% endcall %}{% endcall %}",
    )
    assert out == f"600: {REPLACEMENT}"


# -- the <5 footnote per table ----------------------------------------


TABLES = (
    "{{ tab() }}:{{ kp('a.b.p4') }}:{% if table_has_lt5() %}[note]{% endif %}|"
    "{{ tab() }}:{{ kp('a.b.p25') }}:{% if table_has_lt5() %}[note]{% endif %}|"
    "{{ tab() }}:{{ kp('a.b.p25') }}:{{ kp('a.b.p4') }}:"
    "{% if table_has_lt5() %}[note]{% endif %}"
)


def test_table_has_lt5_is_per_table(tmp_path: Path) -> None:
    out = render(tmp_path, TABLES)
    assert out == "1:&lt;5:[note]|2:148 (25\u00a0%):|3:148 (25\u00a0%):&lt;5:[note]"


def test_a_lt5_in_running_text_does_not_reach_the_next_numbered_table(
    tmp_path: Path,
) -> None:
    out = render(
        tmp_path,
        "{{ kp('a.b.p4') }} {{ tab() }}:{{ kp('a.b.p25') }}:"
        "{% if table_has_lt5() %}[note]{% endif %}",
    )
    assert out.endswith("1:148 (25\u00a0%):")


def test_begin_table_is_for_fixed_numbered_tables(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ kp('a.b.p4') }}{{ begin_table() }}{{ kp('a.b.p25') }}"
        "{% if table_has_lt5() %}[note]{% endif %}|"
        "{{ kp('a.b.p4') }}{% if table_has_lt5() %}[note]{% endif %}",
    )
    assert out == "&lt;5148 (25\u00a0%)|&lt;5[note]"


def test_footnote_lt5_prints_the_pack_text_and_ends_the_table(tmp_path: Path) -> None:
    out = collapse(
        render(
            tmp_path,
            "{{ tab() }}{{ kp('a.b.p4') }}{{ footnote_lt5() }}"
            "{% if table_has_lt5() %}[again]{% endif %}",
        )
    )
    assert (
        '<p class="table-note"><em>Values below 5 are shown as &lt;5.</em></p>' in out
    )
    assert "[again]" not in out


def test_numbered_tables_keep_their_numbers(tmp_path: Path) -> None:
    out = render(
        tmp_path,
        "{{ tab('x') }} {{ tab('y', appendix='E') }} "
        "{{ tab_ref('y') }} {{ tab_ref('x') }}",
    )
    assert out == "1 E1 E1 1"


# -- installation and templates ----------------------------------------


def test_installing_twice_is_an_error(tmp_path: Path) -> None:
    env = build_environment(tmp_path)
    install_report_helpers(env)
    with pytest.raises(ValueError, match="already installed"):
        install_report_helpers(env)


def test_numbering_functions_are_still_the_numbering(tmp_path: Path) -> None:
    env: ReportEnvironment = build_environment(tmp_path)
    install_report_helpers(env)
    for name in ("tab_ref", "fig", "fig_ref"):
        assert getattr(env.globals[name], "__self__", None) is env.numbering
    assert env.globals["tab"].__wrapped__.__self__ is env.numbering  # type: ignore[attr-defined]


def test_helper_names_are_registered(tmp_path: Path) -> None:
    env = build_environment(tmp_path)
    install_report_helpers(env)
    expected_globals = [
        "count",
        "pct",
        "kp",
        "pk",
        "pk_sum",
        "kp_words",
        "cell",
        "n",
        "mean",
        "sd",
        "median",
        "mcell",
        "num",
        "ref_pct",
        "count_raw",
        "sd_raw",
        "count_sum_raw",
        "count_sum",
        "pct_sum_of",
        "kp_sum_of",
        "pct_of",
        "kp_of",
        "kp_not",
        "kp_of_all",
        "cmp_share",
        "cmp_mean",
        "effect",
        "effect_value",
        "share_phrase",
        "gender_sentence",
        "sentence_count",
        "sentence_nobody",
        "range_text",
        "levels_all_ge5",
        "level_gender_note",
        "level_subgroups",
        "top_source",
        "top_diagnoses",
        "top_categories",
        "diagnosis_codes_sorted",
        "help_label",
        "join_de",
        "crosstab",
        "footnote_lt5",
        "table_has_lt5",
        "figure",
        "box",
        "bibliography",
    ]
    assert [name for name in expected_globals if name not in env.globals] == []
    assert {"zahlwort", "lt5", "date", "join_de"} <= set(env.filters)


def test_macro_files_load_from_the_public_templates() -> None:
    env = build_environment(None)
    for name in ("macros/layout.html", "macros/tables.html"):
        env.get_template(name)
    assert (DEFAULT_TEMPLATES_DIR / "macros" / "layout.html").is_file()


def test_the_macro_templates_are_strict_about_missing_values() -> None:
    env = build_environment(None)
    with pytest.raises(jinja2.UndefinedError):
        env.from_string(
            "{% from 'macros/layout.html' import box %}{{ box('t', missing_body) }}"
        ).render()


def test_no_template_rounds_in_jinja() -> None:
    """ADR 0005 3.12: Jinja's round is half-even; rounding is present/formatting.py."""
    pattern = re.compile(r"\|\s*round\b|\bround\s*\(")
    offenders = [
        str(path.relative_to(DEFAULT_TEMPLATES_DIR))
        for path in sorted(DEFAULT_TEMPLATES_DIR.rglob("*"))
        if path.is_file()
        and path.suffix in {".html", ".md", ".txt", ".jinja", ".j2"}
        and pattern.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_the_scan_would_find_a_round(tmp_path: Path) -> None:
    pattern = re.compile(r"\|\s*round\b|\bround\s*\(")
    assert pattern.search("{{ x | round(1) }}")
    assert pattern.search("{{ round(x) }}")
    assert not pattern.search("{{ ground }} {{ rounded }}")


@pytest.mark.parametrize(
    ("value", "cell"),
    [
        ("148 (25\u00a0%)", '<td class="num">148 (25\u00a0%)</td>'),
        ("<5", '<td class="num"><span class="lt5">&lt;5</span></td>'),
        ("\N{EN DASH}", '<td class="num"><span class="dash">\N{EN DASH}</span></td>'),
        (
            "<5 (n = 59)",
            '<td class="num"><span class="lt5">&lt;5</span> '
            '<span class="n">(n = 59)</span></td>',
        ),
        (
            "25\u00a0% (n = 86)",
            '<td class="num">25\u00a0% <span class="n">(n = 86)</span></td>',
        ),
    ],
)
def test_num_td_marks_small_counts_dashes_and_group_sizes(
    tmp_path: Path, value: str, cell: str
) -> None:
    source = '{% import "macros/tables.html" as t %}{{ t.num_td(value) }}'
    out = render(tmp_path, source, context(value=value))
    assert out.strip() == cell
