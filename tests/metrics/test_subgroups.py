"""Subgroup suffixes (R57): membership of every suffix, named sets and counting.

The hand-made table covers every suffix with ``NA`` in ``burdened``, ``DIAGQ0``,
``burden_group``, ``HELPNEED``, ``DQSEX`` and ``DQSTUFE``. Membership is written as one
character per respondent: ``T`` member, ``F`` not a member, ``?`` undeterminable.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import burden_group, compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import (
    Distribution,
    MetricIdError,
    Proportion,
    Summary,
    subgroups,
)
from spot_report.metrics.subgroups import UnknownSubgroupError
from spot_report.questionnaire import QuestionnaireSpec, load_spec

SPEC_1 = load_spec("2026.1")
SPEC_2 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
STRING = pd.StringDtype(na_value=pd.NA)
BOOLEAN = pd.BooleanDtype()
NA = None

# --- the hand-made table (spec 2026.2) -----------------------------------------------
#
#  #  DQSEX DQSTUFE DIAGQ0 burdened HELPNEED DEPR ANGS
#  1  W     Gym1    Ja     True     HJA      Y    -
#  2  M     Gym1    Nein   True     HNEIN    -    Y
#  3  D     Gym2    NOANS  True     HJA      -    -
#  4  W     Gym2    Nein   False    HJA      -    -
#  5  -     Gym3    Ja     False    HNOAN    Y    Y
#  6  M     -       -      True     HJA      -    -
#  7  W     Gym4    Ja     NA       -        -    -
#  8  M     Gym4    -      False    -        -    -
#  9  D     Gym3    Nein   NA       HJA      -    -
# 10  W     Gym1    Ja     False    HJA      -    -

GENDER = ["W", "M", "D", "W", NA, "M", "W", "M", "D", "W"]
LEVEL = ["Gym1", "Gym1", "Gym2", "Gym2", "Gym3", NA, "Gym4", "Gym4", "Gym3", "Gym1"]
DIAGNOSIS = ["Ja", "Nein", "NOANS", "Nein", "Ja", NA, "Ja", NA, "Nein", "Ja"]
BURDENED = [True, True, True, False, False, True, NA, False, NA, False]
HELP_NEED = ["HJA", "HNEIN", "HJA", "HJA", "HNOAN", "HJA", NA, NA, "HJA", "HJA"]
DEPRESSION = ["Y", NA, NA, NA, "Y", NA, NA, NA, NA, NA]
ANXIETY = [NA, "Y", NA, NA, "Y", NA, NA, NA, NA, NA]

EXPECTED_2026_2: dict[str, str] = {
    "w": "TFFT?FTFFT",
    "m": "FTFF?TFTFF",
    "d": "FFTF?FFFTF",
    "gym1": "TTFFF?FFFT",
    "gym2": "FFTTF?FFFF",
    "gym3": "FFFFT?FFTF",
    "gym4": "FFFFF?TTFF",
    "gym1_w": "TFFFFFFFFT",
    "gym1_m": "FTFFF?FFFF",
    "gym1_d": "FFFFFFFFFF",
    "gym2_w": "FFFTFFFFFF",
    "gym2_m": "FFFFF?FFFF",
    "gym2_d": "FFTFFFFFFF",
    "gym3_w": "FFFF?FFFFF",
    "gym3_m": "FFFF??FFFF",
    "gym3_d": "FFFF?FFFTF",
    "gym4_w": "FFFFFFTFFF",
    "gym4_m": "FFFFF?FTFF",
    "gym4_d": "FFFFFFFFFF",
    "burdened": "TTTFFT?F?F",
    "nonburdened": "FFFTTF?T?T",
    "diagnosed": "TFFFT?T?FT",
    "not_diagnosed_no": "FTFTF?F?TF",
    "burdened_diagnosed": "TFFFF????F",
    "burdened_not_diagnosed": "FTTFF????F",
    "seekers": "TFTTFT??TT",
    "seekers_burdened": "TFTFFT?F?F",
    "seekers_nonburdened": "FFFTFF???T",
    "seekers_diagnosed": "TFFFF???FT",
    "all": "TTTTTTTTTT",
    "burdened_all": "TTTFFT?F?F",
    "burdened_diagnosed_all": "TFFFF????F",
    "burdened_not_diagnosed_all": "FTTFF????F",
    "depression_diagnosis": "TFFFTFFFFF",
    "anxiety_diagnosis": "FTFFTFFFFF",
}


def _strings(values: list[str | None]) -> pd.Series:
    return pd.Series(values, dtype=STRING)


def _yes(values: list[str | None], yes: str) -> pd.Series:
    return pd.Series([NA if v is None else v == yes for v in values], dtype=BOOLEAN)


def table(
    spec: QuestionnaireSpec,
    diagnosis: list[str | None] = DIAGNOSIS,
    help_need: list[str | None] | None = HELP_NEED,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses with the columns the subgroups read, and the matching features."""
    responses = pd.DataFrame(
        {
            "DQSEX": _strings(GENDER),
            "DQSTUFE": _strings(LEVEL),
            "DIAGQ0": _strings(diagnosis),
            "DIAGQ1[DEPR]": _strings(DEPRESSION),
            "DIAGQ1[ANGS]": _strings(ANXIETY),
        }
    )
    if help_need is not None:
        responses["HELPNEED"] = _strings(help_need)
    burdened = pd.Series(BURDENED, dtype=BOOLEAN)
    diagnosed = _yes(diagnosis, "Ja")
    features = pd.DataFrame(
        {
            "burdened": burdened,
            "diagnosis": diagnosed,
            "burden_group": burden_group(burdened, diagnosed),
            "help_sought": (
                pd.Series(NA, index=responses.index, dtype=BOOLEAN)
                if help_need is None
                else _yes(help_need, "HJA")
            ),
        }
    )
    return responses, features


