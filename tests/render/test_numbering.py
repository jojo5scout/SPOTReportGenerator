"""Numbering of tables and figures: counters, forward references, errors."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.render.environment import build_environment, render_two_pass
from spot_report.render.numbering import Numbering, NumberingError


def render(tmp_path: Path, source: str, **context: object) -> str:
    (tmp_path / "t.html").write_text(source, encoding="utf-8")
    env = build_environment(tmp_path, templates_dir=tmp_path / "none")
    return render_two_pass(env, "t.html", context)


# -- Numbering object ---------------------------------------------------------------


def test_main_tables_and_figures_have_separate_counters() -> None:
    n = Numbering()
    assert n.table("a") == "1"
    assert n.figure("f1") == "1"
    assert n.table("b") == "2"
    assert n.figure("f2") == "2"
    assert n.table() == "3"


def test_appendix_tables_have_their_own_counter_and_prefix() -> None:
    n = Numbering()
    assert n.table("a") == "1"
    assert n.table("e1", appendix="E") == "E1"
    assert n.table("b") == "2"
    assert n.table("e2", appendix="E") == "E2"


def test_live_mode_references_work_backwards_only() -> None:
    n = Numbering()
    n.table("a")
    assert n.table_ref("a") == "1"
    with pytest.raises(NumberingError, match="'later'"):
        n.table_ref("later")


def test_duplicate_key_is_an_error_naming_the_key() -> None:
    n = Numbering()
    n.table("same")
    with pytest.raises(NumberingError, match="duplicate table key 'same'"):
        n.table("same", appendix="E")


def test_table_and_figure_keys_are_separate_namespaces() -> None:
    n = Numbering()
    n.table("x")
    assert n.figure("x") == "1"
    assert n.figure_ref("x") == "1"
    assert n.table_ref("x") == "1"


@pytest.mark.parametrize("key", ["", None, 3])
def test_reference_needs_a_proper_key(key: object) -> None:
    with pytest.raises(NumberingError, match="non-empty string"):
        Numbering().table_ref(key)  # type: ignore[arg-type]


def test_appendix_must_be_a_letter_prefix() -> None:
    with pytest.raises(NumberingError, match="appendix"):
        Numbering().table("a", appendix="1")


def test_passes_must_agree() -> None:
    n = Numbering()
    n.begin_collect()
    n.table("a")
    n.table("b")
    n.begin_print()
    n.table("a")
    assert n.table("b") == "2"
    n.begin_print()
    with pytest.raises(NumberingError, match="not deterministic"):
        n.table("b")  # b was second in the first pass
    n.begin_print()
    n.table("a")
    with pytest.raises(NumberingError, match="not deterministic"):
        n.table("never_collected")


def test_reset_forgets_keys() -> None:
    n = Numbering()
    n.table("a")
    n.reset()
    assert n.table("a") == "1"


# -- through templates --------------------------------------------------------------

FORWARD = """\
See {{ tab_ref("crosstab") }} and {{ fig_ref("chart") }}.
T{{ tab("first") }}
T{{ tab() }}
F{{ fig("chart") }}
{# fixed numbers stay in the template #}
TA3 A3
T{{ tab("second") }}
F{{ fig() }}
Appendix:
E{{ tab("crosstab", appendix="E") }}
E{{ tab("other", appendix="E") }}
Back: {{ tab_ref("first") }} {{ tab_ref("second") }} {{ tab_ref("other") }}
"""


def test_forward_reference_to_appendix_table_prints_its_number(
    tmp_path: Path,
) -> None:
    lines = render(tmp_path, FORWARD).splitlines()
    assert lines[0] == "See E1 and 1."


def test_main_counters_fixed_a_numbers_and_appendix(tmp_path: Path) -> None:
    out = render(tmp_path, FORWARD)
    assert out.splitlines()[1:] == [
        "T1",
        "T2",
        "F1",
        "",
        "TA3 A3",
        "T3",
        "F2",
        "Appendix:",
        "EE1",
        "EE2",
        "Back: 1 3 E2",
    ]


def test_reference_to_unknown_key_names_the_key(tmp_path: Path) -> None:
    with pytest.raises(NumberingError, match="unknown table key 'missing_table'"):
        render(tmp_path, '{{ tab("a") }} {{ tab_ref("missing_table") }}')
    with pytest.raises(NumberingError, match="unknown figure key 'missing_fig'"):
        render(tmp_path, '{{ fig_ref("missing_fig") }}')


def test_reference_to_a_figure_key_is_not_a_table_reference(tmp_path: Path) -> None:
    with pytest.raises(NumberingError, match="unknown table key 'chart'"):
        render(tmp_path, '{{ fig("chart") }} {{ tab_ref("chart") }}')


def test_duplicate_key_in_template_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(NumberingError, match="duplicate table key 'a'"):
        render(tmp_path, '{{ tab("a") }} {{ tab("a") }}')


def test_numbering_in_macros_and_includes(tmp_path: Path) -> None:
    (tmp_path / "macros.html").write_text(
        "{% macro table(key) %}Table {{ tab(key) }}{% endmacro %}", encoding="utf-8"
    )
    (tmp_path / "part.html").write_text('{{ tab("in_part") }}', encoding="utf-8")
    out = render(
        tmp_path,
        '{% import "macros.html" as m %}{{ tab_ref("late") }} {{ m.table("a") }} '
        '{% include "part.html" %} {{ m.table("late") }}',
    )
    assert out == "3 Table 1 2 Table 3"


def test_rendering_twice_gives_the_same_numbers(tmp_path: Path) -> None:
    (tmp_path / "t.html").write_text(FORWARD, encoding="utf-8")
    env = build_environment(tmp_path, templates_dir=tmp_path / "none")
    assert render_two_pass(env, "t.html", {}) == render_two_pass(env, "t.html", {})


def test_numbering_is_reset_after_rendering(tmp_path: Path) -> None:
    (tmp_path / "t.html").write_text('{{ tab("a") }}', encoding="utf-8")
    env = build_environment(tmp_path, templates_dir=tmp_path / "none")
    render_two_pass(env, "t.html", {})
    assert env.numbering.table("a") == "1"


def test_a_failed_render_leaves_no_state_behind(tmp_path: Path) -> None:
    (tmp_path / "bad.html").write_text('{{ tab("a") }}{{ tab("a") }}', encoding="utf-8")
    (tmp_path / "ok.html").write_text('{{ tab("a") }}', encoding="utf-8")
    env = build_environment(tmp_path, templates_dir=tmp_path / "none")
    with pytest.raises(NumberingError):
        render_two_pass(env, "bad.html", {})
    assert render_two_pass(env, "ok.html", {}) == "1"
