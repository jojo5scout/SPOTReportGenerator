"""Value helpers of the report macros: rule 1 and rule 2 on every display function."""

from __future__ import annotations

import pytest

from spot_report.metrics.types import Count, Metric
from spot_report.present import macro_values as v
from spot_report.present.formatting import NumberFormat
from spot_report.present.macro_context import (
    DASH,
    MacroError,
    MetricKindError,
    UnknownMetricError,
)
from tests.present.macro_testkit import dist, make_mc, prop, respondents, summ


def metrics() -> dict[str, Metric]:
    return {
        **respondents(600),
        "m.p.big": prop(148, 600),  # 25 %
        "m.p.zero": prop(0, 600),
        "m.p.one": prop(1, 600),
        "m.p.four": prop(4, 600),
        "m.p.five": prop(5, 600),
        "m.p.five_in_1100": prop(5, 1100),  # share 0.45 % -> below 1 %
        "m.p.five_in_1000": prop(5, 1000),  # exactly 0.5 % -> 1 %
        "m.p.hidden": prop(3, 9),  # group below 10
        "m.p.ten": prop(5, 10),
        "m.d.group": dist(HJA=57, HNEIN=3, HNOAN=0),
        "m.d.small": dist(A=2, B=8),
        "m.d.hidden": dist(A=4, B=5),
        "m.s.ok": summ(576, 25.64, 6.04),
        "m.s.half": summ(576, 21.95, 6.0),
        "m.s.hidden": summ(9, 20.0),
        "m.s.one": summ(1, 3.0, None),
        "m.s.empty": summ(0, None),
    }


@pytest.fixture
def mc():  # noqa: ANN201
    return make_mc(metrics())


# -- count -------------------------------------------------------------------


def test_count_rule_two(mc) -> None:  # noqa: ANN001
    assert v.count(mc, "m.p.big") == "148"
    assert v.count(mc, "m.p.zero") == "0"
    assert v.count(mc, "m.p.one") == "<5"
    assert v.count(mc, "m.p.four") == "<5"
    assert v.count(mc, "m.p.five") == "5"


def test_the_dash_is_an_en_dash() -> None:
    assert DASH == "\u2013"


def test_count_hidden_group_is_a_dash(mc) -> None:  # noqa: ANN001
    assert v.count(mc, "m.p.hidden") == v.DASH == DASH
    assert v.count(mc, "m.d.hidden", "A") == DASH


def test_count_of_a_distribution_category(mc) -> None:  # noqa: ANN001
    assert v.count(mc, "m.d.group", "HJA") == "57"
    assert v.count(mc, "m.d.group", "HNEIN") == "<5"
    assert v.count(mc, "m.d.group", "HNOAN") == "0"


def test_count_of_a_count_metric(mc) -> None:  # noqa: ANN001
    assert v.count(mc, "demography.respondents.count") == "600"


def test_a_count_metric_below_ten_is_hidden() -> None:
    small = make_mc({"a.b.count": Count(n=7)})
    assert v.count(small, "a.b.count") == DASH


def test_category_errors_name_the_id_not_a_value(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match=r"m\.d\.group"):
        v.count(mc, "m.d.group")
    with pytest.raises(MacroError, match="no category 'X'"):
        v.count(mc, "m.d.group", "X")
    with pytest.raises(MacroError, match=r"m\.p\.big"):
        v.count(mc, "m.p.big", "A")


def test_unknown_metric_id_is_named(mc) -> None:  # noqa: ANN001
    with pytest.raises(UnknownMetricError, match=r"no\.such\.id"):
        v.count(mc, "no.such.id")
    with pytest.raises(UnknownMetricError, match=r"no\.such\.id"):
        v.mean(mc, "no.such.id")


def test_wrong_kind_is_named(mc) -> None:  # noqa: ANN001
    with pytest.raises(MetricKindError, match=r"m\.s\.ok"):
        v.count(mc, "m.s.ok")
    with pytest.raises(MetricKindError, match=r"m\.p\.big"):
        v.mean(mc, "m.p.big")


