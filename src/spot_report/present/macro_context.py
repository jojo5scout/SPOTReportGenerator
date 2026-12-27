"""The context interface of the report macros and filters (ADR 0005 appendix A.4).

The helpers behind the template functions ``count``, ``kp``, ``crosstab``,
``gender_sentence``, ... are pure functions of a :class:`MacroContext`. The Jinja
wrappers in ``present/macros.py`` build one from the render context of the calling
template (:func:`context_from_jinja`), so ``present/context.py`` (R29) has to put these
**keys** into the context it passes to a template:

``metrics``  (required)
    Mapping metric id -> metric object (a ``MetricSet``). The template's ``m`` is the
    same object; provide both names.
``labels``  (required)
    The loaded :class:`~spot_report.contentpack.labels.Labels`.
``privacy``  (required)
    The :class:`~spot_report.present.privacy.PrivacyConfig`. There is no default on
    purpose: a forgotten key must not silently fall back to the minimum group size
    of 10 when the configuration asks for more.
``number_format``  (optional, default ``DEFAULT_FORMAT``)
    The :class:`~spot_report.present.formatting.NumberFormat`.
``rules``  (optional, default ``present.rules.RULES``)
    The :class:`~spot_report.present.rules.ComparisonRules`.
``school``  (needed only by ``help_label``)
    Object or mapping with ``school_psychology`` and ``school_social_work``.
``references``  (needed by ``bibliography`` and ``ref_pct``)
    The loaded :class:`~spot_report.contentpack.references.References`. The template's
    ``ref`` (the reference values) is ``references.ref``; ``ref_pct`` reads the values
    from ``references`` and ``bibliography(ref, sections)`` takes the entries from it.
``figures``  (optional)
    Mapping figure key -> SVG markup, drawn by the chart helpers; ``figure()`` prints it
    as an ``<img>`` with a ``data:`` URI. If the key is absent ``figure()`` renders the
    caption without a graphic (single macro in a test); if it is present a figure
    without an entry is an error.

Every metric id a helper receives is looked up in ``metrics``; an id that is not
there raises :class:`UnknownMetricError` naming the id (never a value).

Label sections
--------------
Every word a helper prints comes from ``labels.yaml``. Where the section is one of the
loader's known sections (``LEVELS``, ``HELP_DATIVE``, ``DIAGQ1``, ``SHARE_BANDS``,
``WISH_CATEGORIES``, ``help_groups``) it is read from there. The sections below are
not in the loader's schema; they are read from ``Labels.other`` by these exact names
(:data:`LABEL_SECTIONS`), and the content pack has to provide them. A missing section
or key raises :class:`MissingLabelError` naming the section and key:

``NUMBER_WORDS``
    ``"1"`` ... ``"12"`` -> the number as a word (filter ``zahlwort``).
``MONTHS``
    List of the twelve month names (filter ``date``).
``JOIN``
    ``and``: the word before the last item (``join_de``).
``SMALL_NUMBERS``
    ``fewer_than_5``, ``nobody``: the word forms of a count of 1 to 4 and of 0
    (``kp_words``).
``SENTENCES``
    ``count`` and ``nobody``, each with ``number``, ``fewer_than_5`` and ``zero``; the
    number sentences contain ``{count}``. A ``zero`` text may be empty (no sentence).
    ``hidden_group`` (``{min_group_size}``): printed by ``sentence()`` instead of a
    sentence that has a value of a hidden group.
``COMPARISON``
    ``versus``: the word between the two values of ``gender_sentence``; ``words``:
    ``<group>`` -> ``<key>`` -> word, for ``cmp_word`` (for example the size words of
    rule C).
``CROSSTAB``
    ``level``, ``w``, ``m``, ``d``, ``total``, ``all_levels``: headings of the
    level-by-gender table.
``FOOTNOTES``
    ``lt5``: the text of the ``<5`` footnote.
``NUMBERING``
    ``figure``: the word before a figure number.
``RANGE_TEXT``
    ``range`` (``{min}``, ``{min_level}``, ``{max}``, ``{max_level}``) and ``single``
    (``{value}``, ``{level}``) for ``range_text``.
``LEVEL_NOTES``
    ``genders`` (``w``, ``m``: how the gender is named in the sentence) and the
    sentences ``all`` (``{gender}``, ``{min}``, ``{max}``), ``one`` (``{gender}``,
    ``{level}``, ``{count}``, ``{n}``, ``{share}``), ``several`` (``{gender}``,
    ``{levels}``, ``{min}``, ``{max}``) and ``none`` (``{gender}``) of
    ``level_gender_note``.
``TOP_LISTS``
    ``sources``, ``diagnoses`` and ``categories``. ``sources`` has ``entry``
    (``{label}``, ``{count}``, ``{share}``) and ``fewer_than_5``; ``diagnoses`` and
    ``categories`` have ``entry_first`` and ``entry`` (``{label}``, ``{count}``),
    ``last_sep`` (the word before the last item) and ``none``.
``HELP_LABELS``
    Help source code -> label (``help_label``); a label may contain
    ``{school_psychology}`` or ``{school_social_work}``, which are filled from
    ``school``.

Placeholders are written ``{name}`` and replaced literally (no format-string
features). Technical markers (the dash, ``<5``, ``<1 %``, ``n = ``) are written in code.

Per-table ``<5`` state
----------------------
:class:`TableState` remembers whether a value shown since the table began was ``<5``.
A table begins at ``tab(...)`` (the numbering function is wrapped by
``install_report_helpers``) or at ``begin_table()``, for tables with a fixed number
(A1 to A5), which do not call ``tab``. ``table_has_lt5()`` and ``footnote_lt5()`` end
the table and clear the state. A ``<5`` in running text between the last footnote and
a fixed-number table can add an unneeded footnote there, never hide a needed one.

Hidden groups in running text
-----------------------------
A value of a hidden group is a dash. In a table or chart that is what the reader sees;
in running text a dash in the middle of a sentence is not. The template therefore wraps
every sentence with values in ``{% call sentence() %}...{% endcall %}``: the helpers
record in :attr:`TableState.hidden` that they returned the dash, and ``sentence()``
then prints the one replacement text of the pack instead of the whole sentence. Values
have to be requested inside the block; a value stored before it is not seen.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from spot_report.contentpack.labels import Labels
from spot_report.contentpack.references import References
from spot_report.metrics.types import Count, Distribution, Metric, Proportion, Summary
from spot_report.present.formatting import DEFAULT_FORMAT, NumberFormat
from spot_report.present.privacy import CountDecision, PrivacyConfig
from spot_report.present.rules import RULES, ComparisonRules

__all__ = [
    "DASH",
    "LABEL_SECTIONS",
    "MacroContext",
    "MacroError",
    "MetricKindError",
    "MissingContextError",
    "MissingLabelError",
    "TableState",
    "UnknownMetricError",
    "context_from_jinja",
    "fill",
    "label_text",
    "metric_of",
    "section",
]

#: Shown instead of a value of a group below the minimum group size (rule 1).
DASH = "\u2013"  # en dash

#: The ``Labels.other`` sections the macros rely on (see the module docstring).
LABEL_SECTIONS: tuple[str, ...] = (
    "NUMBER_WORDS",
    "MONTHS",
    "JOIN",
    "SMALL_NUMBERS",
    "SENTENCES",
    "COMPARISON",
    "CROSSTAB",
    "FOOTNOTES",
    "NUMBERING",
    "RANGE_TEXT",
    "LEVEL_NOTES",
    "TOP_LISTS",
    "HELP_LABELS",
)


# --------------------------------------------------------------------------------------
# Errors (messages name ids, sections and keys; never a value)
# --------------------------------------------------------------------------------------


class MacroError(ValueError):
    """A macro or filter was used wrongly or cannot show what was asked for."""


class UnknownMetricError(MacroError):
    """A metric id is not in the metric set of the context."""


class MetricKindError(MacroError):
    """A helper needs another kind of metric than the id names."""


class MissingContextError(MacroError):
    """A key the helpers need is not in the render context."""


class MissingLabelError(MacroError):
    """A label section or key the helpers need is not in ``labels.yaml``."""


# --------------------------------------------------------------------------------------
# State and context
# --------------------------------------------------------------------------------------


@dataclass
class TableState:
    """What the values shown so far need: a ``<5`` footnote, a replaced sentence.

    ``has_lt5`` belongs to the table being built, ``hidden`` to the sentence being
    built (see the module docstring).
    """

    has_lt5: bool = False
    hidden: bool = False

    def note(self, decision: CountDecision) -> None:
        """Record a shown count; a count of 1 to 4 sets the flag."""
        if decision.is_small:
            self.has_lt5 = True

    def begin(self) -> None:
        """A new table begins."""
        self.has_lt5 = False

    def end(self) -> bool:
        """The table ends: return whether it needs the footnote and clear the state."""
        result = self.has_lt5
        self.has_lt5 = False
        return result


@dataclass(frozen=True)
class MacroContext:
    """Everything the helpers read; built from the render context of a template."""

    metrics: Mapping[str, Metric]
    labels: Labels
    privacy: PrivacyConfig
    number_format: NumberFormat = DEFAULT_FORMAT
    rules: ComparisonRules = RULES
    school: object | None = None
    references: References | None = None
    figures: Mapping[str, str] | None = None
    table: TableState = field(default_factory=TableState)


def context_from_jinja(get: Callable[[str], Any], table: TableState) -> MacroContext:
    """Build a :class:`MacroContext` from a Jinja render context.

    ``get`` is the ``get`` method of the context (key, default ``None``).
    """

    def required(name: str) -> Any:  # noqa: ANN401
        value = get(name)
        if value is None:
            raise MissingContextError(f"the render context has no {name!r}")
        return value

    return MacroContext(
        metrics=required("metrics"),
        labels=required("labels"),
        privacy=required("privacy"),
        number_format=get("number_format") or DEFAULT_FORMAT,
        rules=get("rules") or RULES,
        school=get("school"),
        references=get("references"),
        figures=get("figures"),
        table=table,
    )


# --------------------------------------------------------------------------------------
# Lookups
# --------------------------------------------------------------------------------------

_KIND_NAMES = {
    Proportion: "a proportion",
    Distribution: "a distribution",
    Summary: "a summary",
    Count: "a count",
}


def metric_of[M: Metric](
    mc: MacroContext, metric_id: str, expected: type[M] | tuple[type[M], ...] | None
) -> M:
    """The metric ``metric_id``; its kind must be (one of) ``expected`` if given."""
    if not isinstance(metric_id, str):
        raise MacroError("a metric id must be a string")
    try:
        metric = mc.metrics[metric_id]
    except KeyError:
        raise UnknownMetricError(f"unknown metric id {metric_id!r}") from None
    if expected is not None and not isinstance(metric, expected):
        wanted = expected if isinstance(expected, tuple) else (expected,)
        names = " or ".join(_KIND_NAMES.get(kind, kind.__name__) for kind in wanted)
        raise MetricKindError(
            f"metric {metric_id!r} is {_KIND_NAMES.get(type(metric), 'another kind')}, "
            f"{names} is needed here"
        )
    return metric  # type: ignore[return-value]


def section(mc: MacroContext, name: str) -> Mapping[str, Any]:
    """A label section from ``Labels.other``."""
    try:
        value = mc.labels.other[name]
    except KeyError:
        raise MissingLabelError(f"labels.yaml has no section {name!r}") from None
    if not isinstance(value, Mapping):
        raise MissingLabelError(f"labels.yaml section {name!r} must be a mapping")
    return value


def label_text(mc: MacroContext, name: str, *path: str) -> str:
    """The text at ``labels.<name>.<path...>``; an error names the section and path."""
    node: Any = section(mc, name)
    walked = name
    for step in path:
        walked = f"{walked}.{step}"
        if not isinstance(node, Mapping) or step not in node:
            raise MissingLabelError(f"labels.yaml has no {walked!r}")
        node = node[step]
    if not isinstance(node, str):
        raise MissingLabelError(f"labels.yaml {walked!r} must be a text")
    return node


def fill(text: str, **values: str) -> str:
    """Replace ``{name}`` placeholders literally (no format-string features)."""
    for name, value in values.items():
        text = text.replace("{" + name + "}", value)
    return text
