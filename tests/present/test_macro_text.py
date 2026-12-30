"""Text helpers: words, small-number sentences, level lists and ranked lists."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from spot_report.present import macro_text as t
from spot_report.present.macro_context import (
    DASH,
    MacroError,
    MissingContextError,
    MissingLabelError,
    UnknownMetricError,
)
from tests.present.macro_testkit import LEVELS, dist, make_labels, make_mc, prop, summ


def test_zahlwort(mc_empty) -> None:  # noqa: ANN001
    assert [t.zahlwort(mc_empty, i) for i in (1, 8, 12)] == ["one", "eight", "twelve"]
    assert t.zahlwort(mc_empty, 13) == "13"
    with pytest.raises(MacroError):
        t.zahlwort(mc_empty, True)


def test_join_de(mc_empty) -> None:  # noqa: ANN001
    assert t.join_de(mc_empty, []) == ""
    assert t.join_de(mc_empty, ["A"]) == "A"
    assert t.join_de(mc_empty, ["A", "B"]) == "A and B"
    assert t.join_de(mc_empty, ("A", "B", "C")) == "A, B and C"
    assert t.join_de(mc_empty, ["A", "B", "C"], "or") == "A, B or C"


def test_date_text(mc_empty) -> None:  # noqa: ANN001
    assert t.date_text(mc_empty, date(2026, 11, 2)) == "2. month11 2026"
    assert t.date_text(mc_empty, "2026-05-15") == "15. month5 2026"


def test_missing_label_sections_are_named() -> None:
    labels = make_labels(other={})
    mc = make_mc({}, labels=labels)
    with pytest.raises(MissingLabelError, match="NUMBER_WORDS"):
        t.zahlwort(mc, 3)
    with pytest.raises(MissingLabelError, match="MONTHS"):
        t.date_text(mc, "2026-05-15")
    with pytest.raises(MissingLabelError, match=r"JOIN"):
        t.join_de(mc, ["A", "B"])


@pytest.fixture
def mc_empty():  # noqa: ANN201
    return make_mc({})


# -- sentences -----------------------------------------------------------------------


def test_sentence_count_variants() -> None:
    mc = make_mc(
        {
            "a.b.k32": prop(32, 600),
            "a.b.k4": prop(4, 600),
            "a.b.k0": prop(0, 600),
            "a.b.hid": prop(3, 9),
        }
    )
    assert t.sentence_count(mc, "a.b.k32") == "That is 32 pupils."
    assert t.sentence_count(mc, "a.b.k4") == "That is fewer than five pupils."
    assert t.sentence_count(mc, "a.b.k0") == "Nobody."
    assert t.sentence_count(mc, "a.b.hid") == DASH


def test_sentence_nobody_leaves_out_the_sentence_for_zero() -> None:
    mc = make_mc({"a.b.k5": prop(5, 80), "a.b.k2": prop(2, 80), "a.b.k0": prop(0, 80)})
    assert t.sentence_nobody(mc, "a.b.k5") == "5 turned to nobody."
    assert t.sentence_nobody(mc, "a.b.k2") == "Fewer than five turned to nobody."
    assert t.sentence_nobody(mc, "a.b.k0") == ""


def test_sentences_never_print_a_count_of_one_to_four() -> None:
    mc = make_mc({f"a.b.k{k}": prop(k, 80) for k in (1, 2, 3, 4)})
    for k in (1, 2, 3, 4):
        text = t.sentence_count(mc, f"a.b.k{k}") + t.sentence_nobody(mc, f"a.b.k{k}")
        assert str(k) not in text


# -- levels --------------------------------------------------------------------------


def level_metrics(base: str, values: dict[str, tuple[int, int]]) -> dict:
    return {f"{base}.{code.lower()}": prop(k, n) for code, (k, n) in values.items()}


def test_level_subgroups_accepts_the_known_shapes() -> None:
    expected = [(".gym1", "L1"), (".gym2", "L2"), (".gym3", "L3"), (".gym4", "L4")]
    assert t.level_subgroups(LEVELS) == expected
    assert t.level_subgroups(list(LEVELS.items())) == expected
    objects = [SimpleNamespace(code=c, label=lbl) for c, lbl in LEVELS.items()]
    assert t.level_subgroups(objects) == expected
    mappings = [{"code": c, "label": lbl} for c, lbl in LEVELS.items()]
    assert t.level_subgroups(mappings) == expected


def test_levels_all_ge5() -> None:
    base = "a.b.group"
    ok = make_mc(
        level_metrics(
            base, {"Gym1": (20, 80), "Gym2": (5, 90), "Gym3": (30, 70), "Gym4": (9, 50)}
        )
    )
    assert t.levels_all_ge5(ok, base, LEVELS) is True
    four = make_mc(
        level_metrics(
            base, {"Gym1": (20, 80), "Gym2": (4, 90), "Gym3": (30, 70), "Gym4": (9, 50)}
        )
    )
    assert t.levels_all_ge5(four, base, LEVELS) is False
    hidden = make_mc(
        level_metrics(
            base, {"Gym1": (20, 80), "Gym2": (6, 9), "Gym3": (30, 70), "Gym4": (9, 50)}
        )
    )
    assert t.levels_all_ge5(hidden, base, LEVELS) is False


def test_range_text_share_skips_levels_below_five() -> None:
    base = "a.b.group"
    mc = make_mc(
        level_metrics(
            base,
            {"Gym1": (20, 100), "Gym2": (2, 100), "Gym3": (31, 100), "Gym4": (24, 100)},
        )
    )
    # Gym2 has 2 respondents in the group: not named, not the lower end of the range
    assert t.range_text(mc, base, LEVELS) == "20\u00a0% (L1) to 31\u00a0% (L3)"


def test_range_text_share_below_one_percent_and_single() -> None:
    base = "a.b.group"
    mc = make_mc(
        level_metrics(
            base,
            {"Gym1": (5, 1100), "Gym2": (3, 100), "Gym3": (3, 100), "Gym4": (30, 100)},
        )
    )
    assert t.range_text(mc, base, LEVELS) == "<1\u00a0% (L1) to 30\u00a0% (L4)"
    one = make_mc(
        level_metrics(
            base,
            {"Gym1": (30, 100), "Gym2": (3, 100), "Gym3": (3, 100), "Gym4": (3, 100)},
        )
    )
    assert t.range_text(one, base, LEVELS) == "30\u00a0% (L1)"
    none = make_mc(
        level_metrics(
            base,
            {"Gym1": (3, 100), "Gym2": (3, 100), "Gym3": (3, 100), "Gym4": (3, 100)},
        )
    )
    assert t.range_text(none, base, LEVELS) == ""


def test_range_text_equal_values_name_first_and_last_level() -> None:
    base = "a.b.group"
    mc = make_mc(level_metrics(base, dict.fromkeys(LEVELS, (20, 100))))
    assert t.range_text(mc, base, LEVELS) == "20\u00a0% (L1) to 20\u00a0% (L4)"


def test_range_text_mean_skips_hidden_levels() -> None:
    base = "a.b.score"
    mc = make_mc(
        {
            f"{base}.gym1": summ(80, 24.34),
            f"{base}.gym2": summ(9, 10.0),  # below 10: not named
            f"{base}.gym3": summ(70, 27.35),
            f"{base}.gym4": summ(60, 25.0),
        }
    )
    assert t.range_text(mc, base, LEVELS, kind="mean") == "24.3 (L1) to 27.4 (L3)"
    with pytest.raises(MacroError, match="kind"):
        t.range_text(mc, base, LEVELS, kind="other")


def gender_levels(
    base: str, w: dict[str, tuple[int, int]], m: dict[str, tuple[int, int]]
) -> dict:
    out = {}
    for gender, values in (("w", w), ("m", m)):
        for code, (k, n) in values.items():
            out[f"{base}.{code.lower()}_{gender}"] = prop(k, n)
    return out


def test_level_gender_note_all_one_several_none() -> None:
    base = "a.b.group"
    girls_all = {
        "Gym1": (20, 100),
        "Gym2": (22, 100),
        "Gym3": (21, 100),
        "Gym4": (23, 100),
    }
    boys_one = {"Gym1": (3, 80), "Gym2": (2, 80), "Gym3": (13, 78), "Gym4": (1, 80)}
    mc = make_mc(gender_levels(base, girls_all, boys_one))
    assert t.level_gender_note(mc, base, LEVELS) == (
        "girls: every level between 20\u00a0% and 23\u00a0%. "
        "boys: only L3 (13 of 78, 17\u00a0%)."
    )
    boys_several = {
        "Gym1": (10, 80),
        "Gym2": (2, 80),
        "Gym3": (13, 78),
        "Gym4": (1, 80),
    }
    mc = make_mc(gender_levels(base, boys_several, boys_several))
    assert t.level_gender_note(mc, base, LEVELS) == (
        "girls: L1 and L3 between 13\u00a0% and 17\u00a0%. "
        "boys: L1 and L3 between 13\u00a0% and 17\u00a0%."
    )
    nothing = dict.fromkeys(LEVELS, (3, 80))
    mc = make_mc(gender_levels(base, nothing, nothing))
    assert t.level_gender_note(mc, base, LEVELS) == "girls: no level. boys: no level."


def test_level_gender_note_hidden_levels_are_not_named() -> None:
    base = "a.b.group"
    girls = {"Gym1": (6, 9), "Gym2": (22, 100), "Gym3": (21, 100), "Gym4": (23, 100)}
    mc = make_mc(gender_levels(base, girls, girls))
    note = t.level_gender_note(mc, base, LEVELS)
    assert "L1" not in note  # its group has 9 respondents: hidden, not named
    assert "L2, L3 and L4" in note


# -- ranked lists --------------------------------------------------------------------


def source_metrics(counts: dict[str, int], n: int = 170, base: str = "seekers") -> dict:
    return {
        f"help.source.{code.lower()}.{base}": prop(k, n) for code, k in counts.items()
    }


def test_top_source() -> None:
    mc = make_mc(source_metrics({"PSYO": 43, "BERA": 17}))
    assert (
        t.top_source(mc, "professional", "seekers")
        == "to a psychologist (43; 25\u00a0%)"
    )


def test_top_source_tie_goes_to_the_first_option() -> None:
    mc = make_mc(source_metrics({"PSYO": 20, "BERA": 20}))
    assert t.top_source(mc, "professional", "seekers").startswith("to a psychologist")
    mc = make_mc(source_metrics({"PSYO": 6, "BERA": 20}))
    assert t.top_source(mc, "professional", "seekers").startswith("to counselling")


def test_top_source_below_five_and_hidden() -> None:
    mc = make_mc(source_metrics({"PSYO": 4, "BERA": 1}))
    assert t.top_source(mc, "professional", "seekers") == "no top"
    mc = make_mc(source_metrics({"PSYO": 4, "BERA": 1}, n=9))
    assert t.top_source(mc, "professional", "seekers") == DASH


def test_top_source_below_one_percent() -> None:
    mc = make_mc(source_metrics({"PSYO": 5, "BERA": 0}, n=1200))
    assert (
        t.top_source(mc, "professional", "seekers")
        == "to a psychologist (5; <1\u00a0%)"
    )


def test_top_source_unknown_group_and_code() -> None:
    mc = make_mc(source_metrics({"PSYO": 5, "BERA": 0}))
    with pytest.raises(MacroError, match="nope"):
        t.top_source(mc, "nope", "seekers")
    with pytest.raises(UnknownMetricError, match=r"help\.source\.fami\.seekers"):
        t.top_source(mc, "private", "seekers")


def diagnosis_metrics(counts: dict[str, int], n: int = 600) -> dict:
    return {f"diagnoses.type.{code.lower()}": prop(k, n) for code, k in counts.items()}


def test_top_diagnoses_lists_only_entries_of_five_or_more() -> None:
    mc = make_mc(diagnosis_metrics({"DEPR": 45, "ANGS": 32, "ADHS": 21, "other": 99}))
    assert (
        t.top_diagnoses(mc, 3) == "Depression (45 persons), Anxiety (32) and ADHD (21)"
    )
    assert t.top_diagnoses(mc, 2) == "Depression (45 persons) and Anxiety (32)"
    few = make_mc(diagnosis_metrics({"DEPR": 45, "ANGS": 4, "ADHS": 1, "other": 99}))
    assert t.top_diagnoses(few, 3) == "Depression (45 persons)"
    none = make_mc(diagnosis_metrics({"DEPR": 4, "ANGS": 4, "ADHS": 1, "other": 99}))
    assert t.top_diagnoses(none, 3) == "no diagnosis"


def test_top_diagnoses_hidden_group() -> None:
    mc = make_mc(diagnosis_metrics({"DEPR": 5, "ANGS": 5, "ADHS": 5, "other": 5}, n=9))
    assert t.top_diagnoses(mc, 3) == DASH


def test_diagnosis_codes_sorted_by_count_other_last() -> None:
    mc = make_mc(diagnosis_metrics({"DEPR": 2, "ANGS": 32, "ADHS": 21, "other": 99}))
    assert t.diagnosis_codes_sorted(mc) == ["ANGS", "ADHS", "DEPR", "other"]
    # Below 5 the order is that of the questionnaire, not that of the exact counts.
    few = make_mc(diagnosis_metrics({"DEPR": 0, "ANGS": 1, "ADHS": 4, "other": 9}))
    assert t.diagnosis_codes_sorted(few) == ["DEPR", "ANGS", "ADHS", "other"]


def test_top_categories_objects_and_mappings() -> None:
    mc = make_mc({})
    cats = [
        SimpleNamespace(key="x", label="Alpha", mentions=37),
        {"key": "stress", "mentions": 30},  # the label comes from labels.yaml
        SimpleNamespace(label="Gamma", mentions=5),
        SimpleNamespace(label="Delta", mentions=4),
    ]
    assert t.top_categories(mc, cats, 3) == (
        "Alpha (37 mentions), Stress (30) as well as Gamma (5)"
    )
    assert t.top_categories(mc, cats, 2) == "Alpha (37 mentions) as well as Stress (30)"
    assert t.top_categories(mc, [cats[3]], 3) == "no category"
    assert t.top_categories(mc, [], 3) == "no category"


def test_top_categories_reads_the_mentions_text_of_the_context() -> None:
    # The render context passes the mentions of a shown category as formatted text.
    mc = make_mc({})
    cats = [{"key": "stress", "mentions": "30"}, {"label": "Alpha", "mentions": "12"}]
    assert t.top_categories(mc, cats, 3) == "Stress (30 mentions) as well as Alpha (12)"
    small = {"label": "Beta", "mentions": "<5"}
    assert t.top_categories(mc, [*cats, small], 5) == (
        "Stress (30 mentions) as well as Alpha (12)"
    )
    assert t.top_categories(mc, [small], 3) == "no category"


def test_top_categories_sorts_by_mentions() -> None:
    mc = make_mc({})
    cats = [
        SimpleNamespace(label="Low", mentions=6),
        SimpleNamespace(label="High", mentions=60),
    ]
    assert t.top_categories(mc, cats, 3) == "High (60 mentions) as well as Low (6)"


def test_top_categories_errors() -> None:
    mc = make_mc({})
    with pytest.raises(MacroError, match="unknown"):
        t.top_categories(mc, [{"key": "unknown", "mentions": 9}], 1)
    with pytest.raises(MacroError, match="mentions"):
        t.top_categories(mc, [{"label": "x", "mentions": "9.5"}], 1)


# -- help labels ---------------------------------------------------------------------


def test_help_label() -> None:
    mc = make_mc({})
    assert t.help_label(mc, "SCHU") == "School psychology"
    assert t.help_label(mc, "SOZI") == "SSW"
    assert t.help_label(mc, "PSYO") == "Psychologist"
    with pytest.raises(MissingLabelError, match="BERA"):
        t.help_label(mc, "BERA")


def test_help_label_reads_school_attributes_and_needs_the_school() -> None:
    school = SimpleNamespace(school_psychology="SP", school_social_work="SW")
    assert t.help_label(make_mc({}, school=school), "SCHU") == "SP"
    with pytest.raises(MissingContextError, match="school"):
        t.help_label(make_mc({}, school=None), "SCHU")
    # a label without a placeholder does not need the school
    assert t.help_label(make_mc({}, school=None), "PSYO") == "Psychologist"
    with pytest.raises(MissingContextError, match="school_social_work"):
        t.help_label(make_mc({}, school={"school_psychology": "x"}), "SOZI")


def test_a_distribution_does_not_hide_in_the_sentences() -> None:
    mc = make_mc({"a.b.d": dist(A=3, B=40)})
    assert t.sentence_count(mc, "a.b.d", "A") == "That is fewer than five pupils."
    assert t.sentence_count(mc, "a.b.d", "B") == "That is 40 pupils."
