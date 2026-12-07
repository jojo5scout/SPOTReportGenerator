"""The domain list and the registry built from it, for every shipped spec (R57)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    compute_metrics,
    default_registry,
    help,
    wishes,
)
from spot_report.metrics.domains import DOMAINS
from spot_report.questionnaire import available_versions, load_spec

FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
FIXTURES = {"2026.1": "synthetic_300.csv", "2026.2": "synthetic_2026_2_600.csv"}


def test_every_shipped_spec_has_a_fixture_here() -> None:
    assert set(available_versions()) == set(FIXTURES)


@pytest.mark.parametrize("version", available_versions())
def test_registry_builds_for_every_spec(version: str) -> None:
    registry = default_registry(load_spec(version))
    assert len(registry) > 0
    for metric_id, definition in registry.items():
        assert definition.id == metric_id


@pytest.mark.parametrize("version", available_versions())
def test_compute_metrics_matches_the_registry(version: str) -> None:
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / FIXTURES[version], "csv", spec)
    metrics = compute_metrics(responses, compute_features(responses, spec), spec)
    assert set(metrics) == set(default_registry(spec))


def test_help_and_wishes_are_registered() -> None:
    # help and wishes have their metrics since R61 and R68 (their own tests).
    assert help in DOMAINS
    assert wishes in DOMAINS
    assert len(set(DOMAINS)) == len(DOMAINS)


# comparable_since for ids that rest on DIAGQ0 or DIAGQ3 (decided 2026-12-06)

_CHANGED = ("DIAGQ0", "DIAGQ3")


def _rests_on_changed_question(items: tuple[str, ...]) -> bool:
    return any(
        item == question or item.startswith(f"{question}[")
        for item in items
        for question in _CHANGED
    )


@pytest.mark.parametrize("version", available_versions())
def test_ids_resting_on_diagq0_or_diagq3_are_comparable_since_2026_2(
    version: str,
) -> None:
    registry = default_registry(load_spec(version))
    changed = [d for d in registry.values() if _rests_on_changed_question(d.items)]
    assert changed
    for definition in changed:
        assert definition.comparable_since == "2026.2", definition.id


@pytest.mark.parametrize("version", available_versions())
@pytest.mark.parametrize(
    "metric_id",
    [
        "diagnoses.diagnosis.distribution",
        "diagnoses.type.depr",
        "diagnoses.treatment.any.diagnosed",
        "association.severe.diagnosis_status",
        "symptoms.groups.burdened_diagnosed",
        "symptoms.groups.burdened_not_diagnosed.gym1_w",
        "symptoms.combined.burdened.diagnosed",
        "symptoms.combined.burdened.not_diagnosed_no",
        "symptoms.impairment.cutoff2.burdened_not_diagnosed",
        "demography.gender.female.burdened_not_diagnosed",
        "symptoms.phq9.cutoff10.depression_diagnosis",
        "symptoms.gad7.cutoff10.anxiety_diagnosis",
    ],
)
def test_named_diagnosis_ids_are_comparable_since_2026_2(
    version: str, metric_id: str
) -> None:
    definition = default_registry(load_spec(version))[metric_id]
    assert definition.comparable_since == "2026.2"
    assert definition.comparable_from == "2026.2"


@pytest.mark.parametrize("version", available_versions())
@pytest.mark.parametrize(
    "metric_id",
    [
        "demography.respondents.count",
        "symptoms.combined.burdened",
        "symptoms.phq9.cutoff10",
    ],
)
def test_ids_not_resting_on_diagq0_or_diagq3_keep_their_since(
    version: str, metric_id: str
) -> None:
    definition = default_registry(load_spec(version))[metric_id]
    assert definition.comparable_since is None


def test_existing_comparable_since_is_kept() -> None:
    registry = default_registry(load_spec("2026.2"))
    assert registry[
        "absences.absence.reported.burdened_diagnosed"
    ].comparable_since == ("2026.2")