# -- pct, kp, pk, cell -------------------------------------------------------


def test_pct(mc) -> None:  # noqa: ANN001
    assert v.pct(mc, "m.p.big") == "25\u00a0%"
    assert v.pct(mc, "m.p.zero") == "0\u00a0%"
    assert v.pct(mc, "m.p.one") == "<5"
    assert v.pct(mc, "m.p.five_in_1100") == "<1\u00a0%"
    assert (
        v.pct(mc, "m.p.five_in_1000") == "1\u00a0%"
    )  # exactly half a percent rounds up
    assert v.pct(mc, "m.p.hidden") == DASH
    assert v.pct(mc, "m.d.group", "HJA") == "95\u00a0%"


def test_pct_has_no_share_for_a_count_metric(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match="no share base"):
        v.pct(mc, "demography.respondents.count")


def test_kp(mc) -> None:  # noqa: ANN001
    assert v.kp(mc, "m.p.big") == "148 (25\u00a0%)"
    assert v.kp(mc, "m.p.zero") == "0"
    assert v.kp(mc, "m.p.four") == "<5"
    assert v.kp(mc, "m.p.five_in_1100") == "5 (<1\u00a0%)"
    assert v.kp(mc, "m.p.hidden") == DASH
    assert v.kp(mc, "m.d.group", "HNOAN") == "0"


def test_pk(mc) -> None:  # noqa: ANN001
    assert v.pk(mc, "m.p.big") == "25\u00a0% (148)"
    assert v.pk(mc, "m.p.zero") == "0"
    assert v.pk(mc, "m.p.one") == "<5"
    assert v.pk(mc, "m.p.five_in_1100") == "<1\u00a0% (5)"
    assert v.pk(mc, "m.p.hidden") == DASH


def test_pk_sum_sums_before_the_rule_is_applied(mc) -> None:  # noqa: ANN001
    # 3 + 0 is 3 -> "<5"; 57 + 3 is 60 -> a number
    assert v.pk_sum(mc, "m.d.group", ["HNEIN", "HNOAN"]) == "<5"
    assert v.pk_sum(mc, "m.d.group", ["HJA", "HNEIN"]) == "100\u00a0% (60)"
    assert v.count_sum(mc, "m.d.group", ["HNEIN", "HNOAN"]) == "<5"
    assert v.count_sum(mc, "m.d.small", ["A", "B"]) == "10"  # 2 + 8


def test_sums_need_categories_once(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match="at least one"):
        v.count_sum(mc, "m.d.group", [])
    with pytest.raises(MacroError, match="twice"):
        v.count_sum(mc, "m.d.group", ["HJA", "HJA"])


def test_cell(mc) -> None:  # noqa: ANN001
    assert v.cell(mc, "m.p.big") == "25\u00a0% (n = 600)"
    assert v.cell(mc, "m.p.four") == "<5 (n = 600)"
    assert v.cell(mc, "m.p.zero") == "0\u00a0% (n = 600)"
    assert v.cell(mc, "m.p.hidden") == DASH
    assert v.cell(mc, "m.p.ten") == "50\u00a0% (n = 10)"


def test_kp_words(mc) -> None:  # noqa: ANN001
    assert v.kp_words(mc, "m.p.big") == "148 (25\u00a0%)"
    assert v.kp_words(mc, "m.p.four") == "fewer than five"
    assert v.kp_words(mc, "m.p.zero") == "nobody"
    assert v.kp_words(mc, "m.p.hidden") == DASH


def test_share_rounds_half_up(mc) -> None:  # noqa: ANN001
    half = make_mc({"a.b.p": prop(69, 200)})  # 34.5 %
    assert v.pct(half, "a.b.p") == "35\u00a0%"


