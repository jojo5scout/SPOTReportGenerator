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

_LEVELS = ("gym1", "gym2", "gym3", "gym4")
_NOT_DIAGNOSED = "symptoms.groups.burdened_not_diagnosed"
_GROUPS = ("burdened_diagnosed", "burdened_not_diagnosed")

#: Chapter 4, psychological burden (R76).
BURDEN_METRICS: tuple[str, ...] = (
    _RESPONDENTS,
    "demography.gender.distribution",
    "symptoms.combined.burdened",
    *_with_subgroups("symptoms.combined.burdened", "w", "m"),
    "symptoms.phq9.severity",
    "symptoms.gad7.severity",
    "symptoms.phq9.cutoff10",
    *_with_subgroups("symptoms.phq9.cutoff10", "w", "m"),
    "symptoms.gad7.cutoff10",
    *_with_subgroups("symptoms.gad7.cutoff10", "w", "m"),
    "symptoms.combined.both",
    "symptoms.combined.only_phq9",
    "symptoms.combined.only_gad7",
    "symptoms.groups.burdened_diagnosed",
    _NOT_DIAGNOSED,
    *_with_subgroups(_NOT_DIAGNOSED, "w", "m"),
    *_with_subgroups(_NOT_DIAGNOSED, *_LEVELS),
    *_with_subgroups(
        _NOT_DIAGNOSED, *(f"{level}_{g}" for level in _LEVELS for g in ("w", "m"))
    ),
    "demography.gender.female.burdened_not_diagnosed",
    "help.need.distribution.burdened",
    *_with_subgroups("help.need.none", *_GROUPS),
    *_with_subgroups("help.source_group.school", *(f"{g}_all" for g in _GROUPS)),
    *_with_subgroups("absences.absence.reported", *_GROUPS),
    "absences.days.6plus.burdened_not_diagnosed",
    "symptoms.impairment.cutoff2",
    *_with_subgroups(
        "symptoms.impairment.cutoff2", "burdened", "nonburdened", *_GROUPS
    ),
    "symptoms.impairment.distribution",
    *_with_subgroups("symptoms.impairment.distribution", "burdened", "nonburdened"),
    "symptoms.phq9_item9.distribution",
    "symptoms.phq9_item9.cutoff1",
    "symptoms.phq9_item9.cutoff2",
)

_HELP = "help.need.distribution"
_ASSOCIATION = (
    "association.medium.diagnosis_status",
    "association.mildnone.diagnosis_status",
)
_STIG_ITEMS = tuple(f"stigma.stig.item{i}" for i in range(1, 6))

#: Chapter 5, help-seeking, sources, diagnoses and stigma (R77).
HELP_METRICS: tuple[str, ...] = (
    _HELP,
    *_with_subgroups(_HELP, "burdened", "nonburdened", "diagnosed"),
    *_with_subgroups("help.need.none", *_GROUPS),
    "help.need.sought",
    *_with_subgroups("help.need.sought", "w", "m"),
    *_with_subgroups(
        "help.source_group.school", "burdened_all", "seekers", "seekers_diagnosed"
    ),
    *_with_subgroups("help.source_group.private", "seekers", "seekers_diagnosed"),
    *_with_subgroups("help.source_group.professional", "seekers", "seekers_diagnosed"),
    *_with_subgroups(
        "help.source.niem", "seekers", "seekers_burdened", "seekers_diagnosed"
    ),
    *_with_subgroups("help.source.schu", "seekers_diagnosed", "burdened_all"),
    *_with_subgroups("help.source.fami", "seekers_nonburdened", "seekers_burdened"),
    *(f"help.source.{option}.seekers" for option in ("psyo", "psya", "haus", "bera")),
    "diagnoses.diagnosis.distribution",
    *_with_subgroups("diagnoses.treatment", "any.diagnosed", "notrn.diagnosed"),
    *(
        f"diagnoses.type.{code}"
        for code in (
            "depr",
            "angs",
            "esst",
            "adhs",
            "ptbs",
            "bipo",
            "psyc",
            "bord",
            "other",
        )
    ),
    *_with_subgroups("symptoms.combined.burdened", "diagnosed", "not_diagnosed_no"),
    *_ASSOCIATION,
    *_STIG_ITEMS,
    *(
        f"{item}.{group}"
        for item in _STIG_ITEMS
        for group in ("burdened", "nonburdened")
    ),
    *_with_subgroups("stigma.stig.item5", "w", "m"),
    *_with_subgroups("stigma.stig.item1", "w", "m"),
)

_ABSENCE = "absences.absence.reported"
_DAYS = "absences.days.distribution"
_SBI_TOTAL = "burnout.sbi.total"

#: Chapter 6, absences and school burnout (R78).
SCHOOL_LIFE_METRICS: tuple[str, ...] = (
    _RESPONDENTS,
    _ABSENCE,
    *_with_subgroups(_ABSENCE, "burdened", "nonburdened", "w", "m"),
    _DAYS,
    *_with_subgroups(_DAYS, "burdened", "nonburdened"),
    "burnout.sbi.exhaustion",
    "burnout.sbi.cynicism",
    _SBI_TOTAL,
    *_with_subgroups(_SBI_TOTAL, *_LEVELS, "burdened", "nonburdened", "w", "m"),
)

_RES_TOTAL = "resilience.res.total"

#: Chapter 7, resilience (R78).
RESILIENCE_METRICS: tuple[str, ...] = (
    _RES_TOTAL,
    *_with_subgroups(_RES_TOTAL, "burdened", "nonburdened", "w", "m"),
)


#: Chapter 8, wishes (R79); the categories come from the wishes file.
WISHES_METRICS: tuple[str, ...] = ("wishes.suggestion.reported",)


def _appendix(key: str) -> AppendixSpec:
    return AppendixSpec(key=key, template=f"{TEMPLATE_DIR}/appendix_{key}.html")


INITIAL_REPORT = ReportDefinition(
    report_type=REPORT_TYPE,
    chapters=(
        _chapter("core", metrics=CORE_METRICS),  # 1 core results
        _chapter("intro", metrics=INTRO_METRICS),  # 2 introduction and reading guide
        _chapter("participation", metrics=PARTICIPATION_METRICS),  # 3 participation
        _chapter(  # 4 psychological burden
            "burden",
            "phq9",
            "gad7",
            "combined",
            "impairment",
            "selfharm",
            metrics=BURDEN_METRICS,
        ),
        _chapter(  # 5 help-seeking and stigma
            "help",
            "seeking",
            "sources",
            "diagnoses",
            "stigma",
            metrics=HELP_METRICS,
        ),
        _chapter(  # 6 absences and school burnout
            "school_life", "absences", "burnout", metrics=SCHOOL_LIFE_METRICS
        ),
        _chapter("resilience", metrics=RESILIENCE_METRICS),  # 7
        _chapter("wishes", needs_wishes=True, metrics=WISHES_METRICS),  # 8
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
