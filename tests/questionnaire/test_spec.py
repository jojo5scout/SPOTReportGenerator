from __future__ import annotations

import re
from typing import Any

import pytest
import yaml

from spot_report.questionnaire import (
    OTHER,
    CodeGroup,
    LanguageColumn,
    Question,
    QuestionKind,
    QuestionnaireSpec,
    Scale,
    Scoring,
    SpecError,
    UnknownVersionError,
    available_versions,
    load_spec,
    spec_from_mapping,
)

MINIMAL = """
version: "t.1"
response_id: id
metadata: [id, lang]
single_choice:
  Q1:
    codes: ["A", "B"]
numeric:
  N1: {min: 1, max: 5}
multi_select:
  MS:
    selected: "Y"
    options: [ONE, TWO]
    optional_options: [THREE]
free_text:
  - {code: "MS[other]", group: MS}
scales:
  S:
    scoring: sum
    range: [0, 3]
    columns: ["S[A]", "S[B]", "S[C]"]
    subscales:
      LOW: ["S[A]", "S[B]"]
"""


def minimal() -> dict[str, Any]:
    return yaml.safe_load(MINIMAL)


@pytest.fixture(scope="module")
def spec() -> QuestionnaireSpec:
    return load_spec("2026.1")


# --- loader ------------------------------------------------------------------------


def test_available_versions_lists_shipped_spec() -> None:
    assert "2026.1" in available_versions()


def test_load_spec_returns_requested_version(spec: QuestionnaireSpec) -> None:
    assert spec.version == "2026.1"
    assert spec.response_id == "id"


@pytest.mark.parametrize("version", ["1999.9", "", "../2026.1", "2026.1.yaml"])
def test_unknown_version_is_a_clear_error(version: str) -> None:
    with pytest.raises(UnknownVersionError, match="Unknown questionnaire version"):
        load_spec(version)


# --- accessors on the real spec -----------------------------------------------------


def test_scale_columns(spec: QuestionnaireSpec) -> None:
    assert spec.scale("PHQ9").columns == tuple(f"PHQ9[PHQQ{i}]" for i in range(1, 10))
    assert spec.scale("GAD7").columns == tuple(f"GAD7[GADQ{i}]" for i in range(1, 8))
    assert len(spec.scale("RES").columns) == 10
    assert len(spec.scale("STIG").columns) == 5
    assert spec.scale("STIG").scoring is Scoring.ITEMS
    # Answer codes 1 to 10 in the survey; the fixtures only use 1 to 9.
    assert (spec.scale("STIG").min_value, spec.scale("STIG").max_value) == (1, 10)
    assert spec.scale("PHQ9").scoring is Scoring.SUM


def test_scale_ranges(spec: QuestionnaireSpec) -> None:
    ranges = {s.name: (s.min_value, s.max_value) for s in spec.scales}
    assert ranges["PHQ9"] == (0, 3)
    assert ranges["GAD7"] == (0, 3)
    assert ranges["SBI"] == (0, 5)
    assert ranges["RES"] == (0, 4)


def test_sbi_subscales_partition_the_total(spec: QuestionnaireSpec) -> None:
    sbi = spec.scale("SBI")
    exhaustion = sbi.subscale("EXHAUSTION").columns
    cynicism = sbi.subscale("CYNICISM").columns
    assert (len(exhaustion), len(cynicism), len(sbi.columns)) == (4, 5, 9)
    assert set(exhaustion) | set(cynicism) == set(sbi.columns)
    assert not set(exhaustion) & set(cynicism)


def test_unknown_scale_and_subscale(spec: QuestionnaireSpec) -> None:
    with pytest.raises(KeyError, match="NOPE"):
        spec.scale("NOPE")
    with pytest.raises(KeyError, match="NOPE"):
        spec.scale("SBI").subscale("NOPE")


def test_question_lookup(spec: QuestionnaireSpec) -> None:
    sex = spec.question("DQSEX")
    assert sex.kind is QuestionKind.SINGLE_CHOICE
    assert sex.codes == ("M", "W", "D")

    item = spec.question("PHQ9[PHQQ9]")
    assert item.kind is QuestionKind.NUMERIC
    assert item.scale == "PHQ9"
    assert (item.min_value, item.max_value) == (0, 3)

    with pytest.raises(KeyError, match="NOPE"):
        spec.question("NOPE")