def test_number_format_is_used() -> None:
    comma = make_mc(
        metrics(), number_format=NumberFormat(decimal_sep=",", percent_sep="\u00a0")
    )
    assert v.pct(comma, "m.p.big") == "25\u00a0%"
    assert v.pct(comma, "m.p.five_in_1100") == "<1\u00a0%"
    assert v.mean(comma, "m.s.ok") == "25,6"


# -- n -----------------------------------------------------------------------


def test_n_of(mc) -> None:  # noqa: ANN001
    assert v.n_of(mc, "m.p.big") == "600"
    assert v.n_of(mc, "m.d.group") == "60"
    assert v.n_of(mc, "m.s.ok") == "576"
    assert v.n_of(mc, "m.p.ten") == "10"
    assert v.n_of(mc, "m.p.hidden") == DASH  # the size of a hidden group is hidden
    assert v.n_of(mc, "demography.respondents.count") == "600"


def test_min_group_size_is_configurable() -> None:
    mc12 = make_mc({"a.b.p": prop(8, 11)}, min_group_size=12)
    assert v.count(mc12, "a.b.p") == DASH
    assert v.n_of(mc12, "a.b.p") == DASH


# -- mean, sd, median, mcell -------------------------------------------------


def test_mean_sd_median(mc) -> None:  # noqa: ANN001
    assert v.mean(mc, "m.s.ok") == "25.6"
    assert v.sd(mc, "m.s.ok") == "6.0"
    assert v.median(mc, "m.s.ok") == "25.6"
    assert v.mcell(mc, "m.s.ok") == "25.6 (n = 576)"


def test_summary_of_a_hidden_group_is_a_dash(mc) -> None:  # noqa: ANN001
    for function in (v.mean, v.sd, v.median, v.mcell):
        assert function(mc, "m.s.hidden") == DASH


def test_summary_without_values_is_a_dash() -> None:
    mc = make_mc({"a.b.one": summ(1, 3.0, None), "a.b.empty": summ(0, None)})
    for metric_id in ("a.b.one", "a.b.empty"):
        assert v.mean(mc, metric_id) == DASH
        assert v.sd(mc, metric_id) == DASH


def test_mean_rounds_half_up() -> None:
    mc = make_mc({"a.b.s": summ(50, 2.25), "a.b.t": summ(50, 2.35)})
    assert v.mean(mc, "a.b.s") == "2.3"
    assert (
        v.mean(mc, "a.b.t") == "2.4"
    )  # round() would give 2.2 and 2.4 (binary floats)


# -- free numbers, reference values, lt5 -------------------------------------


def test_num(mc) -> None:  # noqa: ANN001
    assert v.num(mc, 61.0) == "61"
    assert v.num(mc, 24.7, 1) == "24.7"
    assert v.num(mc, 2.5) == "3"  # half-up, not half-even
    assert v.num(mc, 100 * 99 / 160) == "62"


def test_num_refuses_raw_numbers(mc) -> None:  # noqa: ANN001
    with pytest.raises(v.RawValueError):
        v.num(mc, v.count_raw(mc, "m.p.big"))
    with pytest.raises(v.RawValueError):
        v.num(mc, v.sd_raw(mc, "m.s.ok"))


def test_ref_pct(mc) -> None:  # noqa: ANN001
    assert v.ref_pct(mc, "study.female") == "26\u00a0%"
    assert v.ref_pct(mc, "study.female", 1) == "25.6\u00a0%"
    assert v.ref_pct(mc, "study.male") == "13\u00a0%"


def test_ref_pct_errors(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match=r"study\.unknown"):
        v.ref_pct(mc, "study.unknown")
    with pytest.raises(MacroError, match="references"):
        v.ref_pct(make_mc({}, references=None), "study.female")


def test_lt5(mc) -> None:  # noqa: ANN001
    assert [v.lt5(mc, k) for k in (0, 1, 4, 5, 37)] == ["0", "<5", "<5", "5", "37"]
    with pytest.raises(MacroError):
        v.lt5(mc, 2.5)  # type: ignore[arg-type]


# -- raw helpers -------------------------------------------------------------


