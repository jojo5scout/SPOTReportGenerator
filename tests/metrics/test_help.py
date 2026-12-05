"""Help-seeking metrics (R61): hand-made cases, spec gaps, fixtures, prototype parity.

The hand-made table (spec 2026.2) covers empty ``HELPNEED``, "prefer not to answer",
``NA`` in ``burdened``, ``DIAGQ0``, ``DQSEX`` and ``DQSTUFE``, ``NIEM`` together with
other options and with a filled "other" text, and ticks of a respondent who is not a
seeker.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import burden_group, compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import Distribution, MetricSet, Proportion, help
from spot_report.questionnaire import (
    CodeGroup,
    QuestionKind,
    QuestionnaireSpec,
    load_spec,
)
from tests.parity import assert_parity, load_expected

SPEC_1 = load_spec("2026.1")
SPEC_2 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
PROTOTYPE = "synthetic_2026_2_600"
STRING = pd.StringDtype(na_value=pd.NA)
BOOLEAN = pd.BooleanDtype()
NA = None
OTHER_TEXT = "x"  # placeholder: only whether the "other" column is filled is used

# --- the hand-made table (spec 2026.2) -----------------------------------------------
#
#  #  DQSEX DQSTUFE DIAGQ0 burdened HELPNEED HELPALL ticks       burden_group  seeker
#  0  W     Gym1    Ja     True     HJA      FAMI SCHU           b_diagnosed   T
#  1  M     Gym1    Nein   True     HJA      NIEM FREU other     b_not_diag.   T
#  2  W     Gym2    NOANS  True     HJA      other               b_not_diag.   T
#  3  M     Gym2    Nein   False    HJA      LEHR PSYO           nonburdened   T
#  4  D     Gym1    Ja     False    HJA      NIEM                nonburdened   T
#  5  W     Gym3    Ja     NA       HJA      SCHU SOZI           NA            T
#  6  W     Gym1    Nein   False    HNEIN    -                   nonburdened   F
#  7  M     Gym3    Ja     True     HNOAN    -                   b_diagnosed   F
#  8  W     -       Nein   True     HNEIN    -                   b_not_diag.   F
#  9  -     Gym2    Ja     False    -        FAMI                nonburdened   NA
# 10  M     Gym4    -      True     HJA      HAUS other          NA            T
# 11  W     Gym4    Ja     True     HNEIN    -                   b_diagnosed   F
#
# NIEM overrides FREU and "other" in row 1. Row 9 ticked a source without being a
# seeker (empty HELPNEED): it is in no seekers base.

GENDER = ["W", "M", "W", "M", "D", "W", "W", "M", "W", NA, "M", "W"]
LEVEL = ["Gym1", "Gym1", "Gym2", "Gym2", "Gym1", "Gym3"]
LEVEL += ["Gym1", "Gym3", NA, "Gym2", "Gym4", "Gym4"]
DIAGNOSIS = ["Ja", "Nein", "NOANS", "Nein", "Ja", "Ja"]
DIAGNOSIS += ["Nein", "Ja", "Nein", "Ja", NA, "Ja"]
BURDENED = [True, True, True, False, False, NA, False, True, True, False, True, True]
HELP_NEED = ["HJA", "HJA", "HJA", "HJA", "HJA", "HJA"]
HELP_NEED += ["HNEIN", "HNOAN", "HNEIN", NA, "HJA", "HNEIN"]
TICKS: list[tuple[str, ...]] = [
    ("FAMI", "SCHU"),
    ("NIEM", "FREU", "other"),
    ("other",),
    ("LEHR", "PSYO"),
    ("NIEM",),
    ("SCHU", "SOZI"),
    (),
    (),
    (),
    ("FAMI",),
    ("HAUS", "other"),
    (),
]


def _strings(values: Sequence[str | None]) -> pd.Series:
    return pd.Series(list(values), dtype=STRING)


def _yes(values: Sequence[str | None], yes: str) -> pd.Series:
    return pd.Series([NA if v is None else v == yes for v in values], dtype=BOOLEAN)


def table(
    spec: QuestionnaireSpec = SPEC_2,
    ticks: Sequence[tuple[str, ...]] = TICKS,
    help_need: Sequence[str | None] = HELP_NEED,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Responses with the columns the help domain reads, and the matching features.

    An option that is not ticked is an empty cell; ``other`` fills the "other" text
    column with a placeholder.
    """
    columns: dict[str, pd.Series] = {
        "DQSEX": _strings(GENDER),
        "DQSTUFE": _strings(LEVEL),
        "DIAGQ0": _strings(DIAGNOSIS),
        "HELPNEED": _strings(help_need),
    }
    if "HELPALL" in spec.multi_select_groups:
        for option in spec.multi_select_options("HELPALL"):
            code = option.code.removeprefix("HELPALL[").removesuffix("]")
            columns[option.code] = _strings(
                [option.selected if code in row else None for row in ticks]
            )
        columns["HELPALL[other]"] = _strings(
            [OTHER_TEXT if "other" in row else None for row in ticks]
        )
    responses = pd.DataFrame(columns)
    burdened = pd.Series(BURDENED, dtype=BOOLEAN)
    diagnosed = _yes(DIAGNOSIS, "Ja")
    features = pd.DataFrame(
        {
            "burdened": burdened,
            "diagnosis": diagnosed,
            "burden_group": burden_group(burdened, diagnosed),
            "help_sought": _yes(help_need, "HJA"),
        }
    )
    return responses, features


