"""The Jinja environment of the report (architecture sections 8 and 10).

Templates are looked up in the content pack first and then in the repository's
``templates/`` (base layout, macros, CSS), so a pack can replace any public template.
Undefined variables are errors (``StrictUndefined``), and output is HTML-escaped except
for stylesheets and plain text.

The numbering functions ``tab``, ``tab_ref``, ``fig`` and ``fig_ref`` are globals of
every environment (see ``render/numbering.py``). Filters, tests and further globals,
such as the value macros and formatting filters of R70, are added with
:meth:`ReportEnvironment.register` or the corresponding arguments of
:func:`build_environment`. Registered names must not replace the numbering functions.

Render with :func:`render_two_pass`, which makes the first pass that collects table and
figure keys and the second pass that prints the numbers.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import jinja2

from spot_report.render.numbering import Numbering

__all__ = [
    "DEFAULT_TEMPLATES_DIR",
    "NUMBERING_GLOBALS",
    "ReportEnvironment",
    "build_environment",
    "render_two_pass",
]

# Repository root: src/spot_report/render/environment.py -> three levels up.
DEFAULT_TEMPLATES_DIR = Path(__file__).resolve().parents[3] / "templates"

NUMBERING_GLOBALS = ("tab", "tab_ref", "fig", "fig_ref")

_UNESCAPED_SUFFIXES = (".css", ".txt", ".toml")


def _autoescape(template_name: str | None) -> bool:
    """HTML-escape everything except stylesheets and plain text.

    Templates from strings (no name) are escaped.
    """
    return template_name is None or not template_name.lower().endswith(
        _UNESCAPED_SUFFIXES
    )


class ReportEnvironment(jinja2.Environment):
    """A Jinja environment that owns the numbering state of one report.

    Not meant for rendering two reports at the same time (the table and figure counters
    are part of the environment).
    """

    numbering: Numbering

    def __init__(self, loader: jinja2.BaseLoader) -> None:
        super().__init__(
            loader=loader,
            undefined=jinja2.StrictUndefined,
            autoescape=_autoescape,
        )
        self.numbering = Numbering()
        self.globals.update(
            tab=self.numbering.table,
            tab_ref=self.numbering.table_ref,
            fig=self.numbering.figure,
            fig_ref=self.numbering.figure_ref,
        )

    def register(
        self,
        *,
        filters: Mapping[str, Callable[..., Any]] | None = None,
        tests: Mapping[str, Callable[..., Any]] | None = None,
        globals: Mapping[str, Any] | None = None,
    ) -> None:
        """Add filters, tests and globals (the hook for the macros and filters of R70).

        Raises ``ValueError`` if a global would replace a numbering function, because
        that would silently break the two-pass numbering.
        """
        clash = sorted(set(globals or ()) & set(NUMBERING_GLOBALS))
        if clash:
            raise ValueError(f"reserved for numbering: {', '.join(clash)}")
        self.filters.update(filters or {})
        self.tests.update(tests or {})
        self.globals.update(globals or {})


def build_environment(
    content_dir: Path | None = None,
    *,
    templates_dir: Path | None = None,
    filters: Mapping[str, Callable[..., Any]] | None = None,
    tests: Mapping[str, Callable[..., Any]] | None = None,
    globals: Mapping[str, Any] | None = None,
) -> ReportEnvironment:
    """An environment that looks in ``content_dir`` first, then in ``templates_dir``.

    ``content_dir`` is the content pack (``None``: only the public templates, as for
    tests of the layout). ``templates_dir`` defaults to the repository's ``templates/``.
    A directory that does not exist is not an error; a template that is found nowhere is
    (``jinja2.TemplateNotFound``). ``filters``, ``tests`` and ``globals`` are passed to
    :meth:`ReportEnvironment.register`.
    """
    search_path = [content_dir] if content_dir is not None else []
    search_path.append(
        DEFAULT_TEMPLATES_DIR if templates_dir is None else templates_dir
    )
    env = ReportEnvironment(
        jinja2.ChoiceLoader([jinja2.FileSystemLoader(path) for path in search_path])
    )
    env.register(filters=filters, tests=tests, globals=globals)
    return env


def render_two_pass(
    env: ReportEnvironment, template_name: str, context: Mapping[str, Any]
) -> str:
    """Render ``template_name`` twice and return the second output.

    The first pass counts the tables and figures in order of appearance and records
    their keys, so that references to a table that appears later (for example in
    appendix E) can print its number in the second pass. Errors of the numbering
    (duplicate or unknown key) are raised as ``NumberingError``.
    """
    template = env.get_template(template_name)
    context = dict(context)
    env.numbering.begin_collect()
    try:
        template.render(context)
        env.numbering.begin_print()
        return template.render(context)
    finally:
        env.numbering.reset()