def test_raw_helpers_return_numbers_for_conditions(mc) -> None:  # noqa: ANN001
    assert v.count_raw(mc, "m.p.one") == 1
    assert v.count_raw(mc, "m.d.group", "HJA") == 57
    assert v.count_raw(mc, "m.p.hidden") == 3  # raw: not subject to the rules
    assert v.count_raw(mc, "m.p.big") >= 5
    assert v.count_sum_raw(mc, [("m.p.one", None), ("m.d.group", "HNEIN")]) == 4
    assert v.sd_raw(mc, "m.s.ok") == pytest.approx(6.04)
    assert v.sd_raw(mc, "m.s.one") is None


def test_mean_raw_is_the_shown_mean_for_conditions(mc) -> None:  # noqa: ANN001
    assert v.mean_raw(mc, "m.s.ok") == pytest.approx(25.6)
    assert v.mean_raw(mc, "m.s.half") == pytest.approx(22.0)  # half-up, not to even
    assert v.mean_raw(mc, "m.s.hidden") is None
    assert v.mean_raw(mc, "m.s.empty") is None
    with pytest.raises(v.RawValueError):
        str(v.mean_raw(mc, "m.s.ok"))
    difference = v.mean_raw(mc, "m.s.ok") - 24.7
    assert v.num(mc, abs(difference), 1) == "0.9"


def test_raw_numbers_cannot_be_printed(mc) -> None:  # noqa: ANN001
    raw = v.count_raw(mc, "m.p.one")
    for attempt in (str, lambda x: f"{x}", lambda x: "%s" % x, "{}".format):  # noqa: UP031
        with pytest.raises(v.RawValueError):
            attempt(raw)
    with pytest.raises(v.RawValueError):
        str(v.sd_raw(mc, "m.s.ok"))


def test_raw_arithmetic_stays_raw_and_shares_are_floats(mc) -> None:  # noqa: ANN001
    raw = v.count_raw(mc, "m.p.one")
    total = raw + v.count_raw(mc, "m.p.four") + 2
    assert isinstance(total, v.RawNumber)
    assert total == 7
    assert isinstance(100 * raw, v.RawNumber)
    assert isinstance(raw - 1, v.RawNumber)
    assert isinstance(100 * raw / 500, float)  # a share for a condition may be printed
    assert (100 * raw / 500) == pytest.approx(0.2)


def test_lt5_accepts_a_raw_count(mc) -> None:  # noqa: ANN001
    assert (
        v.lt5(mc, v.count_sum_raw(mc, [("m.p.one", None), ("m.p.zero", None)])) == "<5"
    )


# -- free denominators -------------------------------------------------------


def test_free_denominator_number_and_metric(mc) -> None:  # noqa: ANN001
    # 57 of the 60 who answered, but 57 of 600 respondents in all
    assert v.pct_of(mc, "m.d.group", "HJA", 600) == "10\u00a0%"
    assert v.kp_of(mc, "m.d.group", "HJA", "m.p.big") == "57 (10\u00a0%)"
    assert v.kp_sum_of(mc, "m.d.group", ["HJA", "HNEIN"], 600) == "60 (10\u00a0%)"
    assert v.pct_sum_of(mc, "m.d.group", ["HJA", "HNEIN"], "m.p.big") == "10\u00a0%"
    assert v.kp_of(mc, "m.d.group", "HNEIN", 600) == "<5"
    assert v.kp_of(mc, "m.d.group", "HNOAN", 600) == "0"


def test_free_denominator_below_ten_is_hidden(mc) -> None:  # noqa: ANN001
    assert v.pct_of(mc, "m.p.one", None, "m.p.hidden") == DASH
    assert v.kp_of(mc, "m.p.five", None, 9) == DASH


def test_free_denominator_must_not_be_smaller_than_the_count(mc) -> None:  # noqa: ANN001
    with pytest.raises(MacroError, match="exceeds"):
        v.kp_of(mc, "m.d.group", "HJA", 20)
    with pytest.raises(MacroError, match="denominator"):
        v.kp_of(mc, "m.d.group", "HJA", 1.5)  # type: ignore[arg-type]


