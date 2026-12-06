"""Report definitions (architecture section 7)."""

from __future__ import annotations

from spot_report.reports.base import (
    AppendixSpec,
    ChapterSpec,
    ReportDefinition,
    ReportDefinitionError,
)
from spot_report.reports.initial import INITIAL_REPORT

__all__ = [
    "INITIAL_REPORT",
    "AppendixSpec",
    "ChapterSpec",
    "ReportDefinition",
    "ReportDefinitionError",
]
