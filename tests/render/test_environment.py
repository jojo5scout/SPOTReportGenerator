"""The Jinja environment: lookup order, strictness, escaping, extension hook."""

from __future__ import annotations

from pathlib import Path

import jinja2
import pytest

from spot_report.render.environment import (
    DEFAULT_TEMPLATES_DIR,
    ReportEnvironment,
    build_environment,
    render_two_pass,
)


def write(directory: Path, name: str, text: str) -> None:
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    content, templates = tmp_path / "content", tmp_path / "templates"
    content.mkdir()
    templates.mkdir()
    return content, templates


def test_content_pack_wins_over_public_templates(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(templates, "both.html", "public")
    write(content, "both.html", "pack")
    write(templates, "only_public.html", "public only")
    write(content, "reports/only_pack.html", "pack only")
    env = build_environment(content, templates_dir=templates)
    assert env.get_template("both.html").render() == "pack"
    assert env.get_template("only_public.html").render() == "public only"
    assert env.get_template("reports/only_pack.html").render() == "pack only"


def test_pack_template_extends_public_base(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(templates, "base.html", "<main>{% block body %}{% endblock %}</main>")
    write(
        content,
        "reports/chapter.html",
        '{% extends "base.html" %}{% block body %}{{ text }}{% endblock %}',
    )
    env = build_environment(content, templates_dir=templates)
    out = render_two_pass(env, "reports/chapter.html", {"text": "hi"})
    assert out == "<main>hi</main>"


def test_without_content_pack_only_public_templates(dirs: tuple[Path, Path]) -> None:
    _, templates = dirs
    write(templates, "a.html", "a")
    env = build_environment(None, templates_dir=templates)
    assert env.get_template("a.html").render() == "a"


def test_missing_template_is_an_error(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    env = build_environment(content, templates_dir=templates)
    with pytest.raises(jinja2.TemplateNotFound):
        env.get_template("nowhere.html")


def test_missing_directories_are_tolerated(tmp_path: Path) -> None:
    env = build_environment(tmp_path / "no_pack", templates_dir=tmp_path / "no_tpl")
    with pytest.raises(jinja2.TemplateNotFound):
        env.get_template("x.html")


def test_default_templates_dir_is_the_repository_templates_dir() -> None:
    assert DEFAULT_TEMPLATES_DIR.name == "templates"
    assert (DEFAULT_TEMPLATES_DIR.parent / "pyproject.toml").is_file()


def test_undefined_variables_are_errors(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(content, "t.html", "{{ missing }}")
    write(content, "u.html", "{{ obj.missing }}")
    env = build_environment(content, templates_dir=templates)
    with pytest.raises(jinja2.UndefinedError, match="missing"):
        render_two_pass(env, "t.html", {})
    with pytest.raises(jinja2.UndefinedError, match="missing"):
        render_two_pass(env, "u.html", {"obj": {}})


def test_html_is_escaped_but_css_is_not(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(content, "t.html", "{{ x }}")
    write(content, "s.css", "{{ x }}")
    env = build_environment(content, templates_dir=templates)
    ctx = {"x": "<b>&\"'"}
    assert render_two_pass(env, "t.html", ctx) == "&lt;b&gt;&amp;&#34;&#39;"
    assert render_two_pass(env, "s.css", ctx) == "<b>&\"'"
    assert env.from_string("{{ x }}").render(ctx) == "&lt;b&gt;&amp;&#34;&#39;"


def test_register_adds_filters_tests_and_globals(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(content, "t.html", "{{ 3 | twice }} {{ answer }} {{ 4 is even_number }}")
    env = build_environment(
        content,
        templates_dir=templates,
        filters={"twice": lambda v: v * 2},
        globals={"answer": 42},
    )
    env.register(tests={"even_number": lambda v: v % 2 == 0})
    assert render_two_pass(env, "t.html", {}) == "6 42 True"


def test_register_refuses_to_replace_numbering_functions() -> None:
    env = build_environment(None)
    with pytest.raises(ValueError, match="tab_ref"):
        env.register(globals={"tab_ref": lambda key: key})
    with pytest.raises(ValueError, match="fig"):
        build_environment(None, globals={"fig": 1})


def test_environments_do_not_share_numbering(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(content, "t.html", '{{ tab("a") }}')
    first = build_environment(content, templates_dir=templates)
    second = build_environment(content, templates_dir=templates)
    assert isinstance(first, ReportEnvironment)
    assert first.numbering is not second.numbering
    assert render_two_pass(first, "t.html", {}) == "1"
    assert render_two_pass(second, "t.html", {}) == "1"


def test_context_is_not_modified(dirs: tuple[Path, Path]) -> None:
    content, templates = dirs
    write(content, "t.html", "{% set y = 1 %}{{ x }}")
    env = build_environment(content, templates_dir=templates)
    context = {"x": "v"}
    render_two_pass(env, "t.html", context)
    assert context == {"x": "v"}
