"""The initial report: chapters 1 to 9 and appendices A to F (ADR 0005 section 2.4).

Chapter 5 holds help-seeking (5.1, 5.2), diagnoses (5.3) and stigma (5.4); chapter 9 is
the conclusion with the support contacts. The keys are technical; the titles come from
the content pack. One template per chapter and appendix lies under
``reports/initial/`` of the content pack. The ids of the HTML elements are
``chap-<key>`` and ``anh-<key>`` (``templates/css/report.css`` styles ``#chap-core`` and
``#anh-tables``, so those two keys stay).

``metrics`` of every part is empty for now: the chapter tasks of stage 4 list the metric
ids their template reads.
"""

from __future__ import annotations

from spot_report.reports.base import AppendixSpec, ChapterSpec, ReportDefinition

__all__ = ["INITIAL_REPORT", "REPORT_TYPE", "TEMPLATE_DIR"]

REPORT_TYPE = "initial"
TEMPLATE_DIR = "reports/initial"


def _chapter(key: str, *sections: str, needs_wishes: bool = False) -> ChapterSpec:
    return ChapterSpec(
        key=key,
        template=f"{TEMPLATE_DIR}/{key}.html",
        sections=sections,
        needs_wishes=needs_wishes,
    )


def _appendix(key: str) -> AppendixSpec:
    return AppendixSpec(key=key, template=f"{TEMPLATE_DIR}/appendix_{key}.html")


INITIAL_REPORT = ReportDefinition(
    report_type=REPORT_TYPE,
    chapters=(
        _chapter("core"),  # 1 core results
        _chapter("intro"),  # 2 introduction and reading guide
        _chapter("participation"),  # 3 participation and demography
        _chapter("burden", "phq9", "gad7", "combined", "impairment", "selfharm"),  # 4
        _chapter("help", "seeking", "sources", "diagnoses", "stigma"),  # 5
        _chapter("school_life", "absences", "burnout"),  # 6
        _chapter("resilience"),  # 7
        _chapter("wishes", needs_wishes=True),  # 8
        _chapter("conclusion", "contacts"),  # 9
    ),
    appendices=(
        _appendix("method"),  # A
        _appendix("instruments"),  # B
        _appendix("references"),  # C
        _appendix("items"),  # D
        _appendix("tables"),  # E
        _appendix("literature"),  # F
    ),
)
