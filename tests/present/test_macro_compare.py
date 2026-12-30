"""Comparison helpers by metric id: results as R69 returns them, rule 1 added."""

from __future__ import annotations

import pytest

from spot_report.present import macro_compare as c
from spot_report.present import rules
from spot_report.present.macro_context import MacroError, MissingLabelError
from tests.present.macro_testkit import dist, make_labels, make_mc, prop, summ


def metrics() -> dict:
    return {
        "a.b.share.w": prop(34, 100),
        "a.b.share.m": prop(13, 100),
        "a.b.share_s.w": prop(10, 29),  # below 30: no comparison
        "a.b.share_s.m": prop(9, 100),
        "a.b.share_h.w": prop(2, 9),  # below 10: hidden
        "a.b.share_h.m": prop(40, 100),
        "a.b.score.w": summ(120, 5.0, 2.0),
        "a.b.score.m": summ(110, 4.0, 2.0),
        "a.b.score": summ(230, 4.5, 2.0),
        "a.b.score_s.w": summ(29, 5.0),
        "a.b.score_s.m": summ(110, 4.0),
        "a.b.score_s": summ(139, 4.5),
        "a.b.zero.w": prop(0, 40),
        "a.b.zero.m": prop(3, 40),
        "a.b.d": dist(A=19, B=1),  # k = 1 of 20
        "a.b.p": prop(2, 100),
        "a.b.q": prop(35, 100),
    }


@pytest.fixture
def mc():  # noqa: ANN201
    return make_mc(metrics())


def test_cmp_share_is_rule_a(mc) -> None:  # noqa: ANN001
    assert c.cmp_share(mc, "a.b.share.w", "a.b.share.m") == "higher"
    assert c.cmp_share(mc, "a.b.share.m", "a.b.share.w") == "lower"
    assert c.cmp_share(mc, "a.b.share.w", "a.b.share.w") == "similar"


def test_cmp_share_is_none_below_thirty(mc) -> None:  # noqa: ANN001
    assert c.cmp_share(mc, "a.b.share_s.w", "a.b.share_s.m") is None
    assert c.cmp_share(mc, "a.b.share_h.w", "a.b.share_h.m") is None


def test_cmp_mean_is_rule_b_with_sd_id_or_number(mc) -> None:  # noqa: ANN001
    assert c.cmp_mean(mc, "a.b.score.w", "a.b.score.m", "a.b.score") == "higher"
    assert c.cmp_mean(mc, "a.b.score.w", "a.b.score.m", 2.0) == "higher"
    assert c.cmp_mean(mc, "a.b.score.w", "a.b.score.m", 100.0) == "similar"
    assert c.cmp_mean(mc, "a.b.score_s.w", "a.b.score_s.m", "a.b.score_s") is None
    assert c.cmp_mean(mc, "a.b.score.w", "a.b.score.m", None) is None


def test_effect_is_rule_c(mc) -> None:  # noqa: ANN001
    # difference 1.0, SD 2.0 -> 0.5 SD: medium
    assert c.effect(mc, "a.b.score.w", "a.b.score.m", "a.b.score") == "medium"
    assert c.effect(mc, "a.b.score.w", "a.b.score.m", 2.0) == "medium"
    assert c.effect(mc, "a.b.score.w", "a.b.score.m", None) is None
    assert c.effect(mc, "a.b.score.w", "a.b.score.m", 0.0) is None


def test_effect_of_a_hidden_group_is_none() -> None:
    mc = make_mc({"a.b.x": summ(9, 5.0), "a.b.y": summ(100, 1.0)})
    assert (
        rules.effect(summ(9, 5.0), summ(100, 1.0), 2.0) == "large"
    )  # R69 has no rule 1
    assert c.effect(mc, "a.b.x", "a.b.y", 2.0) is None


def test_effect_value(mc) -> None:  # noqa: ANN001
    assert c.effect_value(mc, 0.1) == "very_small"
    assert c.effect_value(mc, -0.5) == "medium"
    assert c.effect_value(mc, 0.8) == "large"
    assert c.effect_value(mc, None) is None


def test_the_thresholds_of_the_context_are_used() -> None:
    strict = make_mc(metrics(), rules=rules.ComparisonRules(share_pp=30))
    assert c.cmp_share(strict, "a.b.share.w", "a.b.share.m") == "similar"


def test_comparison_follows_rule_one_above_thirty() -> None:
    big = make_mc(metrics(), min_group_size=120)
    assert c.cmp_share(big, "a.b.share.w", "a.b.share.m") is None
    assert c.cmp_mean(big, "a.b.score.w", "a.b.score.m", 2.0) is None


# -- rule D --------------------------------------------------------------------------


def test_share_phrase_proportion(mc) -> None:  # noqa: ANN001
    phrase = c.share_phrase(mc, "a.b.q")
    assert phrase is not None
    assert (phrase.text, phrase.verb) == ("[from_34_to_45]", "has")
    assert phrase["text"] == phrase.text  # reachable as phrase.text and phrase["text"]
    assert phrase["verb"] == "has"