def compute(spec: QuestionnaireSpec = SPEC_2, **kwargs: object) -> MetricSet:
    responses, features = table(spec, **kwargs)  # type: ignore[arg-type]
    return help.compute(responses, features, spec)


def proportion(metrics: MetricSet, metric_id: str) -> tuple[int, int, int]:
    metric = metrics[metric_id]
    assert isinstance(metric, Proportion), metric_id
    return metric.k, metric.n, metric.n_missing


def distribution(metrics: MetricSet, metric_id: str) -> tuple[tuple[int, ...], int]:
    metric = metrics[metric_id]
    assert isinstance(metric, Distribution), metric_id
    assert metric.categories == ("HJA", "HNEIN", "HNOAN")
    return metric.counts, metric.n_missing


# --- HELPNEED ------------------------------------------------------------------------


def test_need_distribution_with_subgroups() -> None:
    metrics = compute()
    expected = {
        "help.need.distribution": ((7, 3, 1), 1),  # row 9 empty
        "help.need.distribution.burdened": ((4, 2, 1), 0),  # row 5 (NA) not part
        "help.need.distribution.nonburdened": ((2, 1, 0), 1),
        "help.need.distribution.diagnosed": ((3, 1, 1), 1),  # row 10 (NA) not part
        "help.need.distribution.burdened_diagnosed": ((1, 1, 1), 0),
        "help.need.distribution.burdened_not_diagnosed": ((2, 1, 0), 0),
    }
    for metric_id, values in expected.items():
        assert distribution(metrics, metric_id) == values, metric_id


def test_need_sought_with_the_crosstab_set() -> None:
    metrics = compute()
    expected = {
        "": (7, 11, 1),
        ".w": (3, 6, 0),
        ".m": (3, 4, 0),
        ".d": (1, 1, 0),
        ".gym1": (3, 4, 0),
        ".gym2": (2, 2, 1),  # row 9 empty HELPNEED
        ".gym3": (1, 2, 0),
        ".gym4": (1, 2, 0),
        ".gym1_w": (1, 2, 0),
        ".gym1_m": (1, 1, 0),
        ".gym1_d": (1, 1, 0),
        ".gym2_w": (1, 1, 0),
        ".gym2_m": (1, 1, 0),
        ".gym2_d": (0, 0, 0),  # row 9: empty DQSEX, undeterminable, not missing
        ".gym3_w": (1, 1, 0),
        ".gym3_m": (0, 1, 0),  # row 7 "prefer not to answer" stays in n
        ".gym3_d": (0, 0, 0),
        ".gym4_w": (0, 1, 0),
        ".gym4_m": (1, 1, 0),
        ".gym4_d": (0, 0, 0),
    }
    sought = {m for m in metrics if m.startswith("help.need.sought")}
    assert sought == {f"help.need.sought{s}" for s in expected}
    for suffix, values in expected.items():
        assert proportion(metrics, f"help.need.sought{suffix}") == values, suffix


