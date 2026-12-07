"""The initial report: chapters 1 to 9 and appendices A to F (ADR 0005 section 2.4).

Chapter 5 holds help-seeking (5.1, 5.2), diagnoses (5.3) and stigma (5.4); chapter 9 is
the conclusion with the support contacts. The keys are technical; the titles come from
the content pack. One template per chapter and appendix lies under
``reports/initial/`` of the content pack. The ids of the HTML elements are
``chap-<key>`` and ``anh-<key>`` (``templates/css/report.css`` styles ``#chap-core`` and
``#anh-tables``, so those two keys stay).

``metrics`` lists the metric ids a chapter template reads (the chapter tasks of stage 4
fill them in; a part without a list does not read metrics yet). A test renders every
demo chapter with only these metrics, so a list cannot miss an id.
"""

from __future__ import annotations

from spot_report.reports.base import AppendixSpec, ChapterSpec, ReportDefinition

__all__ = ["INITIAL_REPORT", "REPORT_TYPE", "TEMPLATE_DIR"]

REPORT_TYPE = "initial"
TEMPLATE_DIR = "reports/initial"


def _chapter(
    key: str,
    *sections: str,
    metrics: tuple[str, ...] = (),
    needs_wishes: bool = False,
) -> ChapterSpec:
    return ChapterSpec(
        key=key,
        template=f"{TEMPLATE_DIR}/{key}.html",
        sections=sections,
        metrics=metrics,
        needs_wishes=needs_wishes,
    )


def _with_subgroups(base: str, *suffixes: str) -> tuple[str, ...]:
    return tuple(f"{base}.{suffix}" for suffix in suffixes)


_RESPONDENTS = "demography.respondents.count"

#: Chapter 1, core results (R75).
CORE_METRICS: tuple[str, ...] = (
    _RESPONDENTS,
    "symptoms.combined.burdened",
    *_with_subgroups("symptoms.combined.burdened", "w", "m"),
    *_with_subgroups("symptoms.phq9.cutoff10", "w", "m"),
    "symptoms.phq9_item9.cutoff2",
    "absences.absence.reported",
    *_with_subgroups("absences.absence.reported", "burdened", "nonburdened"),
    *_with_subgroups("help.need.distribution", "burdened", "burdened_not_diagnosed"),
    *_with_subgroups("stigma.stig.item5", "burdened", "nonburdened"),
    "resilience.res.total",
    *_with_subgroups("resilience.res.total", "burdened", "nonburdened"),
)

#: Chapter 2, introduction (R75): only whether "divers" has its own column.
INTRO_METRICS: tuple[str, ...] = ("demography.gender.distribution",)

#: Chapter 3, participation and demography (R75).
PARTICIPATION_METRICS: tuple[str, ...] = (
    _RESPONDENTS,
    "demography.level.distribution",
    "demography.gender.distribution",
    "demography.level_gender.distribution",
    "demography.language.distribution",
    "demography.age.summary",
)


def _appendix(key: str) -> AppendixSpec:
    return AppendixSpec(key=key, template=f"{TEMPLATE_DIR}/appendix_{key}.html")


INITIAL_REPORT = ReportDefinition(
    report_type=REPORT_TYPE,
    chapters=(
        _chapter("core", metrics=CORE_METRICS),  # 1 core results
        _chapter("intro", metrics=INTRO_METRICS),  # 2 introduction and reading guide
        _chapter("participation", metrics=PARTICIPATION_METRICS),  # 3 participation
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
