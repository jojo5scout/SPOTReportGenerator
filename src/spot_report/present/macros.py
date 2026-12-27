"""The macros and filters of the report as Jinja globals and filters (ADR 0005 A.4).

:func:`install_report_helpers` registers everything on a ``ReportEnvironment`` through
its ``register`` hook. The functions are pure helpers of
:class:`~spot_report.present.macro_context.MacroContext`
(``macro_values``, ``macro_compare``, ``macro_text``, ``macro_tables``); here each one
is wrapped with ``jinja2.pass_context`` so that it reads the metrics, labels and
configuration of the render context of the calling template. The context keys
and the label sections are documented in ``macro_context``.

Registered globals (the template's names)
    Values: ``count pct kp pk pk_sum kp_words pct_words cell n mean sd median mcell num
    ref_pct``.
    Raw helpers (conditions only): ``count_raw sd_raw mean_raw count_sum_raw``.
    Sums and free denominators: ``count_sum pct_sum_of kp_sum_of pct_of kp_of kp_not
    kp_of_all``.
    Comparison: ``cmp_share cmp_share_sum cmp_mean effect effect_value share_phrase
    gender_sentence cmp_word``.
    Text: ``sentence_count sentence_nobody range_text levels_all_ge5 level_gender_note
    level_subgroups top_source top_diagnoses top_categories diagnosis_codes_sorted
    help_label join_de sentence``.
    Tables: ``crosstab footnote_lt5 table_has_lt5 begin_table``.
    Layout: ``figure box bibliography`` (HTML from ``templates/macros/*.html``).

Filters
    ``zahlwort lt5 date join_de`` (``lt5``, ``date`` and ``help_label`` are used by the
    report template but missing from its macro list, ADR 0005 3.19).

Numbering: ``figure(key, title, caption)`` prints the number from ``fig(key)`` of
``render/numbering.py``. ``tab`` is wrapped, because a new table must clear the ``<5``
state of the previous one (``table_has_lt5()``); the wrapper returns what the
numbering function returns. This replaces the global ``tab`` after the registration
(the ``register`` hook refuses numbering names on purpose), which is why the
installation is done here and once per environment.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Iterable, Mapping
from typing import Any

import jinja2
from jinja2.runtime import Context
from markupsafe import Markup

from spot_report.contentpack.references import References
from spot_report.present import macro_compare, macro_tables, macro_text, macro_values
from spot_report.present.charts.render import svg_data_uri
from spot_report.present.links import linked
from spot_report.present.macro_context import (
    DASH,
    MacroError,
    MissingContextError,
    TableState,
    context_from_jinja,
    fill,
    label_text,
)
from spot_report.render.environment import ReportEnvironment

__all__ = ["install_report_helpers"]

_LAYOUT = "macros/layout.html"
_TABLES = "macros/tables.html"

# (template name, function) for the helpers that read the render context.
_CONTEXT_GLOBALS: dict[str, Callable[..., Any]] = {
    # values
    "count": macro_values.count,
    "pct": macro_values.pct,
    "kp": macro_values.kp,
    "pk": macro_values.pk,
    "pk_sum": macro_values.pk_sum,
    "kp_words": macro_values.kp_words,
    "pct_words": macro_values.pct_words,
    "cell": macro_values.cell,
    "n": macro_values.n_of,
    "mean": macro_values.mean,
    "sd": macro_values.sd,
    "median": macro_values.median,
    "mcell": macro_values.mcell,
    "num": macro_values.num,
    "ref_pct": macro_values.ref_pct,
    # raw helpers
    "count_raw": macro_values.count_raw,
    "mean_raw": macro_values.mean_raw,
    "sd_raw": macro_values.sd_raw,
    "count_sum_raw": macro_values.count_sum_raw,
    # sums and free denominators
    "count_sum": macro_values.count_sum,
    "pct_sum_of": macro_values.pct_sum_of,
    "kp_sum_of": macro_values.kp_sum_of,
    "pct_of": macro_values.pct_of,
    "kp_of": macro_values.kp_of,
    "kp_not": macro_values.kp_not,
    "kp_of_all": macro_values.kp_of_all,
    # comparison
    "cmp_share": macro_compare.cmp_share,
    "cmp_share_sum": macro_compare.cmp_share_sum,
    "cmp_mean": macro_compare.cmp_mean,
    "effect": macro_compare.effect,
    "effect_value": macro_compare.effect_value,
    "share_phrase": macro_compare.share_phrase,
    "gender_sentence": macro_compare.gender_sentence,
    "cmp_word": macro_compare.cmp_word,
    # text
    "sentence_count": macro_text.sentence_count,
    "sentence_nobody": macro_text.sentence_nobody,
    "range_text": macro_text.range_text,
    "levels_all_ge5": macro_text.levels_all_ge5,
    "level_gender_note": macro_text.level_gender_note,
    "top_source": macro_text.top_source,
    "top_diagnoses": macro_text.top_diagnoses,
    "top_categories": macro_text.top_categories,
    "diagnosis_codes_sorted": macro_text.diagnosis_codes_sorted,
    "help_label": macro_text.help_label,
    "join_de": macro_text.join_de,
}

_CONTEXT_FILTERS: dict[str, Callable[..., Any]] = {
    "zahlwort": macro_text.zahlwort,
    "lt5": macro_values.lt5,
    "date": macro_text.date_text,
    "join_de": macro_text.join_de,
}


def _bind(func: Callable[..., Any], table: TableState) -> Callable[..., Any]:
    """``func(mc, ...)`` as a Jinja callable that builds ``mc`` from the context.

    A helper returns the dash exactly for a value of a hidden group; the wrapper notes
    it for ``sentence()``.
    """

    @functools.wraps(func)
    def wrapper(ctx: Context, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
        result = func(context_from_jinja(ctx.get, table), *args, **kwargs)
        if isinstance(result, str) and result == DASH:
            table.hidden = True
        return result

    return jinja2.pass_context(wrapper)


def _macro(env: jinja2.Environment, template: str, name: str) -> Callable[..., Markup]:
    """A macro of a template file under ``templates/macros`` (or of a pack override)."""
    return getattr(env.get_template(template).module, name)


def install_report_helpers(env: ReportEnvironment) -> TableState:
    """Register the report macros and filters on ``env``; return the table state.

    Call once per environment. Raises ``ValueError`` if they are already installed.
    """
    if "table_has_lt5" in env.globals:
        raise ValueError("the report helpers are already installed on this environment")
    table = TableState()

    @jinja2.pass_context
    def crosstab(
        ctx: Context,
        metric_id: str,
        kind: str,
        caption: str | None = None,
    ) -> Markup:
        mc = context_from_jinja(ctx.get, table)
        data = macro_tables.build_crosstab(mc, metric_id, kind)
        return _macro(ctx.environment, _TABLES, "crosstab")(data, caption)

    @jinja2.pass_context
    def footnote_lt5(ctx: Context) -> Markup:
        mc = context_from_jinja(ctx.get, table)
        table.end()
        return _macro(ctx.environment, _TABLES, "footnote")(
            label_text(mc, "FOOTNOTES", "lt5")
        )

    def table_has_lt5() -> bool:
        return table.end()

    def begin_table() -> str:
        table.begin()
        return ""

    @jinja2.pass_context
    def figure(ctx: Context, key: str, title: str, caption: str = "") -> Markup:
        mc = context_from_jinja(ctx.get, table)
        graphic = None
        if mc.figures is not None:
            try:
                svg = mc.figures[key]
            except KeyError:
                raise MacroError(f"no chart was given for figure {key!r}") from None
            # The stylesheet sizes ``figure.fig img`` to the width of the figure box.
            graphic = Markup('<img alt="" src="{}">').format(svg_data_uri(svg))
        label = label_text(mc, "NUMBERING", "figure")
        return _macro(ctx.environment, _LAYOUT, "figure")(
            key, label, title, caption, graphic
        )

    @jinja2.pass_context
    def box(
        ctx: Context,
        title: str,
        caller: Callable[[], Markup] | None = None,
    ) -> Markup:
        body = caller() if caller is not None else Markup()
        return _macro(ctx.environment, _LAYOUT, "box")(title, body)

    @jinja2.pass_context
    def sentence(ctx: Context, caller: Callable[[], Markup]) -> Markup:
        before = table.hidden
        table.hidden = False
        body = caller()
        replace, table.hidden = table.hidden, before
        if not replace:
            return body
        mc = context_from_jinja(ctx.get, table)
        text = fill(
            label_text(mc, "SENTENCES", "hidden_group"),
            min_group_size=str(mc.privacy.min_group_size),
        )
        # Keep the space to the sentence before and after.
        lead = " " if body[:1].isspace() else ""
        trail = " " if body[-1:].isspace() else ""
        return Markup("{}{}{}").format(lead, text, trail)

    @jinja2.pass_context
    def bibliography(
        ctx: Context,
        ref: object = None,
        sections: Iterable[str] | None = None,
    ) -> Markup:
        mc = context_from_jinja(ctx.get, table)
        references = ref if isinstance(ref, References) else mc.references
        if references is None:
            raise MissingContextError("the render context has no 'references'")
        names = (
            list(sections) if sections is not None else list(references.bibliography)
        )
        groups = []
        for name in names:
            try:
                entries = references.bibliography[name]
            except KeyError:
                raise MacroError(
                    f"references.yaml has no bibliography section {name!r}"
                ) from None
            groups.append((name, [linked(entry.citation) for entry in entries]))
        return _macro(ctx.environment, _LAYOUT, "bibliography")(groups)

    globals_: dict[str, Any] = {
        name: _bind(func, table) for name, func in _CONTEXT_GLOBALS.items()
    }
    globals_.update(
        level_subgroups=macro_text.level_subgroups,
        crosstab=crosstab,
        footnote_lt5=footnote_lt5,
        table_has_lt5=table_has_lt5,
        begin_table=begin_table,
        figure=figure,
        box=box,
        sentence=sentence,
        bibliography=bibliography,
    )
    filters: Mapping[str, Callable[..., Any]] = {
        name: _bind(func, table) for name, func in _CONTEXT_FILTERS.items()
    }
    env.register(globals=globals_, filters=filters)
    _wrap_table_numbering(env, table)
    return table


def _wrap_table_numbering(env: ReportEnvironment, table: TableState) -> None:
    """``tab(...)`` starts a table: clear the ``<5`` state, then number as before."""
    original = env.globals["tab"]

    @functools.wraps(original)
    def tab(*args: Any, **kwargs: Any) -> str:  # noqa: ANN401
        table.begin()
        return original(*args, **kwargs)

    env.globals["tab"] = tab