def test_multi_select_options_are_grouped_by_question(spec: QuestionnaireSpec) -> None:
    assert spec.multi_select_groups == ("DIAGQ1", "DIAGQ2", "DIAGQ3")
    options = spec.multi_select_options("DIAGQ3")
    codes = {q.code for q in options}
    assert {"DIAGQ3[NOT]", "DIAGQ3[MEDI]", "DIAGQ3[THER]"} <= codes
    assert all(q.group == "DIAGQ3" and q.selected == "Y" for q in options)
    assert all(not c.startswith(("DIAGQ1", "DIAGQ2")) for c in codes)
    with pytest.raises(KeyError, match="NOPE"):
        spec.multi_select_options("NOPE")


def test_yes_code_of_a_yes_no_question(spec: QuestionnaireSpec) -> None:
    assert spec.yes_code("DIAGQ0") == "Ja"
    assert spec.question("DIAGQ0").yes_code in spec.question("DIAGQ0").codes
    with pytest.raises(KeyError, match="not a yes/no question"):
        spec.yes_code("DQSEX")


def test_none_option_is_marked(spec: QuestionnaireSpec) -> None:
    marked = [q.code for q in spec.multi_select_options("DIAGQ3") if q.none_option]
    assert marked == ["DIAGQ3[NOT]"]
    assert [q.code for q in spec.multi_select_options("DIAGQ2") if q.none_option] == [
        "DIAGQ2[NIEM]"
    ]
    assert not any(q.none_option for q in spec.multi_select_options("DIAGQ1"))


def test_metadata_and_free_text_columns(spec: QuestionnaireSpec) -> None:
    assert set(spec.metadata_columns) == {
        "id",
        "submitdate",
        "lastpage",
        "startlanguage",
        "seed",
        "startdate",
        "datestamp",
    }
    assert "DIAGQ1[other]" in spec.free_text_columns
    assert not set(spec.metadata_columns) & set(spec.columns)
    assert not set(spec.free_text_columns) & set(spec.columns)


def test_column_sets_are_consistent(spec: QuestionnaireSpec) -> None:
    all_columns = set(spec.known_columns)
    assert len(spec.known_columns) == len(all_columns)
    assert all_columns == (
        set(spec.columns) | set(spec.metadata_columns) | set(spec.free_text_columns)
    )
    assert set(spec.required_columns) <= all_columns
    assert spec.question("ANGE2").required is False
    assert spec.question("DIAGQ3[STAT]").required is False


def test_every_scale_column_is_a_known_question(spec: QuestionnaireSpec) -> None:
    for scale in spec.scales:
        for column in scale.columns:
            assert spec.question(column).scale == scale.name


# --- loader on snippets --------------------------------------------------------------


def test_minimal_snippet_loads() -> None:
    spec = spec_from_mapping(minimal())
    assert spec.columns == (
        "Q1",
        "N1",
        "MS[ONE]",
        "MS[TWO]",
        "MS[THREE]",
        "S[A]",
        "S[B]",
        "S[C]",
    )
    assert spec.question("MS[THREE]").required is False
    assert spec.question("MS[other]").kind is QuestionKind.FREE_TEXT
    assert spec.other_text("MS") == spec.question("MS[other]")
    assert spec.other_text("S") is None
    assert spec.question("Q1").yes_code is None
    assert not any(q.none_option for q in spec.multi_select_options("MS"))


def test_yes_code_and_none_option_load() -> None:
    data = _edited(
        ("set", ("single_choice", "Q1", "yes_code"), "B"),
        ("set", ("multi_select", "MS", "none_option"), "THREE"),
    )
    spec = spec_from_mapping(data)
    assert spec.yes_code("Q1") == "B"
    marked = [q.code for q in spec.multi_select_options("MS") if q.none_option]
    assert marked == ["MS[THREE]"]


Edit = tuple[str, tuple[str | int, ...], Any]


def _edited(*edits: Edit) -> dict[str, Any]:
    """The minimal spec with edits applied: ("set" | "append" | "drop", path, value)."""
    data = minimal()
    for action, path, value in edits:
        parent: Any = data
        for step in path[:-1]:
            parent = parent[step]
        if action == "set":
            parent[path[-1]] = value
        elif action == "append":
            parent[path[-1]].append(value)
        else:
            del parent[path[-1]]
    return data