def test_kp_not_is_the_complement(mc) -> None:  # noqa: ANN001
    assert v.kp_not(mc, "m.p.big") == "452 (75\u00a0%)"
    assert v.kp_not(mc, "m.p.hidden") == DASH
    near_all = make_mc({"a.b.p": prop(597, 600), "a.b.q": prop(600, 600)})
    assert v.kp_not(near_all, "a.b.p") == "<5"
    assert v.kp_not(near_all, "a.b.q") == "0"


def test_kp_of_all_uses_the_respondents(mc) -> None:  # noqa: ANN001
    assert v.kp_of_all(mc, "m.d.group", "HJA") == "57 (10\u00a0%)"
    assert v.kp_of_all(mc, "m.p.four") == "<5"


# -- the table state ---------------------------------------------------------


def test_shown_counts_of_one_to_four_set_the_table_state(mc) -> None:  # noqa: ANN001
    assert not mc.table.has_lt5
    v.count(mc, "m.p.big")
    v.count(mc, "m.p.zero")
    v.count(mc, "m.p.hidden")  # a hidden group shows nothing
    v.cell(mc, "m.p.five")
    assert not mc.table.has_lt5
    v.pct(mc, "m.p.four")
    assert mc.table.has_lt5
    assert mc.table.end() is True
    assert mc.table.has_lt5 is False


@pytest.mark.parametrize(
    "call",
    [
        lambda mc: v.count(mc, "m.p.one"),
        lambda mc: v.kp(mc, "m.p.one"),
        lambda mc: v.pk(mc, "m.p.one"),
        lambda mc: v.cell(mc, "m.p.one"),
        lambda mc: v.count_sum(mc, "m.d.group", ["HNEIN"]),
        lambda mc: v.kp_of(mc, "m.d.group", "HNEIN", 600),
        lambda mc: v.lt5(mc, 3),
    ],
)
def test_every_display_function_reports_a_small_count(call, mc) -> None:  # noqa: ANN001
    call(mc)
    assert mc.table.has_lt5


def test_kp_not_reports_a_small_complement() -> None:
    mc = make_mc({"a.b.p": prop(598, 600)})
    v.kp_not(mc, "a.b.p")
    assert mc.table.has_lt5


def test_word_forms_do_not_set_the_table_state() -> None:
    mc = make_mc({"a.b.k": prop(2, 80)})
    v.kp_words(mc, "a.b.k")
    assert not mc.table.has_lt5


def test_pct_words_never_shows_the_marker(mc) -> None:  # noqa: ANN001
    assert v.pct_words(mc, "m.p.big") == "25\u00a0%"
    assert v.pct_words(mc, "m.p.zero") == "0\u00a0%"
    assert v.pct_words(mc, "m.p.four") == "fewer than five"
    assert v.pct_words(mc, "m.p.five_in_1100") == "<1\u00a0%"
    assert v.pct_words(mc, "m.d.group", "HNEIN") == "fewer than five"
    assert v.pct_words(mc, "m.p.hidden") == DASH
    assert not mc.table.has_lt5  # words need no footnote


def test_counts_and_sizes_use_the_thousands_separator() -> None:
    mc = make_mc({"m.p.big": prop(12345, 24499), "m.s.big": summ(24499, 6.0)})
    assert v.count(mc, "m.p.big") == "12\u202f345"
    assert v.kp(mc, "m.p.big") == "12\u202f345 (50\u00a0%)"
    assert v.pk(mc, "m.p.big") == "50\u00a0% (12\u202f345)"
    assert v.cell(mc, "m.p.big") == "50\u00a0% (n = 24\u202f499)"
    assert v.mcell(mc, "m.s.big") == "6.0 (n = 24\u202f499)"
    assert v.n_of(mc, "m.p.big") == "24\u202f499"
    assert v.lt5(mc, 24499) == "24\u202f499"