def test_need_none_counts_the_no_code() -> None:
    metrics = compute()
    assert proportion(metrics, "help.need.none.burdened_diagnosed") == (1, 3, 0)
    assert proportion(metrics, "help.need.none.burdened_not_diagnosed") == (1, 3, 0)


def test_empty_help_need_is_missing_inside_the_group() -> None:
    # Row 11 (burdened_diagnosed) left HELPNEED empty.
    help_need = [*HELP_NEED[:11], NA]
    metrics = compute(help_need=help_need)
    assert proportion(metrics, "help.need.none.burdened_diagnosed") == (0, 2, 1)
    assert distribution(metrics, "help.need.distribution.burdened_diagnosed") == (
        (1, 0, 1),
        1,
    )


# --- help sources --------------------------------------------------------------------

SOURCES_SEEKERS = {
    "fami": 1,
    "freu": 0,  # row 1 ticked it together with NIEM
    "haus": 1,
    "schu": 2,
    "lehr": 1,
    "psyo": 1,
    "psya": 0,
    "bera": 0,
    "niem": 2,
    "sozi": 1,
}
SOURCES_SEEKERS_BURDENED = dict.fromkeys(SOURCES_SEEKERS, 0) | {
    "fami": 1,
    "haus": 1,
    "schu": 1,
    "niem": 1,
}
SOURCES_SEEKERS_NONBURDENED = dict.fromkeys(SOURCES_SEEKERS, 0) | {
    "lehr": 1,
    "psyo": 1,
    "niem": 1,
}


@pytest.mark.parametrize(
    ("base", "n", "expected"),
    [
        ("seekers", 7, SOURCES_SEEKERS),  # rows 0-5 and 10
        ("seekers_burdened", 4, SOURCES_SEEKERS_BURDENED),  # rows 0, 1, 2, 10
        ("seekers_nonburdened", 2, SOURCES_SEEKERS_NONBURDENED),  # rows 3, 4
    ],
)
def test_sources_of_the_seekers(base: str, n: int, expected: dict[str, int]) -> None:
    metrics = compute()
    for code, k in expected.items():
        assert proportion(metrics, f"help.source.{code}.{base}") == (k, n, 0), code


def test_named_sources() -> None:
    metrics = compute()
    # seekers_diagnosed: rows 0, 4, 5 (row 10 has an empty DIAGQ0)
    assert proportion(metrics, "help.source.niem.seekers_diagnosed") == (1, 3, 0)
    assert proportion(metrics, "help.source.schu.seekers_diagnosed") == (2, 3, 0)
    # burdened_all: rows 0, 1, 2, 7, 8, 10, 11, seekers or not
    assert proportion(metrics, "help.source.schu.burdened_all") == (1, 7, 0)


def test_there_is_no_source_id_for_other() -> None:
    metrics = compute()
    assert not [m for m in metrics if m.startswith("help.source.other.")]
    assert {m.split(".")[2] for m in metrics if m.startswith("help.source.")} == set(
        SOURCES_SEEKERS
    )


@pytest.mark.parametrize(
    ("base", "n", "expected"),
    [
        # private: row 0 (row 1's FREU and row 9 do not count); school: 0, 3, 5;
        # professional: 3, 10; other: 2, 10 (row 1's text overridden); nobody: 1, 4
        (
            "seekers",
            7,
            {"private": 1, "school": 3, "professional": 2, "other": 2, "nobody": 2},
        ),
        (
            "seekers_burdened",
            4,
            {"private": 1, "school": 1, "professional": 1, "other": 2, "nobody": 1},
        ),
        ("seekers_diagnosed", 3, {"private": 1, "school": 2, "professional": 0}),
        (
            "burdened_all",
            7,
            {"school": 1},
        ),
        ("burdened_diagnosed_all", 3, {"school": 1}),  # rows 0, 7, 11
        ("burdened_not_diagnosed_all", 3, {"school": 0}),  # rows 1, 2, 8
    ],
)
def test_source_groups(base: str, n: int, expected: dict[str, int]) -> None:
    metrics = compute()
    ids = {
        m
        for m in metrics
        if m.startswith("help.source_group.") and m.split(".")[3] == base
    }
    assert ids == {f"help.source_group.{g}.{base}" for g in expected}
    for group, k in expected.items():
        metric_id = f"help.source_group.{group}.{base}"
        assert proportion(metrics, metric_id) == (k, n, 0), group