MALFORMED: list[tuple[Edit, str]] = [
    (("set", ("extra",), 1), "unknown keys"),
    (("set", ("single_choice", "Q1", "extra"), 1), "unknown keys"),
    (("set", ("scales", "S", "extra"), 1), "unknown keys"),
    (("set", ("multi_select", "MS", "extra"), 1), "unknown keys"),
    (("set", ("free_text", 0, "extra"), 1), "unknown keys"),
    (("drop", ("version",), None), "version"),
    (("set", ("version",), 2026.1), "version"),
    (("set", ("response_id",), "Q1"), "not a metadata column"),
    (("set", ("response_id",), "missing"), "not a metadata column"),
    (("append", ("metadata",), "Q1"), "Duplicate column code: Q1"),
    (("set", ("numeric", "Q1"), {"min": 0, "max": 1}), "Duplicate column code: Q1"),
    (("append", ("free_text",), {"code": "N1"}), "Duplicate column code: N1"),
    (("append", ("multi_select", "MS", "options"), "ONE"), "Duplicate column code"),
    (("append", ("scales", "S", "columns"), "N1"), "Duplicate column code: N1"),
    (("append", ("scales", "S", "columns"), "S[A]"), "Duplicate column code: S[A]"),
    (("append", ("scales", "S", "subscales", "LOW"), "N1"), "outside"),
    (("set", ("scales", "S", "scoring"), "mean"), "scoring"),
    (("set", ("scales", "S", "range"), [3, 0]), "above maximum"),
    (("set", ("scales", "S", "range"), [0]), "range"),
    (("set", ("scales", "S", "columns"), []), "no columns"),
    (("set", ("numeric", "N1"), {"min": 1.5, "max": 5}), "integers"),
    (("set", ("numeric", "N1"), {"min": 1}), "integers"),
    (("set", ("single_choice", "Q1", "codes"), []), "must not be empty"),
    (("set", ("single_choice", "Q1", "codes"), ["A", "A"]), "duplicate codes"),
    (("set", ("single_choice", "Q1", "codes"), [True, False]), "string"),
    (("set", ("multi_select", "MS", "selected"), True), "selected"),
    (("set", ("single_choice", "Q1", "yes_code"), "C"), "exactly two codes"),
    (("set", ("single_choice", "Q1", "yes_code"), True), "yes_code"),
    (("set", ("multi_select", "MS", "none_option"), "FOUR"), "one of the options"),
    (("set", ("multi_select", "MS", "none_option"), ["ONE"]), "none_option"),
    (("set", ("single_choice", "Q1", "required"), "yes"), "true or false"),
    (("set", ("free_text",), {}), "list"),
    (("set", ("metadata",), "id"), "list"),
    # --- format extensions of ADR 0005 §3.6 (R53) ---
    (("set", ("single_choice", "Q1", "no_answer_code"), "B"), "needs a yes_code"),
    (("set", ("optional_metadata",), "seed"), "list"),
    (("set", ("optional_metadata",), ["id"]), "Duplicate column code: id"),
    (("set", ("scales", "S", "reverse"), "S[A]"), "list"),
    (("set", ("scales", "S", "reverse"), ["N1"]), "outside the scale"),
    (("set", ("scales", "S", "reverse"), ["S[A]", "S[A]"]), "reversed column twice"),
    (("set", ("scales", "S", "item_offset"), 1.5), "item_offset"),
    (("set", ("scales", "S", "item_offset"), True), "item_offset"),
    (("set", ("language",), "lang"), "language must be a mapping"),
    (("set", ("language",), {"column": "lang"}), "language.codes"),
    (("set", ("language",), {"codes": ["de"]}), "language.column"),
    (("set", ("language",), {"column": "lang", "codes": []}), "must not be empty"),
    (("set", ("language",), {"column": "lang", "codes": ["de", "de"]}), "duplicate"),
    (("set", ("language",), {"column": "Q1", "codes": ["de"]}), "not a metadata"),
    (("set", ("language",), {"column": "x", "codes": ["de"]}), "not a metadata"),
    (("set", ("language",), {"column": "lang", "codes": ["de"], "x": 1}), "unknown"),
    (("set", ("single_choice", "Q1", "groups"), ["A"]), "groups must be a mapping"),
    (("set", ("single_choice", "Q1", "groups"), {"g": []}), "has no codes"),
    (("set", ("single_choice", "Q1", "groups"), {"g": "A"}), "must be a list"),
    (("set", ("single_choice", "Q1", "groups"), {"g": ["C"]}), "unknown codes"),
    (("set", ("single_choice", "Q1", "groups"), {"g": ["A", "A"]}), "code twice"),
    (("set", ("single_choice", "Q1", "groups"), {"Big": ["A"]}), "name must match"),
    (("set", ("single_choice", "Q1", "groups"), {"a.b": ["A"]}), "name must match"),
    (("set", ("multi_select", "MS", "groups"), {"g": ["FOUR"]}), "unknown codes"),
    (("set", ("multi_select", "MS", "groups"), {"g": ["MS[ONE]"]}), "unknown codes"),
    (("append", ("multi_select", "MS", "options"), "other"), "reserved"),
]