def pattern(mask: pd.Series) -> str:
    return "".join("?" if pd.isna(v) else "T" if v else "F" for v in mask)


# --- membership of every suffix ------------------------------------------------------


def test_the_table_covers_every_suffix_of_spec_2026_2() -> None:
    assert set(subgroups.available_suffixes(SPEC_2)) == set(EXPECTED_2026_2)


@pytest.mark.parametrize("suffix", list(EXPECTED_2026_2))
def test_membership_2026_2(suffix: str) -> None:
    responses, features = table(SPEC_2)
    mask = subgroups.membership(responses, features, SPEC_2, suffix)
    assert mask.dtype == BOOLEAN
    assert mask.index.equals(responses.index)
    assert pattern(mask) == EXPECTED_2026_2[suffix]


@pytest.mark.parametrize("suffix", list(EXPECTED_2026_2))
def test_members_is_the_plain_mask(suffix: str) -> None:
    responses, features = table(SPEC_2)
    mask = subgroups.members(responses, features, SPEC_2, suffix)
    assert mask.dtype == bool
    assert "".join("T" if v else "F" for v in mask) == EXPECTED_2026_2[suffix].replace(
        "?", "F"
    )


def test_membership_2026_1_without_help_need() -> None:
    # 2026.1: DIAGQ0 has no "prefer not to answer"; HELPNEED was not asked.
    diagnosis = ["Ja", "Nein", "Nein", "Nein", "Ja", NA, "Ja", NA, "Nein", "Ja"]
    responses, features = table(SPEC_1, diagnosis=diagnosis, help_need=None)
    expected = {
        suffix: value
        for suffix, value in EXPECTED_2026_2.items()
        if not suffix.startswith("seekers")
    }
    expected["not_diagnosed_no"] = "FTTTF?F?TF"
    assert set(subgroups.available_suffixes(SPEC_1)) == set(expected)
    for suffix, value in expected.items():
        mask = subgroups.membership(responses, features, SPEC_1, suffix)
        assert pattern(mask) == value, suffix


def test_prefer_not_to_answer_is_neither_diagnosed_nor_no() -> None:
    responses, features = table(SPEC_2)
    third = 2  # NOANS
    assert not subgroups.members(responses, features, SPEC_2, "diagnosed")[third]
    assert not subgroups.members(responses, features, SPEC_2, "not_diagnosed_no")[third]
    assert subgroups.members(responses, features, SPEC_2, "burdened_not_diagnosed")[
        third
    ]


def test_membership_keeps_a_non_default_index() -> None:
    responses, features = table(SPEC_2)
    responses.index = features.index = pd.RangeIndex(100, 110)
    mask = subgroups.membership(responses, features, SPEC_2, "gym1_w")
    assert list(mask.index) == list(range(100, 110))
    assert pattern(mask) == EXPECTED_2026_2["gym1_w"]