def test_nobody_overrides_every_source_including_other() -> None:
    responses, _ = table()
    flags = help.source_flags(responses, SPEC_2)
    row = 1  # NIEM, FREU and a filled "other"
    assert flags["HELPALL[NIEM]"][row]
    assert not any(
        flag[row] for column, flag in flags.items() if column != "HELPALL[NIEM]"
    )
    groups = help.source_group_flags(responses, SPEC_2)
    assert [name for name, flag in groups.items() if flag[row]] == ["nobody"]
    assert list(groups) == ["private", "school", "professional", "other", "nobody"]


def test_whitespace_other_text_is_not_a_source() -> None:
    responses, _ = table()
    responses["HELPALL[other]"] = _strings(["  "] * len(responses))
    flags = help.source_flags(responses, SPEC_2)
    assert not flags["HELPALL[other]"].any()


# --- spec gaps -----------------------------------------------------------------------


def test_no_ids_for_spec_2026_1() -> None:
    assert help.definitions(SPEC_1) == ()
    responses = read_responses(FIXTURE_DIR / "synthetic_300.csv", "csv", SPEC_1)
    features = compute_features(responses, SPEC_1)
    assert help.compute(responses, features, SPEC_1) == MetricSet()


def _without_help_sources(spec: QuestionnaireSpec) -> QuestionnaireSpec:
    return dataclasses.replace(
        spec,
        questions=tuple(
            q for q in spec.questions if q.group != "HELPALL" and q.code != "HELPALL"
        ),
        groups=tuple(g for g in spec.groups if g.question != "HELPALL"),
    )


def test_a_spec_without_helpall_has_only_need_ids() -> None:
    spec = _without_help_sources(SPEC_2)
    ids = {d.id for d in help.definitions(spec)}
    assert ids
    assert all(i.startswith("help.need.") for i in ids)
    assert set(compute(spec)) == ids


def _without_option(spec: QuestionnaireSpec, code: str) -> QuestionnaireSpec:
    column = f"HELPALL[{code}]"
    return dataclasses.replace(
        spec,
        questions=tuple(q for q in spec.questions if q.code != column),
        groups=tuple(
            CodeGroup(g.question, g.name, tuple(c for c in g.codes if c != code))
            for g in spec.groups
        ),
    )


def test_a_named_option_missing_from_the_spec_is_an_error() -> None:
    with pytest.raises(KeyError, match="no option SCHU"):
        help.definitions(_without_option(SPEC_2, "SCHU"))


def test_a_named_group_missing_from_the_spec_is_an_error() -> None:
    spec = dataclasses.replace(
        SPEC_2,
        groups=tuple(
            g
            for g in SPEC_2.groups
            if not (g.question == "HELPALL" and g.name == "professional")
        ),
    )
    with pytest.raises(KeyError, match="no code group professional"):
        help.definitions(spec)


def test_registry_items() -> None:
    by_id = {d.id: d for d in help.definitions(SPEC_2)}
    assert by_id["help.need.distribution"].items == ("HELPNEED",)
    assert by_id["help.need.sought.gym1_w"].items == ("HELPNEED", "DQSTUFE", "DQSEX")
    schu = by_id["help.source.schu.seekers"].items
    assert schu[:3] == ("HELPALL[SCHU]", "HELPALL[NIEM]", "HELPNEED")
    other = by_id["help.source_group.other.seekers"].items
    assert other[:3] == ("HELPALL[other]", "HELPALL[NIEM]", "HELPNEED")
    assert {d.since for d in by_id.values()} == {"2026.2"}
    assert {d.domain for d in by_id.values()} == {"help"}
    assert len(by_id) == 77
    # Every item is a column of the spec.
    known = set(SPEC_2.known_columns)
    assert all(set(d.items) <= known for d in by_id.values())
    assert SPEC_2.question("HELPALL[other]").kind is QuestionKind.FREE_TEXT