@pytest.mark.parametrize(("edit", "message"), MALFORMED)
def test_malformed_snippets_are_rejected(edit: Edit, message: str) -> None:
    with pytest.raises(SpecError, match=re.escape(message)):
        spec_from_mapping(_edited(edit))


def test_yes_code_needs_exactly_two_codes() -> None:
    data = _edited(
        ("append", ("single_choice", "Q1", "codes"), "C"),
        ("set", ("single_choice", "Q1", "yes_code"), "A"),
    )
    with pytest.raises(SpecError, match="exactly two codes"):
        spec_from_mapping(data)


def test_top_level_must_be_a_mapping() -> None:
    with pytest.raises(SpecError, match="mapping"):
        spec_from_mapping(["not", "a", "mapping"])


def test_duplicate_scale_is_rejected() -> None:
    columns = ("A", "B")
    scale = Scale("S", Scoring.SUM, 0, 1, columns)
    questions = tuple(Question(c, QuestionKind.NUMERIC) for c in ("id", *columns))
    questions = (Question("id", QuestionKind.METADATA), *questions[1:])
    with pytest.raises(SpecError, match="Duplicate scale"):
        QuestionnaireSpec("t", "id", questions, (scale, scale))


def test_scale_with_unknown_columns_is_rejected() -> None:
    scale = Scale("S", Scoring.SUM, 0, 1, ("A", "MISSING"))
    questions = (
        Question("id", QuestionKind.METADATA),
        Question("A", QuestionKind.NUMERIC),
    )
    with pytest.raises(SpecError, match=r"unknown columns: \['MISSING'\]"):
        QuestionnaireSpec("t", "id", questions, (scale,))


# --- format extensions of ADR 0005 §3.6 (R53) ---------------------------------------


def test_yes_code_with_no_answer_code_loads() -> None:
    data = _edited(
        ("append", ("single_choice", "Q1", "codes"), "C"),
        ("set", ("single_choice", "Q1", "yes_code"), "A"),
        ("set", ("single_choice", "Q1", "no_answer_code"), "C"),
    )
    spec = spec_from_mapping(data)
    assert spec.yes_code("Q1") == "A"
    assert spec.no_code("Q1") == "B"
    assert spec.no_answer_code("Q1") == "C"
    assert spec.question("Q1").codes == ("A", "B", "C")


def test_yes_no_question_without_no_answer_code() -> None:
    spec = spec_from_mapping(_edited(("set", ("single_choice", "Q1", "yes_code"), "B")))
    assert spec.no_code("Q1") == "A"
    assert spec.no_answer_code("Q1") is None
    with pytest.raises(KeyError, match="not a yes/no question"):
        spec_from_mapping(minimal()).no_code("Q1")
    with pytest.raises(KeyError, match="not a yes/no question"):
        spec_from_mapping(minimal()).no_answer_code("Q1")


@pytest.mark.parametrize(
    ("codes", "no_answer", "message"),
    [
        (["A", "B"], "B", "exactly three codes"),
        (["A", "B", "C", "D"], "C", "exactly three codes"),
        (["A", "B", "C"], "A", "other than the yes code"),
        (["A", "B", "C"], "X", "other than the yes code"),
        (["A", "B", "C"], True, "no_answer_code must be a non-empty string"),
        (["A", "B", "C"], None, "exactly two codes"),
    ],
)
def test_malformed_no_answer_code_is_rejected(
    codes: list[str], no_answer: object, message: str
) -> None:
    data = minimal()
    question = data["single_choice"]["Q1"]
    question.update(codes=codes, yes_code="A")
    if no_answer is not None:
        question["no_answer_code"] = no_answer
    with pytest.raises(SpecError, match=re.escape(message)):
        spec_from_mapping(data)


def test_reverse_and_item_offset_load() -> None:
    data = _edited(
        ("set", ("scales", "S", "reverse"), ["S[C]", "S[A]"]),
        ("set", ("scales", "S", "item_offset"), 1),
    )
    scale = spec_from_mapping(data).scale("S")
    assert scale.reverse == ("S[C]", "S[A]")
    assert scale.item_offset == 1
    assert (scale.min_value, scale.max_value) == (0, 3)
    assert (scale.score_min, scale.score_max) == (1, 4)