# --- availability and named sets --------------------------------------------------


def test_canonical_order() -> None:
    assert subgroups.available_suffixes(SPEC_2) == (
        "m", "w", "d",
        "gym1", "gym2", "gym3", "gym4",
        "gym1_m", "gym1_w", "gym1_d", "gym2_m", "gym2_w", "gym2_d",
        "gym3_m", "gym3_w", "gym3_d", "gym4_m", "gym4_w", "gym4_d",
        "burdened", "nonburdened",
        "diagnosed", "not_diagnosed_no",
        "burdened_diagnosed", "burdened_not_diagnosed",
        "seekers", "seekers_burdened", "seekers_nonburdened", "seekers_diagnosed",
        "all", "burdened_all", "burdened_diagnosed_all", "burdened_not_diagnosed_all",
        "depression_diagnosis", "anxiety_diagnosis",
    )  # fmt: skip


@pytest.mark.parametrize("spec", [SPEC_1, SPEC_2], ids=["2026.1", "2026.2"])
def test_named_sets(spec: QuestionnaireSpec) -> None:
    assert subgroups.gender_suffixes(spec) == ("m", "w", "d")
    assert subgroups.level_suffixes(spec) == ("gym1", "gym2", "gym3", "gym4")
    assert subgroups.level_gender_suffixes(spec)[:4] == (
        "gym1_m",
        "gym1_w",
        "gym1_d",
        "gym2_m",
    )
    assert len(subgroups.level_gender_suffixes(spec)) == 12
    assert subgroups.crosstab_suffixes(spec) == (
        *subgroups.gender_suffixes(spec),
        *subgroups.level_suffixes(spec),
        *subgroups.level_gender_suffixes(spec),
    )
    assert subgroups.burden_suffixes(spec) == ("burdened", "nonburdened")
    assert subgroups.diagnosis_suffixes(spec) == ("diagnosed", "not_diagnosed_no")
    assert subgroups.burden_group_suffixes(spec) == (
        "burdened_diagnosed",
        "burdened_not_diagnosed",
    )
    assert subgroups.whole_group_suffixes(spec) == (
        "all",
        "burdened_all",
        "burdened_diagnosed_all",
        "burdened_not_diagnosed_all",
    )
    assert subgroups.diagnosis_option_suffixes(spec) == (
        "depression_diagnosis",
        "anxiety_diagnosis",
    )
    # Every named suffix is available.
    for suffix in subgroups.crosstab_suffixes(spec):
        assert subgroups.is_available(spec, suffix)


def test_seekers_need_help_need() -> None:
    assert subgroups.seeker_suffixes(SPEC_2) == (
        "seekers",
        "seekers_burdened",
        "seekers_nonburdened",
        "seekers_diagnosed",
    )
    assert subgroups.seeker_suffixes(SPEC_1) == ()
    assert not subgroups.is_available(SPEC_1, "seekers")
    responses, features = table(SPEC_1, help_need=None)
    with pytest.raises(UnknownSubgroupError, match="seekers"):
        subgroups.membership(responses, features, SPEC_1, "seekers")
    with pytest.raises(UnknownSubgroupError):
        subgroups.subgroup_items(SPEC_1, "seekers_burdened")


def test_gender_restriction_keeps_spec_order() -> None:
    assert subgroups.gender_suffixes(SPEC_2, ["W", "M"]) == ("m", "w")
    assert subgroups.level_gender_suffixes(SPEC_2, ["W", "M"]) == (
        "gym1_m", "gym1_w", "gym2_m", "gym2_w",
        "gym3_m", "gym3_w", "gym4_m", "gym4_w",
    )  # fmt: skip
    assert subgroups.crosstab_suffixes(SPEC_2, ["W"]) == (
        "w", "gym1", "gym2", "gym3", "gym4", "gym1_w", "gym2_w", "gym3_w", "gym4_w",
    )  # fmt: skip
    with pytest.raises(UnknownSubgroupError, match="X"):
        subgroups.gender_suffixes(SPEC_2, ["W", "X"])


