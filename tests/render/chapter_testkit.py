"""Shared helpers of the chapter tests (stage 4): one demo chapter, rendered alone.

The demo templates of ``examples/content-demo/reports/initial/`` have the Jinja logic of
the content pack's templates with placeholder words. The first text of every branch of
an ``if`` carries a marker in brackets, derived from the condition: ``[v_higher]`` for
``{% if v == "higher" %}``, ``[else_v_similar]`` for the ``else`` after
``{% elif v == "similar" %}``. The tests choose metrics that lead to a branch and look
for its marker.

The metrics are those of the synthetic 600 fixture, computed once; a test replaces
single ids with :func:`replaced`.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Any

import jinja2

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.ingest.wishes import Wishes
from spot_report.metrics.compute import compute_metrics
from spot_report.metrics.types import (
    Distribution,
    Metric,
    MetricSet,
    Proportion,
    Summary,
)
from spot_report.present.figures import FIGURE_KEYS
from spot_report.present.macros import install_report_helpers
from spot_report.present.privacy import PrivacyConfig
from spot_report.questionnaire import load_spec
from spot_report.render.environment import build_environment, render_two_pass
from spot_report.reports import INITIAL_REPORT
from tests.present.context_testkit import DEMO_PACK, demo_context

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_2026_2_600.csv"

#: A blank chart for every figure key (the charts are tested in tests/present).
_BLANK_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'
STUB_FIGURES = dict.fromkeys(FIGURE_KEYS, _BLANK_SVG)

#: The sentence that replaces one with a hidden group (demo labels, minimum size 10).
HIDDEN = "Platzhalter: Diese Gruppe umfasst weniger als 10 Personen."

#: Table keys of the appendices (key, letter, the appendix that numbers it) in the order
#: of the report; a part rendered alone declares the keys of the other parts after
#: itself, so its references resolve. Figure keys are declared for an appendix alone.
APPENDIX_TABLES: tuple[tuple[str, str, str], ...] = (
    ("ref_values", "A", "references"),
    *((key, "A", "items") for key in ("sbi_items", "stig_items", "diagnoses_list")),
    ("treatment", "A", "items"),
    *(
        (key, "E", "tables")
        for key in (
            "sources_detail",
            "absence_detail",
            "diagnosis_detail",
            "crosstab_burdened",
            "crosstab_help",
            "crosstab_stig5",
            "crosstab_stig1",
            "crosstab_absence",
            "sbi_groups",
            "crosstab_sbi",
            "crosstab_res",
        )
    ),
)

_ONE = "_one_part.html"
_ONE_TEMPLATE = (
    "{%- for chapter in chapters if chapter.key == only %}"
    "{% include chapter.template %}{% endfor -%}"
    "{%- for appendix in appendices if appendix.key == only %}"
    "{% include appendix.template %}{% endfor -%}"
    "{%- for key, letter, owner in appendix_tables if owner != only %}"
    "{% set _ = tab(key, appendix=letter) %}{% endfor -%}"
    "{%- if only in appendices | map(attribute='key') | list %}"
    "{% for key in figure_keys %}{% set _ = fig(key) %}{% endfor %}{% endif -%}"
)


@functools.cache
def fixture_metrics() -> MetricSet:
    """The metrics of the synthetic 600 fixture (questionnaire 2026.2)."""
    spec = load_spec("2026.2")
    responses = read_responses(FIXTURE, "csv", spec)
    return compute_metrics(responses, compute_features(responses, spec), spec)


def replaced(metrics: MetricSet | None = None, **changes: Metric) -> MetricSet:
    """A copy of ``metrics`` (default: the fixture's) with ids replaced.

    Keyword names use ``__`` for the dots of the id:
    ``replaced(symptoms__combined__burdened__w=Proportion(...))``.
    """
    data = dict(fixture_metrics() if metrics is None else metrics)
    for name, metric in changes.items():
        metric_id = name.replace("__", ".")
        if metric_id not in data:
            raise KeyError(f"unknown metric id {metric_id!r}")
        data[metric_id] = metric
    return MetricSet(data)


def only(ids: tuple[str, ...]) -> MetricSet:
    """The fixture's metrics restricted to ``ids``."""
    metrics = fixture_metrics()
    return MetricSet({metric_id: metrics[metric_id] for metric_id in ids})


def summary(mean: float | None, n: int, sd: float | None = 5.0) -> Summary:
    """A summary with the given mean and size (other fields plausible)."""
    return Summary(
        n=n,
        n_missing=0,
        mean=mean,
        sd=None if mean is None else sd,
        median=mean,
        q1=mean,
        q3=mean,
        min=mean,
        max=mean,
    )


def share(k: int, n: int) -> Proportion:
    return Proportion(k=k, n=n)


def distribution(metric_id: str, **counts: int) -> Distribution:
    """The fixture's distribution ``metric_id`` with some counts replaced."""
    base = fixture_metrics()[metric_id]
    assert isinstance(base, Distribution)
    values = dict(zip(base.categories, base.counts, strict=True))
    values.update(counts)
    return Distribution(
        categories=base.categories,
        counts=tuple(values[c] for c in base.categories),
        n_missing=base.n_missing,
    )


def render_part(
    key: str,
    metrics: MetricSet | None = None,
    *,
    pack: Path = DEMO_PACK,
    wishes: Wishes | None = None,
    draft: bool = False,
    privacy: PrivacyConfig | None = None,
    figures: dict[str, str] | None = None,
    manifest: dict[str, Any] | None = None,
) -> str:
    """Render the chapter or appendix ``key`` of the demo pack alone (two passes)."""
    environment = build_environment(pack)
    environment.loader = jinja2.ChoiceLoader(
        [jinja2.DictLoader({_ONE: _ONE_TEMPLATE}), environment.loader]
    )
    install_report_helpers(environment)
    context = demo_context(
        pack,
        draft=draft,
        wishes=wishes,
        privacy=privacy,
        figures=STUB_FIGURES if figures is None else figures,
        manifest=manifest,
        metrics=fixture_metrics() if metrics is None else metrics,
    )
    context["only"] = key
    context["appendix_tables"] = APPENDIX_TABLES
    context["figure_keys"] = FIGURE_KEYS
    return render_two_pass(environment, _ONE, context)


def render_report(
    *,
    pack: Path = DEMO_PACK,
    manifest: dict[str, Any] | None = None,
    wishes: Wishes | None = None,
    draft: bool = False,
) -> str:
    """The whole demo report with the fixture's metrics (two passes)."""
    environment = build_environment(pack)
    install_report_helpers(environment)
    context = demo_context(
        pack,
        manifest=manifest,
        wishes=wishes,
        draft=draft,
        metrics=fixture_metrics(),
        figures=STUB_FIGURES,
    )
    return render_two_pass(environment, INITIAL_REPORT.template, context)


def markers(html: str) -> list[str]:
    """The branch markers in ``html``, in order."""
    return re.findall(r"Platzhalter \[([A-Za-z0-9_]+)\]", html)


def blocks(html: str, css_class: str) -> list[str]:
    """The parts of ``html`` that start with an element of class ``css_class``."""
    return re.split(rf'<div class="{css_class}">', html)[1:]


def text(html: str) -> str:
    """``html`` without tags and with collapsed white space."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