# --- the synthetic fixtures ----------------------------------------------------------


def _fixture(name: str, spec: QuestionnaireSpec) -> tuple[pd.DataFrame, MetricSet]:
    responses = read_responses(FIXTURE_DIR / name, "csv", spec)
    features = compute_features(responses, spec)
    return responses, help.compute(responses, features, spec)


@pytest.mark.parametrize(
    ("spec", "fixture"),
    [
        (SPEC_1, "synthetic_300.csv"),
        (SPEC_2, "synthetic_2026_2_600.csv"),
        (SPEC_2, "synthetic_2026_2_small.csv"),
    ],
)
def test_definitions_equal_computed_ids(spec: QuestionnaireSpec, fixture: str) -> None:
    _, metrics = _fixture(fixture, spec)
    definitions = help.definitions(spec)
    assert len({d.id for d in definitions}) == len(definitions)
    assert set(metrics) == {d.id for d in definitions}
    for definition in definitions:
        assert metrics[definition.id].kind == definition.kind


def test_small_school_other_counts_the_filled_column() -> None:
    responses, metrics = _fixture("synthetic_2026_2_small.csv", SPEC_2)
    filled = responses["HELPALL[other]"].fillna("").str.strip().ne("")
    seekers = responses["HELPNEED"].eq("HJA").fillna(False)
    nobody = responses["HELPALL[NIEM]"].eq("Y").fillna(False)
    expected = int((filled & seekers & ~nobody).sum())
    assert expected == 1  # the fixture has exactly one filled HELPALL[other]
    assert proportion(metrics, "help.source_group.other.seekers")[0] == expected


# --- prototype baseline (R58) --------------------------------------------------------

#: Ids of the prototype file that are compared, and the ids without a prototype key:
#: the prototype leaves out the "diverse" cells, "diagnosed" for the HELPNEED answers,
#: "no" among burdened with diagnosis and the school group of the two burden groups.
NOT_IN_PROTOTYPE = {
    "help.need.distribution.diagnosed",
    "help.need.none.burdened_diagnosed",
    "help.need.sought.d",
    "help.need.sought.gym1_d",
    "help.need.sought.gym2_d",
    "help.need.sought.gym3_d",
    "help.need.sought.gym4_d",
    "help.source_group.school.burdened_diagnosed_all",
    "help.source_group.school.burdened_not_diagnosed_all",
}


def _prototype_values(metric_id: str, metric: object) -> dict[str, float | int | None]:
    if isinstance(metric, Proportion):
        return {
            f"{metric_id}.k": metric.k,
            f"{metric_id}.n": metric.n,
            f"{metric_id}.pct": metric.share,
        }
    assert isinstance(metric, Distribution)
    values: dict[str, float | int | None] = {f"{metric_id}.n": metric.n}
    shares = metric.shares or (None,) * len(metric.categories)
    for category, count, share in zip(
        metric.categories, metric.counts, shares, strict=True
    ):
        values[f"{metric_id}.count.{category}"] = count
        values[f"{metric_id}.pct.{category}"] = share
    return values


def test_prototype_parity() -> None:
    _, metrics = _fixture("synthetic_2026_2_600.csv", SPEC_2)
    expected = load_expected(PROTOTYPE)
    compared: set[str] = set()
    for metric_id, metric in metrics.items():
        for key, value in _prototype_values(metric_id, metric).items():
            if key in expected:
                assert_parity(PROTOTYPE, key, value)
                compared.add(metric_id)
    assert set(metrics) - compared == NOT_IN_PROTOTYPE
    assert len(compared) == 68
