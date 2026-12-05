"""Spec 2026.2 and the scoring adjustments of spec 2026.1 (ADR 0005 appendix A.3).

The expected codes are written out here on purpose: the test is the second record of
appendix A.3, so a change to the spec file has to be made twice.
"""

from __future__ import annotations

import pytest

from spot_report.questionnaire import (
    OTHER,
    CodeGroup,
    LanguageColumn,
    QuestionKind,
    QuestionnaireSpec,
    Scoring,
    available_versions,
    load_spec,
)


@pytest.fixture(scope="module")
def spec() -> QuestionnaireSpec:
    return load_spec("2026.2")


@pytest.fixture(scope="module")
def spec_2026_1() -> QuestionnaireSpec:
    return load_spec("2026.1")


def test_both_versions_are_available() -> None:
    assert available_versions() == ("2026.1", "2026.2")


def test_version_and_response_id(spec: QuestionnaireSpec) -> None:
    assert spec.version == "2026.2"
    assert spec.response_id == "id"


# --- metadata and language -----------------------------------------------------------


def test_metadata_with_optional_date_stamps(spec: QuestionnaireSpec) -> None:
    assert spec.metadata_columns == (
        "id",
        "submitdate",
        "lastpage",
        "startlanguage",
        "seed",
        "startdate",
        "datestamp",
    )
    optional = {c for c in spec.metadata_columns if not spec.question(c).required}
    assert optional == {"startdate", "datestamp"}


def test_language_column(spec: QuestionnaireSpec) -> None:
    assert spec.language == LanguageColumn("startlanguage", ("de", "en"))
    assert spec.question("startlanguage").kind is QuestionKind.METADATA


# --- single-choice and numeric questions ------------------------------------------


SINGLE_CHOICE = {
    "DQSEX": ("M", "W", "D"),
    "DQSTUFE": ("Gym1", "Gym2", "Gym3", "Gym4"),
    "FEHLTAGQ0": ("FEJA", "FENE"),
    "FEHLTAGQ1": ("FE01", "FE03", "FE06", "FE11", "FE20"),
    "HELPNEED": ("HJA", "HNEIN", "HNOAN"),
    "DIAGQ0": ("Ja", "Nein", "NOANS"),
    "ANGE1": ("Ja", "Nein"),
}


def test_single_choice_codes(spec: QuestionnaireSpec) -> None:
    actual = {
        q.code: q.codes for q in spec.questions if q.kind is QuestionKind.SINGLE_CHOICE
    }
    assert actual == SINGLE_CHOICE


@pytest.mark.parametrize(
    ("code", "yes", "no", "no_answer"),
    [
        ("DIAGQ0", "Ja", "Nein", "NOANS"),
        ("HELPNEED", "HJA", "HNEIN", "HNOAN"),
        ("FEHLTAGQ0", "FEJA", "FENE", None),
        ("ANGE1", "Ja", "Nein", None),
    ],
)
def test_yes_no_questions(
    spec: QuestionnaireSpec, code: str, yes: str, no: str, no_answer: str | None
) -> None:
    assert spec.yes_code(code) == yes
    assert spec.no_code(code) == no
    assert spec.no_answer_code(code) == no_answer


def test_absence_days_group(spec: QuestionnaireSpec) -> None:
    assert spec.groups_of("FEHLTAGQ1") == (
        CodeGroup("FEHLTAGQ1", "6plus", ("FE06", "FE11", "FE20")),
    )


def test_numeric_ranges(spec: QuestionnaireSpec) -> None:
    age = spec.question("DQAGE")
    impairment = spec.question("SIPHQ")
    assert (age.min_value, age.max_value) == (10, 25)
    assert (impairment.min_value, impairment.max_value) == (0, 3)


# --- multi-select questions and free text -----------------------------------------


def _option_codes(spec: QuestionnaireSpec, group: str) -> tuple[str, ...]:
    return tuple(
        q.code.removeprefix(f"{group}[").removesuffix("]")
        for q in spec.multi_select_options(group)
    )


def test_multi_select_questions(spec: QuestionnaireSpec) -> None:
    # DIAGQ2 was removed; HELPALL is new.
    assert spec.multi_select_groups == ("HELPALL", "DIAGQ1", "DIAGQ3")
    assert _option_codes(spec, "HELPALL") == (
        "FAMI",
        "FREU",
        "HAUS",
        "SCHU",
        "LEHR",
        "PSYO",
        "PSYA",
        "BERA",
        "NIEM",
        "SOZI",
    )
    assert _option_codes(spec, "DIAGQ1") == (
        "DEPR",
        "ANGS",
        "ESST",
        "ADHS",
        "PTBS",
        "BIPO",
        "PSYC",
        "BORD",
    )
    assert _option_codes(spec, "DIAGQ3") == ("NOTRN", "MEDI", "THER")


def test_every_option_is_required_and_marked_with_y(spec: QuestionnaireSpec) -> None:
    for group in spec.multi_select_groups:
        for option in spec.multi_select_options(group):
            assert option.required, option.code
            assert option.selected == "Y", option.code


