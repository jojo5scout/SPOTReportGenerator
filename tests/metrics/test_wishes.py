"""Wishes metrics (R68): hand-made cases, spec gaps, fixtures, prototype parity."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.metrics import MetricSet, Proportion, default_registry, wishes
from spot_report.metrics.wishes import SUGGESTION_ID
from spot_report.questionnaire import QuestionnaireSpec, load_spec
from tests.parity import (
    PROTOTYPE_GENERATOR,
    assert_parity,
    expected_datasets,
    load_expected,
)

SPEC_1 = load_spec("2026.1")
SPEC_2 = load_spec("2026.2")
FIXTURE_DIR = Path(__file__).parents[1] / "fixtures"
PROTOTYPE = "synthetic_2026_2_600"
STRING = pd.StringDtype(na_value=pd.NA)


def frame(answers: list[str | None]) -> pd.DataFrame:
    """Responses holding only ``ANGE1`` (``ANGE2`` is deliberately absent)."""
    return pd.DataFrame({"ANGE1": pd.Series(answers, dtype=STRING)})


def compute_frame(responses: pd.DataFrame) -> MetricSet:
    """Wishes metrics of a frame with ANGE1 only; the metric reads no feature."""
    return wishes.compute(responses, pd.DataFrame(index=responses.index), SPEC_2)


def compute(answers: list[str | None]) -> MetricSet:
    return compute_frame(frame(answers))


def test_suggestion_is_the_yes_share_of_those_who_answered() -> None:
    # 3 yes, 2 no, 2 empty: k = 3, n = 5, n_missing = 2 (D12).
    metric = compute(["Ja", "Nein", None, "Ja", "Ja", "Nein", None])[SUGGESTION_ID]
    assert isinstance(metric, Proportion)
    assert (metric.k, metric.n, metric.n_missing) == (3, 5, 2)
    assert metric.share == pytest.approx(3 / 5)


def test_suggestion_without_yes_answers() -> None:
    metric = compute(["Nein", "Nein", "Nein"])[SUGGESTION_ID]
    assert isinstance(metric, Proportion)
    assert (metric.k, metric.n, metric.n_missing) == (0, 3, 0)
    assert metric.share == 0


def test_suggestion_with_no_answers_is_undefined() -> None:
    metric = compute([None, None])[SUGGESTION_ID]
    assert isinstance(metric, Proportion)
    assert (metric.k, metric.n, metric.n_missing) == (0, 0, 2)
    assert metric.share is None


def test_only_the_suggestion_id_exists_and_it_has_no_subgroups() -> None:
    assert list(compute(["Ja"])) == [SUGGESTION_ID]
    (definition,) = wishes.definitions(SPEC_2)
    assert definition.id == SUGGESTION_ID
    assert definition.kind == "proportion"
    assert definition.domain == "wishes"
    assert definition.items == ("ANGE1",)
    assert definition.since == "2026.2"


def test_free_text_is_never_read() -> None:
    # The answer is unchanged whether ANGE2 is absent, empty or filled.
    base = frame(["Ja", "Nein", "Ja", None])
    filled = base.assign(ANGE2=pd.Series(["x", None, None, "x"], dtype=STRING))
    empty = base.assign(ANGE2=pd.Series([None] * 4, dtype=STRING))
    results = [compute_frame(df) for df in (base, filled, empty)]
    assert results[0] == results[1] == results[2]
    assert all("ANGE2" not in d.items for d in wishes.definitions(SPEC_2))


def test_spec_2026_1_has_no_wishes_ids() -> None:
    responses = read_responses(FIXTURE_DIR / "synthetic_300.csv", "csv", SPEC_1)
    assert wishes.definitions(SPEC_1) == ()
    result = wishes.compute(responses, compute_features(responses, SPEC_1), SPEC_1)
    assert result == MetricSet()


@pytest.mark.parametrize(
    ("spec", "fixture"),
    [(SPEC_1, "synthetic_300.csv"), (SPEC_2, "synthetic_2026_2_600.csv")],
)
def test_definitions_equal_computed_ids(spec: QuestionnaireSpec, fixture: str) -> None:
    responses = read_responses(FIXTURE_DIR / fixture, "csv", spec)
    metrics = wishes.compute(responses, compute_features(responses, spec), spec)
    assert set(metrics) == {d.id for d in wishes.definitions(spec)}
    registered = {i for i in default_registry(spec) if i.startswith("wishes.")}
    assert registered == set(metrics)


def test_prototype_parity() -> None:
    assert PROTOTYPE in expected_datasets(generator=PROTOTYPE_GENERATOR)
    responses = read_responses(FIXTURE_DIR / "synthetic_2026_2_600.csv", "csv", SPEC_2)
    metrics = wishes.compute(responses, compute_features(responses, SPEC_2), SPEC_2)
    metric = metrics[SUGGESTION_ID]
    assert isinstance(metric, Proportion)
    assert_parity(PROTOTYPE, f"{SUGGESTION_ID}.k", metric.k)
    assert_parity(PROTOTYPE, f"{SUGGESTION_ID}.n", metric.n)
    assert_parity(PROTOTYPE, f"{SUGGESTION_ID}.pct", metric.share)
    assert metric.n_missing == 0
    assert set(load_expected(PROTOTYPE).under("wishes")) == {
        f"{SUGGESTION_ID}.{part}" for part in ("k", "n", "pct")
    }
