"""The eight figures of the initial report (R72-R74): metrics and labels to charts.

Most tests replace the chart helper a figure calls by a recorder and check what the
figure hands over (labels, metrics, references, scale ends). The helpers themselves,
with rules 1 and 2 of architecture section 9, are tested in ``test_chart_*.py``. A few
tests render every figure from the synthetic 600 fixture.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from spot_report.contentpack import load_labels, load_references
from spot_report.contentpack.labels import Labels
from spot_report.features import compute_features
from spot_report.ingest import read_responses
from spot_report.ingest.wishes import WishCategory, Wishes
from spot_report.metrics.compute import compute_metrics
from spot_report.metrics.types import Metric, Proportion, Summary
from spot_report.present import figures as figures_module
from spot_report.present.charts import default_config
from spot_report.present.figures import (
    FIGURE_KEYS,
    FigureError,
    FigureInputs,
    build_figures,
)
from spot_report.questionnaire import load_spec

ROOT = Path(__file__).resolve().parents[2]
DEMO_PACK = ROOT / "examples" / "content-demo"
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic_2026_2_600.csv"
SCHOOL = {"school_psychology": "Schulpsychologie", "school_social_work": "SSA"}
WISHES = Wishes(
    persons_with_text=20,
    mentions_total=26,
    categories=(
        WishCategory("demo_b", 9, ()),
        WishCategory("demo_a", 12, ()),
        WishCategory("demo_c", 5, ()),
    ),
)


@pytest.fixture(scope="module")
def spec() -> Any:  # noqa: ANN401
    return load_spec("2026.2")


@pytest.fixture(scope="module")
def metrics(spec: Any) -> dict[str, Metric]:  # noqa: ANN401
    responses = read_responses(FIXTURE, "csv", spec)
    return dict(compute_metrics(responses, compute_features(responses, spec), spec))


@pytest.fixture(scope="module")
def labels() -> Labels:
    return load_labels(DEMO_PACK)


@pytest.fixture
def inputs(metrics: dict[str, Metric], labels: Labels, spec: Any) -> FigureInputs:  # noqa: ANN401
    return FigureInputs(
        metrics=metrics,
        labels=labels,
        references=load_references(DEMO_PACK),
        spec=spec,
        config=default_config(),
        school=SCHOOL,
        wishes=WISHES,
    )


def record(monkeypatch: pytest.MonkeyPatch, helper: str) -> dict[str, Any]:
    """Replace the chart helper ``helper`` in the figures module by a recorder."""
    seen: dict[str, Any] = {}

    def recorder(*args: object, **kwargs: object) -> str:
        seen["args"] = args
        seen["kwargs"] = kwargs
        return "<svg/>"

    monkeypatch.setattr(figures_module, helper, recorder)
    return seen


def with_figures(labels: Labels, change: Callable[[dict[str, Any]], None]) -> Labels:
    """A copy of ``labels`` whose FIGURES section was changed by ``change``."""
    other = dict(labels.other)
    section = _deep_copy(other["FIGURES"])
    change(section)
    other["FIGURES"] = section
    return dataclasses.replace(labels, other=other)


def _deep_copy(node: Any) -> Any:  # noqa: ANN401
    if isinstance(node, dict):
        return {key: _deep_copy(value) for key, value in node.items()}
    if isinstance(node, list):
        return [_deep_copy(value) for value in node]
    return node


# --- all figures ----------------------------------------------------------------------


def test_every_figure_is_built_as_svg(inputs: FigureInputs) -> None:
    figures = build_figures(inputs)
    assert tuple(figures) == FIGURE_KEYS
    assert all(
        "<svg" in svg and svg.rstrip().endswith("</svg>") for svg in figures.values()
    )


def test_figures_are_deterministic(inputs: FigureInputs) -> None:
    assert build_figures(inputs) == build_figures(inputs)


def test_without_a_wishes_file_figure_8_is_left_out(inputs: FigureInputs) -> None:
    figures = build_figures(dataclasses.replace(inputs, wishes=None))
    assert "abb_wuensche" not in figures
    assert len(figures) == len(FIGURE_KEYS) - 1


def test_a_missing_figures_section_names_the_section(inputs: FigureInputs) -> None:
    other = {k: v for k, v in inputs.labels.other.items() if k != "FIGURES"}
    labels = dataclasses.replace(inputs.labels, other=other)
    with pytest.raises(FigureError, match="no section 'FIGURES'"):
        build_figures(dataclasses.replace(inputs, labels=labels))


def test_a_missing_label_names_its_key(inputs: FigureInputs) -> None:
    labels = with_figures(
        inputs.labels, lambda f: f["help_seeking"]["rows"].pop("burdened_diagnosed")
    )
    with pytest.raises(FigureError, match=r"FIGURES\.help_seeking\.rows\.burdened_d"):
        build_figures(dataclasses.replace(inputs, labels=labels))


def test_a_missing_metric_names_its_id(inputs: FigureInputs) -> None:
    metrics = dict(inputs.metrics)
    del metrics["symptoms.combined.burdened.gym2_w"]
    with pytest.raises(FigureError, match=r"symptoms\.combined\.burdened\.gym2_w"):
        figures_module.figure_burdened_by_level(
            dataclasses.replace(inputs, metrics=metrics)
        )


def test_a_metric_of_the_wrong_kind_is_an_error(inputs: FigureInputs) -> None:
    metrics = dict(inputs.metrics)
    metrics["resilience.res.total.w"] = Proportion(k=1, n=2)
    with pytest.raises(FigureError, match="is not a Summary"):
        figures_module.figure_resilience(dataclasses.replace(inputs, metrics=metrics))


# --- figure 1 -------------------------------------------------------------------------


def test_figure_1_has_levels_then_all_and_both_genders(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "grouped_bars")
    figures_module.figure_burdened_by_level(inputs)
    categories, series = seen["args"]
    levels = list(inputs.labels.levels.values())
    figure_words = inputs.labels.other["FIGURES"]["burdened_by_level"]
    assert categories == [*levels, figure_words["all_levels"]]
    girls, boys = series
    metrics = inputs.metrics
    assert girls.values[0] is metrics["symptoms.combined.burdened.gym1_w"]
    assert girls.values[-1] is metrics["symptoms.combined.burdened.w"]
    assert boys.inner_values[-1] is metrics["symptoms.groups.burdened_not_diagnosed.m"]
    assert girls.label == figure_words["series"]["w"]["label"]
    assert (girls.color, girls.inner_color) == ("female_light", "female_dark")
    assert (boys.color, boys.inner_color) == ("male_light", "male_dark")


# --- figure 2 -------------------------------------------------------------------------


def test_figure_2_rows_are_the_help_need_distributions(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "stacked_bars_100")
    figures_module.figure_help_seeking(inputs)
    rows, segments = seen["args"]
    distribution = inputs.metrics["help.need.distribution.burdened_not_diagnosed"]
    codes = list(inputs.labels.other["FIGURES"]["help_seeking"]["segments"])
    expected = dict(zip(distribution.categories, distribution.counts, strict=True))
    assert rows[2].counts == tuple(expected[code] for code in codes)
    assert rows[2].n == sum(distribution.counts)
    assert [segment.color for segment in segments] == [
        "help_no",
        "help_noans",
        "help_yes",
    ]


def test_figure_2_needs_every_answer_code(inputs: FigureInputs) -> None:
    labels = with_figures(
        inputs.labels, lambda f: f["help_seeking"]["segments"].popitem()
    )
    with pytest.raises(FigureError, match="needs 3 answer codes"):
        figures_module.figure_help_seeking(dataclasses.replace(inputs, labels=labels))


# --- figure 3 -------------------------------------------------------------------------


def test_figure_3_fills_and_wraps_school_texts(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "bubble_rows")
    figures_module.figure_help_sources(inputs)
    columns, rows = seen["args"]
    codes = list(inputs.labels.other["FIGURES"]["help_sources"]["columns"])
    assert columns[codes.index("SCHU")] == "Schulpsy-\nchologie"
    assert columns[codes.index("SOZI")] == "SSA"
    assert (
        rows[1].values[codes.index("PSYO")]
        is inputs.metrics["help.source.psyo.seekers_burdened"]
    )


def test_figure_3_groups_follow_the_help_groups(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "bubble_rows")
    figures_module.figure_help_sources(inputs)
    groups = seen["kwargs"]["groups"]
    words = inputs.labels.other["FIGURES"]["help_sources"]["column_groups"]
    assert [(g.label, g.first, g.last) for g in groups] == [
        (words["private"], 0, 1),
        (words["school"], 2, 4),
        (words["professional"], 5, 8),
        ("", 9, 9),
    ]


def test_figure_3_needs_the_school_for_its_placeholders(inputs: FigureInputs) -> None:
    with pytest.raises(FigureError, match="school configuration"):
        figures_module.figure_help_sources(dataclasses.replace(inputs, school=None))


def test_figure_3_rejects_a_column_outside_every_help_group(
    inputs: FigureInputs,
) -> None:
    labels = with_figures(
        inputs.labels,
        lambda f: f["help_sources"]["columns"].update({"XXXX": "x"}),
    )
    with pytest.raises(FigureError, match="in no help group"):
        figures_module.figure_help_sources(dataclasses.replace(inputs, labels=labels))


@pytest.mark.parametrize(
    ("label", "wrapped"),
    [
        ("Familie", "Familie"),
        ("Lehr-\nperson", "Lehr-\nperson"),
        ("Psycho-\nlogin/-loge", "Psycho-\nlogin/\n-loge"),
        ("Haus-/\nKinderarzt", "Haus-/\nKinderarzt"),
        ("Freund­innen,\nFreunde", "Freund-\ninnen,\nFreunde"),
        ("Schul­sozial­arbeit", "Schul-\nsozial-\narbeit"),
        ("Schulische Sozialarbeit", "Schulische\nSozialar-\nbeit"),
        ("Ab­c", "Abc"),
    ],
)
def test_column_labels_are_wrapped_to_ten_characters(label: str, wrapped: str) -> None:
    assert figures_module._wrap_column_label(label) == wrapped


def test_a_word_without_break_point_is_cut_with_a_hyphen() -> None:
    assert figures_module._wrap_column_label("XXXXXXXXXXXXXXX", width=6) == (
        "XXXXX-\nXXXXX-\nXXXXX"
    )


# --- figure 4 -------------------------------------------------------------------------


def test_figure_4_uses_the_scale_ends_and_shows_both_sizes(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "dumbbell")
    figures_module.figure_stigma_means(inputs)
    (rows,) = seen["args"]
    scale = inputs.spec.scale("STIG")
    assert (seen["kwargs"]["lo"], seen["kwargs"]["hi"]) == (
        scale.score_min,
        scale.score_max,
    )
    assert len(rows) == len(scale.columns)
    assert rows[-1].label.endswith("(Schulpsychologie)")
    assert rows[0].first is inputs.metrics["stigma.stig.item1.nonburdened"]
    (first, _), (second, _) = seen["kwargs"]["series"]
    burdened = inputs.metrics["stigma.stig.item1.burdened"]
    assert first.endswith(f"(n = {rows[0].first.n})")
    assert second.endswith(f"(n = {burdened.n})")


def test_figure_4_legend_hides_the_size_of_a_hidden_group(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "dumbbell")
    metrics = dict(inputs.metrics)
    small = Summary(
        n=9, n_missing=0, mean=5.0, sd=1.0, median=5.0, q1=4.0, q3=6.0, min=1.0, max=9.0
    )
    metrics["stigma.stig.item1.burdened"] = small
    figures_module.figure_stigma_means(dataclasses.replace(inputs, metrics=metrics))
    (_, _), (second, _) = seen["kwargs"]["series"]
    assert "n =" not in second


def test_figure_4_needs_one_row_label_per_item(inputs: FigureInputs) -> None:
    labels = with_figures(inputs.labels, lambda f: f["stigma_means"]["rows"].pop())
    with pytest.raises(FigureError, match="one label per item"):
        figures_module.figure_stigma_means(dataclasses.replace(inputs, labels=labels))


# --- figure 5 -------------------------------------------------------------------------


def test_figure_5_adds_up_buckets_and_respondents_without_absence(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "stacked_bars_100")
    figures_module.figure_absences(inputs)
    rows, segments = seen["args"]
    days = inputs.metrics["absences.days.distribution.burdened"]
    absent = inputs.metrics["absences.absence.reported.burdened"]
    by_code = dict(zip(days.categories, days.counts, strict=True))
    burdened = rows[1]
    assert burdened.counts == (
        by_code["FE20"],
        by_code["FE06"] + by_code["FE11"],
        by_code["FE01"] + by_code["FE03"],
        absent.n - absent.k,
    )
    assert burdened.n == sum(burdened.counts)
    assert burdened.bracket is not None
    assert burdened.bracket.segments == 3
    assert segments[-1].color == "absence_none"


def test_figure_5_needs_every_day_code_once(inputs: FigureInputs) -> None:
    labels = with_figures(
        inputs.labels, lambda f: f["absences"]["segments"][1]["codes"].pop()
    )
    with pytest.raises(FigureError, match="every category"):
        figures_module.figure_absences(dataclasses.replace(inputs, labels=labels))


# --- figures 6 and 7 ------------------------------------------------------------------


def test_figure_6_has_a_panel_per_measure_with_its_reference(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "dot_panels")
    figures_module.figure_burnout(inputs)
    rows, panels = seen["args"]
    levels = len(inputs.labels.levels)
    assert len(rows) == 1 + levels + 2
    assert [row.color for row in rows[-2:]] == ["nonburdened", "burdened"]
    scale = inputs.spec.scale("SBI")
    total = panels[2]
    assert (total.lo, total.hi) == (
        len(scale.columns) * scale.score_min,
        len(scale.columns) * scale.score_max,
    )
    exhaustion = panels[0]
    items = len(scale.subscale("EXHAUSTION").columns)
    assert (exhaustion.lo, exhaustion.hi) == (
        items * scale.score_min,
        items * scale.score_max,
    )
    assert exhaustion.values[0] is inputs.metrics["burnout.sbi.exhaustion"]
    assert exhaustion.values[-1] is inputs.metrics["burnout.sbi.exhaustion.burdened"]
    reference = inputs.references.ref["demo_study_b"]["mean"]
    assert exhaustion.references[0].value == pytest.approx(float(reference))


def test_figure_6_rejects_an_unknown_measure(inputs: FigureInputs) -> None:
    labels = with_figures(
        inputs.labels,
        lambda f: f["burnout"]["panels"][0].update({"measure": "mood"}),
    )
    with pytest.raises(FigureError, match="not an SBI measure"):
        figures_module.figure_burnout(dataclasses.replace(inputs, labels=labels))


def test_a_missing_reference_value_names_key_and_field(inputs: FigureInputs) -> None:
    labels = with_figures(
        inputs.labels,
        lambda f: f["resilience"]["references"][0].update({"field": "nothing"}),
    )
    with pytest.raises(FigureError, match=r"ref\.demo_study_c\.nothing"):
        figures_module.figure_resilience(dataclasses.replace(inputs, labels=labels))


def test_figure_7_spans_the_sum_score_range(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "dot_panels")
    figures_module.figure_resilience(inputs)
    rows, (panel,) = seen["args"]
    scale = inputs.spec.scale("RES")
    assert (panel.lo, panel.hi) == (
        len(scale.columns) * scale.score_min,
        len(scale.columns) * scale.score_max,
    )
    assert panel.title is None
    assert [row.divider_below for row in rows] == [True, False, True, False, False]
    assert panel.values[1] is inputs.metrics["resilience.res.total.w"]
    assert len(panel.references) == 2


# --- figure 8 -------------------------------------------------------------------------


def test_figure_8_sorts_categories_by_mentions(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "horizontal_bars")
    figures_module.figure_wishes(inputs)
    (items,) = seen["args"]
    categories = inputs.labels.wish_categories
    assert [(item.label, item.count) for item in items] == [
        (categories["demo_a"].label, 12),
        (categories["demo_b"].label, 9),
        (categories["demo_c"].label, 5),
    ]


def test_figure_8_orders_small_categories_as_in_the_labels(
    inputs: FigureInputs, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = record(monkeypatch, "horizontal_bars")
    counts = {"demo_b": 4, "demo_a": 1, "demo_c": 9}  # not the order of the labels
    wishes = Wishes(14, 14, tuple(WishCategory(k, n, ()) for k, n in counts.items()))
    figures_module.figure_wishes(dataclasses.replace(inputs, wishes=wishes))
    (items,) = seen["args"]
    assert [item.count for item in items] == [9, 1, 4]
    none = dataclasses.replace(
        wishes, categories=(*wishes.categories[:2], WishCategory("demo_c", 0, ()))
    )
    figures_module.figure_wishes(dataclasses.replace(inputs, wishes=none))
    assert [item.count for item in seen["args"][0]] == [1, 4]


def test_figure_8_rejects_an_unknown_category(inputs: FigureInputs) -> None:
    wishes = dataclasses.replace(
        WISHES, categories=(WishCategory("unknown", 3, ()),), mentions_total=3
    )
    with pytest.raises(FigureError, match="WISH_CATEGORIES"):
        figures_module.figure_wishes(dataclasses.replace(inputs, wishes=wishes))
