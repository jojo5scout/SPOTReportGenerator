"""Shared helper of the context tests: a full context from the demo pack."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from spot_report.contentpack import (
    Labels,
    load_canton_config,
    load_labels,
    load_pack_config,
    load_references,
    load_school_config,
)
from spot_report.ingest.manifest import parse_manifest
from spot_report.ingest.wishes import Wishes
from spot_report.metrics.types import Count, MetricSet, Proportion
from spot_report.present.context import build_context
from spot_report.present.privacy import PrivacyConfig
from spot_report.reports import INITIAL_REPORT, ReportDefinition
from tests.present.macro_testkit import (
    dist,
    full_crosstab,
    gender_distribution,
    summ,
)

DEMO_PACK = Path(__file__).resolve().parents[2] / "examples" / "content-demo"

#: Hand-made metrics: the ones the placeholder templates of the demo pack read.
METRICS = MetricSet(
    {
        "demography.respondents.count": Count(n=600),
        "demography.age.summary": summ(600, 17.0),
        "symptoms.phq9.severity": dist(minimal=340, mild=147, moderate=113),
        **gender_distribution(4),
        **full_crosstab("help.need.sought", diverse=False),
        "help.need.sought": Proportion(k=170, n=600),
    }
)


def manifest_data(**wave: object) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "school": {"id": "demo", "name": "Platzhalter Schule"},
        "wave": {"label": "2026", "fieldwork_end": "2026-05-15", **wave},
        "survey": {"questionnaire_version": "2026.2"},
        "responses": {
            "file": "responses.csv",
            "format": "csv",
            "counts": {"completed": 600, "incomplete": 7},
        },
    }


def demo_context(
    pack_dir: Path = DEMO_PACK,
    *,
    draft: bool = False,
    sample: bool = False,
    wishes: Wishes | None = None,
    labels: Labels | None = None,
    definition: ReportDefinition = INITIAL_REPORT,
    manifest: dict[str, Any] | None = None,
    privacy: PrivacyConfig | None = None,
    figures: dict[str, str] | None = None,
    metrics: MetricSet | None = None,
) -> dict[str, Any]:
    school = load_school_config(pack_dir, "demo")
    return build_context(
        manifest=parse_manifest(manifest or manifest_data()),
        school=school,
        canton=load_canton_config(pack_dir, school.canton),
        pack=load_pack_config(pack_dir),
        labels=labels or load_labels(pack_dir),
        references=load_references(pack_dir),
        metrics=METRICS if metrics is None else metrics,
        privacy=privacy or PrivacyConfig(),
        content_dir=pack_dir,
        report_date=date(2026, 12, 6),
        draft=draft,
        sample=sample,
        wishes=wishes,
        definition=definition,
        figures=figures,
    )