def test_unknown_suffix() -> None:
    responses, features = table(SPEC_2)
    assert not subgroups.is_available(SPEC_2, "gym5")
    with pytest.raises(UnknownSubgroupError, match="gym5"):
        subgroups.membership(responses, features, SPEC_2, "gym5")
    with pytest.raises(KeyError):  # UnknownSubgroupError is a KeyError
        subgroups.subgroup_items(SPEC_2, "W")


def _without(spec: QuestionnaireSpec, *codes: str) -> QuestionnaireSpec:
    """``spec`` without some single-choice questions."""
    return dataclasses.replace(
        spec, questions=tuple(q for q in spec.questions if q.code not in codes)
    )


def test_spec_without_gender_or_level_offers_no_such_suffix() -> None:
    no_gender = _without(SPEC_2, "DQSEX")
    assert subgroups.gender_suffixes(no_gender) == ()
    assert subgroups.level_gender_suffixes(no_gender) == ()
    assert subgroups.crosstab_suffixes(no_gender) == ("gym1", "gym2", "gym3", "gym4")
    no_level = _without(SPEC_2, "DQSTUFE")
    assert subgroups.crosstab_suffixes(no_level) == ("m", "w", "d")


def test_spec_without_diagnosis_question() -> None:
    spec = _without(SPEC_2, "DIAGQ0")
    for suffix in (
        "diagnosed",
        "not_diagnosed_no",
        "burdened_diagnosed",
        "burdened_not_diagnosed",
        "seekers_diagnosed",
        "burdened_diagnosed_all",
        "burdened_not_diagnosed_all",
    ):
        assert not subgroups.is_available(spec, suffix)
    assert subgroups.is_available(spec, "seekers_burdened")
    assert subgroups.is_available(spec, "burdened_all")


def test_subgroup_items() -> None:
    symptoms = (*SPEC_2.scale("PHQ9").columns, *SPEC_2.scale("GAD7").columns)
    assert subgroups.subgroup_items(SPEC_2, "w") == ("DQSEX",)
    assert subgroups.subgroup_items(SPEC_2, "gym2") == ("DQSTUFE",)
    assert subgroups.subgroup_items(SPEC_2, "gym2_d") == ("DQSTUFE", "DQSEX")
    assert subgroups.subgroup_items(SPEC_2, "burdened") == symptoms
    assert subgroups.subgroup_items(SPEC_2, "diagnosed") == ("DIAGQ0",)
    assert subgroups.subgroup_items(SPEC_2, "burdened_not_diagnosed_all") == (
        *symptoms,
        "DIAGQ0",
    )
    assert subgroups.subgroup_items(SPEC_2, "seekers") == ("HELPNEED",)
    assert subgroups.subgroup_items(SPEC_2, "seekers_nonburdened") == (
        "HELPNEED",
        *symptoms,
    )
    assert subgroups.subgroup_items(SPEC_2, "seekers_diagnosed") == (
        "HELPNEED",
        "DIAGQ0",
    )
    assert subgroups.subgroup_items(SPEC_2, "all") == ()
    assert subgroups.subgroup_items(SPEC_2, "anxiety_diagnosis") == ("DIAGQ1[ANGS]",)
    for suffix in subgroups.available_suffixes(SPEC_2):
        for item in subgroups.subgroup_items(SPEC_2, suffix):
            SPEC_2.question(item)  # every item is a column of the spec


def test_subgroup_id() -> None:
    assert subgroups.subgroup_id("help.need.sought", "gym1_w") == (
        "help.need.sought.gym1_w"
    )
    with pytest.raises(MetricIdError):
        subgroups.subgroup_id("help.source_group.school.all", "burdened")


def test_suffixes_are_valid_id_segments() -> None:
    for spec in (SPEC_1, SPEC_2):
        for suffix in subgroups.available_suffixes(spec):
            subgroups.subgroup_id("domain.instrument.measure", suffix)


# --- counting inside a population (D12) -------------------------------------------


def test_counts_and_answered_members() -> None:
    population = pd.Series([True, True, True, False, NA], dtype=BOOLEAN)
    answered = pd.Series([True, False, True, False, False])
    assert subgroups.counts(population, answered) == (2, 1)
    assert subgroups.counts(population, answered).n_missing == 1
    assert subgroups.counts(None, answered) == (2, 3)
    assert list(subgroups.answered_members(population, answered)) == [
        True,
        False,
        True,
        False,
        False,
    ]


