"""The metric domains and the registry assembled from them.

Each domain is a module ``metrics/<domain>.py`` with a pure function
``definitions(spec) -> tuple[MetricDefinition, ...]`` (the
:class:`~spot_report.metrics.registry.MetricDefinition` of its ids for a questionnaire
spec; no file access) and a pure function
``compute(responses, features, spec) -> MetricSet``. Adding a domain means adding its
module to :data:`DOMAINS`; the registry and :func:`spot_report.metrics.compute_metrics`
pick it up from there. ``help`` and ``wishes`` are listed before they have metrics
(roadmap R57), so that the tasks adding them do not change this module.

One rule spans domains and is applied here when the registry is assembled: every id
whose ``items`` include a column of ``DIAGQ0`` or ``DIAGQ3`` is comparable only since
questionnaire 2026.2 (``comparable_since``, ADR 0005 §3.8). With 2026.2, ``DIAGQ0``
gained "prefer not to answer" and ``DIAGQ3`` asks about current treatment with changed
options, so every number that rests on them changed meaning (decided by Johannes on
2026-12-06). The same holds for the ids in :data:`DIAGNOSIS_CUTOFF_IDS`, which rest on
``DIAGQ1`` only (the diagnosis option ticked) but describe the same group of persons
with a diagnosis (decided by Johannes on 2026-12-07). An id that already sets
``comparable_since`` keeps its value.
"""

from __future__ import annotations

from dataclasses import replace
from types import ModuleType
from typing import TYPE_CHECKING

from spot_report.metrics import (
    absences,
    association,
    burnout,
    demography,
    diagnoses,
    help,
    resilience,
    stigma,
    symptoms,
    wishes,
)
from spot_report.metrics.registry import MetricDefinition, MetricRegistry

if TYPE_CHECKING:
    from spot_report.questionnaire import QuestionnaireSpec

__all__ = [
    "CHANGED_IN_2026_2",
    "DIAGNOSIS_CUTOFF_IDS",
    "DOMAINS",
    "default_registry",
]

DOMAINS: tuple[ModuleType, ...] = (
    demography,
    diagnoses,
    absences,
    symptoms,
    association,
    stigma,
    burnout,
    resilience,
    help,
    wishes,
)


#: Questions whose answers changed meaning with questionnaire 2026.2; the ids that
#: rest on them get ``comparable_since`` :data:`COMPARABLE_SINCE_2026_2`.
CHANGED_IN_2026_2: tuple[str, ...] = ("DIAGQ0", "DIAGQ3")
COMPARABLE_SINCE_2026_2 = "2026.2"

#: Ids that rest on ``DIAGQ1`` only and are comparable since 2026.2 all the same.
DIAGNOSIS_CUTOFF_IDS: tuple[str, ...] = (
    "symptoms.phq9.cutoff10.depression_diagnosis",
    "symptoms.gad7.cutoff10.anxiety_diagnosis",
)


def default_registry(spec: QuestionnaireSpec) -> MetricRegistry:
    """The registry of all metrics of all domains for ``spec`` (duplicate ids raise)."""
    return MetricRegistry(
        [_with_comparability(d) for module in DOMAINS for d in module.definitions(spec)]
    )


def _rests_on(item: str, question: str) -> bool:
    """Whether column ``item`` belongs to ``question`` (``Q`` or ``Q[...]``)."""
    return item == question or item.startswith(f"{question}[")


def _with_comparability(definition: MetricDefinition) -> MetricDefinition:
    """``definition``, comparable since 2026.2 if it rests on a changed question."""
    if definition.comparable_since is not None:
        return definition
    if definition.id in DIAGNOSIS_CUTOFF_IDS or any(
        _rests_on(item, question)
        for item in definition.items
        for question in CHANGED_IN_2026_2
    ):
        return replace(definition, comparable_since=COMPARABLE_SINCE_2026_2)
    return definition