def test_scale_defaults_reverse_nothing_and_add_nothing() -> None:
    scale = spec_from_mapping(minimal()).scale("S")
    assert scale.reverse == ()
    assert scale.item_offset == 0
    assert (scale.score_min, scale.score_max) == (0, 3)


def test_optional_metadata_columns_load() -> None:
    spec = spec_from_mapping(_edited(("set", ("optional_metadata",), ["stamp"])))
    stamp = spec.question("stamp")
    assert stamp.kind is QuestionKind.METADATA
    assert stamp.required is False
    assert spec.metadata_columns == ("id", "lang", "stamp")
    assert "stamp" not in spec.required_columns
    assert "id" in spec.required_columns


def test_language_column_loads() -> None:
    data = _edited(("set", ("language",), {"column": "lang", "codes": ["de", "en"]}))
    spec = spec_from_mapping(data)
    assert spec.language == LanguageColumn("lang", ("de", "en"))
    # The language column stays metadata: it is no item column.
    assert spec.question("lang").kind is QuestionKind.METADATA
    assert "lang" not in spec.columns
    assert spec_from_mapping(minimal()).language is None


def test_language_column_may_be_optional_metadata() -> None:
    data = _edited(
        ("set", ("optional_metadata",), ["lang2"]),
        ("set", ("language",), {"column": "lang2", "codes": ["de"]}),
    )
    assert spec_from_mapping(data).language == LanguageColumn("lang2", ("de",))


def test_single_choice_code_groups_load() -> None:
    data = _edited(
        ("append", ("single_choice", "Q1", "codes"), "C"),
        ("set", ("single_choice", "Q1", "groups"), {"6plus": ["B", "C"], "low": ["A"]}),
    )
    spec = spec_from_mapping(data)
    assert spec.groups_of("Q1") == (
        CodeGroup("Q1", "6plus", ("B", "C")),
        CodeGroup("Q1", "low", ("A",)),
    )
    assert spec.code_group("Q1", "6plus").codes == ("B", "C")
    assert spec.groups_of("N1") == ()
    with pytest.raises(KeyError, match="no code group nope"):
        spec.code_group("Q1", "nope")
    with pytest.raises(KeyError, match="multi-select"):
        spec.code_group_columns("Q1", "low")


def test_multi_select_code_groups_load_with_other() -> None:
    data = _edited(
        (
            "set",
            ("multi_select", "MS", "groups"),
            {"some": ["TWO", "ONE"], "rest": ["THREE", OTHER]},
        ),
    )
    spec = spec_from_mapping(data)
    assert [g.name for g in spec.groups_of("MS")] == ["some", "rest"]
    assert spec.code_group("MS", "rest").codes == ("THREE", "other")
    assert spec.code_group_columns("MS", "some") == ("MS[TWO]", "MS[ONE]")
    assert spec.code_group_columns("MS", "rest") == ("MS[THREE]", "MS[other]")


def test_other_in_a_group_needs_a_free_text_column() -> None:
    data = _edited(
        ("set", ("multi_select", "MS", "groups"), {"rest": [OTHER]}),
        ("drop", ("free_text", 0), None),
    )
    with pytest.raises(SpecError, match="unknown codes: \\['other'\\]"):
        spec_from_mapping(data)


def test_code_group_of_an_unknown_or_numeric_question_is_rejected() -> None:
    questions = (
        Question("id", QuestionKind.METADATA),
        Question("A", QuestionKind.NUMERIC),
    )
    for question in ("A", "MISSING"):
        group = CodeGroup(question, "g", ("1",))
        with pytest.raises(SpecError, match="neither a single-choice nor"):
            QuestionnaireSpec("t", "id", questions, (), groups=(group,))


def test_duplicate_code_group_is_rejected() -> None:
    questions = (
        Question("id", QuestionKind.METADATA),
        Question("Q", QuestionKind.SINGLE_CHOICE, codes=("A", "B")),
    )
    group = CodeGroup("Q", "g", ("A",))
    with pytest.raises(SpecError, match=r"Duplicate code group: Q\.g"):
        QuestionnaireSpec("t", "id", questions, (), groups=(group, group))


def test_spec_2026_1_uses_no_extension_it_does_not_need(
    spec: QuestionnaireSpec,
) -> None:
    # R53 only extends the format; the scoring of 2026.1 changes with R54.
    assert spec.language is None
    assert spec.groups == ()
    assert all(not q.no_answer_code for q in spec.questions)
    assert all(q.required for q in spec.questions if q.kind is QuestionKind.METADATA)