def test_proportion_inside_a_population() -> None:
    flags = pd.Series([True, NA, False, True, True, NA], dtype=BOOLEAN)
    population = pd.Series([True, True, True, False, NA, False], dtype=BOOLEAN)
    # Members 0-2: one True, one empty (missing), one False. Respondent 3 is outside,
    # respondent 4 undeterminable, respondent 5 outside with an empty answer.
    assert subgroups.proportion(flags, population) == Proportion(1, 2, 1)
    assert subgroups.proportion(flags) == Proportion(3, 4, 2)
    plain = pd.Series([True, True, True, False, False, False])
    assert subgroups.proportion(flags, plain) == Proportion(1, 2, 1)


def test_proportion_of_a_never_missing_flag_counts_the_whole_group() -> None:
    ticked = pd.Series([False, True, False, False])  # multi-select: empty = False
    population = pd.Series([True, True, True, False])
    assert subgroups.proportion(ticked, population) == Proportion(1, 3, 0)


def test_summary_inside_a_population() -> None:
    values = pd.Series([2, NA, 4, 10, 6], dtype=pd.Int64Dtype())
    population = pd.Series([True, True, True, False, NA], dtype=BOOLEAN)
    got = subgroups.summary(values, population)
    assert got == Summary.from_values(pd.Series([2, 4]), n_missing=1)
    assert got.mean == 3


def test_distribution_inside_a_population() -> None:
    values = pd.Series(["a", "b", NA, "a", "c"], dtype=STRING)
    population = pd.Series([True, True, True, False, True])
    assert subgroups.distribution(values, ("a", "b", "c"), population) == (
        Distribution(("a", "b", "c"), (1, 1, 1), n_missing=1)
    )
    category = pd.Series(["x", NA, "y"], dtype=pd.CategoricalDtype(["x", "y"]))
    assert subgroups.distribution(category, ("x", "y")) == Distribution(
        ("x", "y"), (1, 1), n_missing=1
    )


def test_an_empty_population_gives_empty_metrics() -> None:
    flags = pd.Series([True, NA], dtype=BOOLEAN)
    nobody = pd.Series([False, False])
    assert subgroups.proportion(flags, nobody) == Proportion(0, 0, 0)
    assert subgroups.summary(pd.Series([1, 2]), nobody).n == 0


def test_population_must_share_the_index() -> None:
    flags = pd.Series([True, False])
    with pytest.raises(ValueError, match="index"):
        subgroups.proportion(flags, pd.Series([True, True], index=[5, 6]))


# --- on the synthetic fixtures ----------------------------------------------------


@pytest.mark.parametrize(
    ("version", "fixture"),
    [("2026.1", "synthetic_300.csv"), ("2026.2", "synthetic_2026_2_600.csv")],
)
def test_fixture_partitions(version: str, fixture: str) -> None:
    spec = load_spec(version)
    responses = read_responses(FIXTURE_DIR / fixture, "csv", spec)
    features = compute_features(responses, spec)

    def size(suffix: str) -> int:
        return int(subgroups.members(responses, features, spec, suffix).sum())

    total = len(responses)
    assert size("all") == total
    assert sum(size(s) for s in subgroups.gender_suffixes(spec)) == int(
        responses["DQSEX"].notna().sum()
    )
    assert sum(size(s) for s in subgroups.level_suffixes(spec)) == int(
        responses["DQSTUFE"].notna().sum()
    )
    assert sum(size(s) for s in subgroups.level_gender_suffixes(spec)) == int(
        (responses["DQSEX"].notna() & responses["DQSTUFE"].notna()).sum()
    )
    assert size("burdened") + size("nonburdened") == int(
        features["burdened"].notna().sum()
    )
    assert size("burdened_diagnosed") + size("burdened_not_diagnosed") == size(
        "burdened"
    ) - int((features["burdened"].fillna(False) & features["diagnosis"].isna()).sum())
    for group in ("burdened", "burdened_diagnosed", "burdened_not_diagnosed"):
        assert size(f"{group}_all") == size(group)
    if subgroups.seeker_suffixes(spec):
        assert size("seekers_burdened") + size("seekers_nonburdened") <= size("seekers")