def test_share_phrase_small_counts_and_zero(mc) -> None:  # noqa: ANN001
    assert c.share_phrase(mc, "a.b.p").text == "[fewer_than_5]"  # type: ignore[union-attr]
    zero = c.share_phrase(mc, "a.b.zero.w")
    assert zero is not None
    assert (zero.text, zero.verb) == ("[none]", "have")


def test_share_phrase_of_a_distribution_category(mc) -> None:  # noqa: ANN001
    assert c.share_phrase(mc, "a.b.d", "B").text == "[fewer_than_5]"  # type: ignore[union-attr]
    assert c.share_phrase(mc, "a.b.d", "A").text == "[from_75]"  # type: ignore[union-attr]
    with pytest.raises(MacroError, match=r"a\.b\.d"):
        c.share_phrase(mc, "a.b.d")
    with pytest.raises(MacroError, match=r"a\.b\.p"):
        c.share_phrase(mc, "a.b.p", "X")


def test_share_phrase_is_none_for_a_hidden_group(mc) -> None:  # noqa: ANN001
    assert c.share_phrase(mc, "a.b.share_h.w") is None


def test_share_phrase_missing_band_is_named() -> None:
    labels = make_labels(share_bands={"none": {"text": "t", "verb": "v"}})
    mc = make_mc(metrics(), labels=labels)
    with pytest.raises(MacroError, match="from_34_to_45"):
        c.share_phrase(mc, "a.b.q")


# -- gender_sentence and cmp_word -----------------------------------------------------


WORDS = {"higher": "H", "similar": "S", "lower": "L"}


def test_gender_sentence_share(mc) -> None:  # noqa: ANN001
    text = c.gender_sentence(mc, "a.b.share", "share", **WORDS)
    assert text == "H (34\u00a0% versus 13\u00a0%)."


def test_gender_sentence_mean_with_unit_and_tail(mc) -> None:  # noqa: ANN001
    text = c.gender_sentence(
        mc, "a.b.score", "mean", **WORDS, unit="points", tail={"higher": "; so"}
    )
    assert text == "H (5.0 versus 4.0 points); so."


def test_gender_sentence_tail_only_for_its_variant() -> None:
    same = make_mc({**metrics(), "a.b.score.w": summ(120, 4.0, 2.0)})
    text = c.gender_sentence(
        same, "a.b.score", "mean", **WORDS, unit="points", tail={"higher": "; so"}
    )
    assert text == "S (4.0 versus 4.0 points)."


def test_gender_sentence_is_empty_where_the_rules_give_none(mc) -> None:  # noqa: ANN001
    assert c.gender_sentence(mc, "a.b.share_s", "share", **WORDS) == ""
    assert c.gender_sentence(mc, "a.b.score_s", "mean", **WORDS, unit="p") == ""


def test_gender_sentence_names_a_small_group_value_in_words() -> None:
    small = make_mc({"a.b.g.w": prop(3, 40), "a.b.g.m": prop(20, 40)})
    assert (
        c.gender_sentence(small, "a.b.g", "share", **WORDS)
        == "L (fewer than five versus 50\u00a0%)."
    )


def test_cmp_share_sum_compares_summed_shares_of_the_whole_group() -> None:
    mc = make_mc(
        {
            "a.b.days_x": dist(D1=10, D2=6, D3=4),
            "a.b.days_y": dist(D1=10, D2=6, D3=4),
            "a.b.all_x": prop(20, 50),
            "a.b.all_y": prop(20, 200),
            "a.b.few": prop(1, 29),
        }
    )
    long = ("D2", "D3")
    # 10 of 50 (20 %) against 10 of 200 (5 %), although the distributions are equal.
    args = ("a.b.days_x", long, "a.b.all_x", "a.b.days_y", long, "a.b.all_y")
    assert c.cmp_share_sum(mc, *args) == "higher"
    assert c.cmp_share_sum(mc, *args[3:], *args[:3]) == "lower"
    assert c.cmp_share_sum(mc, *args[:3], *args[:3]) == "similar"
    # Rule A needs 30 respondents in both groups.
    few = ("a.b.days_x", ("D3",), "a.b.few")
    assert c.cmp_share_sum(mc, *few, *args[3:]) is None


def test_gender_sentence_unknown_kind_and_id(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match="kind"):
        c.gender_sentence(mc, "a.b.share", "other", **WORDS)
    with pytest.raises(MacroError, match=r"a\.b\.nope\.w"):
        c.gender_sentence(mc, "a.b.nope", "share", **WORDS)


def test_gender_sentence_needs_the_versus_word() -> None:
    labels = make_labels()
    other = {k: v for k, v in labels.other.items() if k != "COMPARISON"}
    mc = make_mc(metrics(), labels=make_labels(other=other))
    with pytest.raises(MissingLabelError, match="COMPARISON"):
        c.gender_sentence(mc, "a.b.share", "share", **WORDS)


def test_cmp_word(mc) -> None:  # noqa: ANN001
    assert c.cmp_word(mc, "effect", "very_small") == "tiny"
    assert c.cmp_word(mc, "effect", None) == ""
    with pytest.raises(MissingLabelError, match=r"COMPARISON\.words\.effect\.medium"):
        c.cmp_word(mc, "effect", "medium")
