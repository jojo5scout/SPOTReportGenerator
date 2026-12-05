"""The domain list and the registry built from it, for every shipped spec (R57)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    MetricSet,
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


def test_diagq2_ids_only_for_specs_with_diagq2() -> None:
    old = default_registry(load_spec("2026.1"))
    new = default_registry(load_spec("2026.2"))
    assert "diagnoses.help_usage.sources.diagnosed" in old
    assert "diagnoses.help.niem.diagnosed" in old
    assert not [i for i in new if i.startswith(("diagnoses.help", "diagnoses.help_"))]


@pytest.mark.parametrize("version", available_versions())
def test_compute_metrics_matches_the_registry(version: str) -> None:
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / FIXTURES[version], "csv", spec)
    metrics = compute_metrics(responses, compute_features(responses, spec), spec)
    assert set(metrics) == set(default_registry(spec))


def test_help_and_wishes_are_registered_and_empty() -> None:
    assert help in DOMAINS
    assert wishes in DOMAINS
    assert len(set(DOMAINS)) == len(DOMAINS)
    for version in available_versions():
        spec = load_spec(version)
        responses = read_responses(FIXTURE_DIR / FIXTURES[version], "csv", spec)
        features = compute_features(responses, spec)
        for module in (help, wishes):
            assert module.definitions(spec) == ()
            assert module.compute(responses, features, spec) == MetricSet()