def test_none_options(spec: QuestionnaireSpec) -> None:
    def marked(group: str) -> list[str]:
        return [q.code for q in spec.multi_select_options(group) if q.none_option]

    assert marked("HELPALL") == ["HELPALL[NIEM]"]
    assert marked("DIAGQ3") == ["DIAGQ3[NOTRN]"]
    assert marked("DIAGQ1") == []


def test_help_source_groups(spec: QuestionnaireSpec) -> None:
    groups = {g.name: g.codes for g in spec.groups_of("HELPALL")}
    assert groups == {
        "private": ("FAMI", "FREU"),
        "school": ("SCHU", "SOZI", "LEHR"),
        "professional": ("HAUS", "PSYO", "PSYA", "BERA"),
        "other": (OTHER,),
        "nobody": ("NIEM",),
    }
    # The groups cover every option and the "other" text exactly once.
    members = [code for codes in groups.values() for code in codes]
    assert sorted(members) == sorted((*_option_codes(spec, "HELPALL"), OTHER))
    assert spec.code_group_columns("HELPALL", "other") == ("HELPALL[other]",)


def test_free_text_columns(spec: QuestionnaireSpec) -> None:
    assert spec.free_text_columns == (
        "HELPALL[other]",
        "DIAGQ1[other]",
        "DIAGQ3[other]",
        "ANGE2",
    )
    for group in spec.multi_select_groups:
        other = spec.other_text(group)
        assert other is not None
        assert other.code == f"{group}[other]"


def test_removed_columns_are_unknown(spec: QuestionnaireSpec) -> None:
    known = set(spec.known_columns)
    assert not {c for c in known if c.startswith("DIAGQ2")}
    assert "DIAGQ3[NOT]" not in known
    assert "DIAGQ3[STAT]" not in known


# --- scales ------------------------------------------------------------------------


def test_scales(spec: QuestionnaireSpec) -> None:
    summary = {
        s.name: (s.scoring, s.min_value, s.max_value, len(s.columns))
        for s in spec.scales
    }
    assert summary == {
        "PHQ9": (Scoring.SUM, 0, 3, 9),
        "GAD7": (Scoring.SUM, 0, 3, 7),
        "SBI": (Scoring.SUM, 1, 6, 9),
        "RES": (Scoring.SUM, 0, 4, 10),
        "STIG": (Scoring.ITEMS, 1, 10, 5),
    }


def test_sbi_subscales_and_score_ranges(spec: QuestionnaireSpec) -> None:
    sbi = spec.scale("SBI")
    assert sbi.item_offset == 0
    assert (sbi.score_min, sbi.score_max) == (1, 6)
    sums = {
        s.name: (len(s.columns) * sbi.score_min, len(s.columns) * sbi.score_max)
        for s in sbi.subscales
    }
    assert sums == {"EXHAUSTION": (4, 24), "CYNICISM": (5, 30)}
    total = (len(sbi.columns) * sbi.score_min, len(sbi.columns) * sbi.score_max)
    assert total == (9, 54)


def test_reversed_columns(spec: QuestionnaireSpec) -> None:
    assert spec.scale("STIG").reverse == ("StigmaQ1", "StigmaQ3")
    for scale in spec.scales:
        if scale.name != "STIG":
            assert scale.reverse == (), scale.name
            assert scale.item_offset == 0, scale.name


def test_scales_other_than_sbi_match_2026_1(
    spec: QuestionnaireSpec, spec_2026_1: QuestionnaireSpec
) -> None:
    for name in ("PHQ9", "GAD7", "RES", "STIG"):
        assert spec.scale(name) == spec_2026_1.scale(name), name
    sbi, sbi_old = spec.scale("SBI"), spec_2026_1.scale("SBI")
    assert sbi.columns == sbi_old.columns
    assert sbi.subscales == sbi_old.subscales


# --- adjustments to spec 2026.1 (ADR 0005 §3.8, Q6 and Q7) -----------------------


def test_2026_1_reverses_the_same_stig_items(spec_2026_1: QuestionnaireSpec) -> None:
    assert spec_2026_1.scale("STIG").reverse == ("StigmaQ1", "StigmaQ3")


def test_2026_1_scores_sbi_on_the_2026_2_basis(
    spec: QuestionnaireSpec, spec_2026_1: QuestionnaireSpec
) -> None:
    sbi = spec_2026_1.scale("SBI")
    assert (sbi.min_value, sbi.max_value) == (0, 5)
    assert sbi.item_offset == 1
    new = spec.scale("SBI")
    assert (sbi.score_min, sbi.score_max) == (new.score_min, new.score_max)


def test_2026_1_has_no_other_scoring_changes(spec_2026_1: QuestionnaireSpec) -> None:
    for scale in spec_2026_1.scales:
        if scale.name != "STIG":
            assert scale.reverse == (), scale.name
        if scale.name != "SBI":
            assert scale.item_offset == 0, scale.name
    assert spec_2026_1.language is None
    assert spec_2026_1.groups == ()
