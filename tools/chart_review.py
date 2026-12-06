"""Render the review sheet of the eight report figures and the chart palette (R27).

    uv run python tools/chart_review.py <output.pdf> [--responses <file.csv>]

The sheet is for Johannes's approval of the chart style. It computes the metrics of a
synthetic fixture with the normal pipeline (default: the 600-response file of
questionnaire 2026.2), draws the eight figures of the report with the chart helpers of
``spot_report.present.charts`` and adds a table of every chart colour: hex value,
contrast against white (WCAG 2.x), contrast against the neighbouring series colour and
greyscale luminance, with pairs that are hard to tell apart in greyscale flagged.

Page 1 shows all eight figures as small multiples; the following pages show them at
print size; the last page is the palette table. Labels are English placeholders,
reference lines use clearly labelled placeholder values (no real reference values), and
figure 8 uses invented placeholder topics (there is no wishes file in the repository).
"""

from __future__ import annotations

import argparse
import html
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from weasyprint import HTML

from spot_report.features import compute_features
from spot_report.ingest.readers import read_responses
from spot_report.metrics.compute import compute_metrics
from spot_report.metrics.types import (
    Distribution,
    MetricSet,
    Proportion,
    Summary,
)
from spot_report.present.charts import (
    BarItem,
    BarSeries,
    Bracket,
    BubbleRow,
    ChartConfig,
    ColumnGroup,
    DotPanel,
    DotRow,
    DumbbellRow,
    Reference,
    Segment,
    StackedRow,
    bubble_rows,
    default_config,
    dot_panels,
    dumbbell,
    grouped_bars,
    horizontal_bars,
    stacked_bars_100,
    svg_data_uri,
)
from spot_report.present.design import TEMPLATES_DIR, load_design, render_token_css
from spot_report.questionnaire import load_spec

REPOSITORY = Path(__file__).resolve().parents[1]
DEFAULT_RESPONSES = REPOSITORY / "tests" / "fixtures" / "synthetic_2026_2_600.csv"
SPEC_VERSION = "2026.2"

#: Two luminances closer than this ratio are hard to tell apart in greyscale print.
GREYSCALE_MIN_RATIO = 1.5
#: WCAG 1.4.11 asks 3:1 for graphical objects against the background.
WHITE_MIN_RATIO = 3.0

LEVELS = ("gym1", "gym2", "gym3", "gym4")
SOURCES = (
    "fami",
    "freu",
    "schu",
    "sozi",
    "lehr",
    "psyo",
    "psya",
    "haus",
    "bera",
    "niem",
)


# --------------------------------------------------------------------------------------
# Colour maths
# --------------------------------------------------------------------------------------


def _channels(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def relative_luminance(color: str) -> float:
    """WCAG 2.x relative luminance (0 black, 1 white) of ``#RRGGBB``."""

    def linear(value: int) -> float:
        scaled = value / 255
        return (
            scaled / 12.92 if scaled <= 0.04045 else ((scaled + 0.055) / 1.055) ** 2.4
        )

    red, green, blue = (linear(v) for v in _channels(color))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    """WCAG 2.x contrast ratio (1 to 21) of two colours."""
    lighter, darker = sorted(
        (relative_luminance(first), relative_luminance(second)), reverse=True
    )
    return (lighter + 0.05) / (darker + 0.05)


def grey_hex(color: str) -> str:
    """The colour as it prints in greyscale (luma of the sRGB values, Rec. 709)."""
    red, green, blue = _channels(color)
    level = round(0.2126 * red + 0.7152 * green + 0.0722 * blue)
    return f"#{level:02X}{level:02X}{level:02X}"


# --------------------------------------------------------------------------------------
# Metric access (checked types; ids are the stored contract)
# --------------------------------------------------------------------------------------


def _get[M](metrics: MetricSet, metric_id: str, kind: type[M]) -> M:
    metric = metrics[metric_id]
    if not isinstance(metric, kind):
        raise TypeError(f"{metric_id} is not a {kind.__name__}")
    return metric


def _proportion(metrics: MetricSet, metric_id: str) -> Proportion:
    return _get(metrics, metric_id, Proportion)


def _summary(metrics: MetricSet, metric_id: str) -> Summary:
    return _get(metrics, metric_id, Summary)


def _distribution(metrics: MetricSet, metric_id: str) -> Distribution:
    return _get(metrics, metric_id, Distribution)


def _join(base: str, suffix: str | None) -> str:
    return base if suffix is None else f"{base}.{suffix}"


# --------------------------------------------------------------------------------------
# The eight figures
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ReviewFigure:
    """One figure of the sheet: its number, chart type, metrics and SVG."""

    number: int
    kind: str
    source: str
    svg: str


def figure_1(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    suffixes = [*LEVELS, None]  # the last category is all levels
    categories = [f"Level {i}" for i in range(1, 5)] + ["All levels"]

    def values(base: str, gender: str) -> list[Proportion]:
        return [
            _proportion(metrics, _join(base, f"{s}_{gender}" if s else gender))
            for s in suffixes
        ]

    burdened = "symptoms.combined.burdened"
    undiagnosed = "symptoms.groups.burdened_not_diagnosed"
    series = [
        BarSeries(
            "Girls: elevated burden, all",
            "female_light",
            values(burdened, "w"),
            "Girls: of these without a diagnosis",
            "female_dark",
            values(undiagnosed, "w"),
        ),
        BarSeries(
            "Boys: elevated burden, all",
            "male_light",
            values(burdened, "m"),
            "Boys: of these without a diagnosis",
            "male_dark",
            values(undiagnosed, "m"),
        ),
    ]
    return ReviewFigure(
        1,
        "grouped bars, outer and inner bar",
        f"{burdened} and {undiagnosed}, .gymN_w .gymN_m .w .m",
        grouped_bars(categories, series, config=config),
    )


def figure_2(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    order = ("HNEIN", "HNOAN", "HJA")
    groups = (
        ("nonburdened", "Without elevated burden"),
        ("burdened_diagnosed", "Elevated burden, diagnosis given"),
        ("burdened_not_diagnosed", "Elevated burden, no diagnosis"),
    )
    rows = [
        StackedRow.from_distribution(
            label, _distribution(metrics, f"help.need.distribution.{key}"), order
        )
        for key, label in groups
    ]
    segments = [
        Segment("No help sought", "help_no"),
        Segment("No answer", "help_noans"),
        Segment("Help sought", "help_yes"),
    ]
    return ReviewFigure(
        2,
        "stacked 100 % bars",
        "help.need.distribution.{nonburdened, burdened_diagnosed, "
        "burdened_not_diagnosed}",
        stacked_bars_100(rows, segments, config=config),
    )


def figure_3(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    def row(label: str, color: str, group: str) -> BubbleRow:
        return BubbleRow(
            label,
            color,
            [_proportion(metrics, f"help.source.{code}.{group}") for code in SOURCES],
        )

    rows = [
        row("Without elevated burden", "nonburdened", "seekers_nonburdened"),
        row("With elevated burden", "burdened", "seekers_burdened"),
    ]
    columns = [code.upper() for code in SOURCES]
    groups = [
        ColumnGroup("Placeholder span 1", 0, 1),
        ColumnGroup("Placeholder span 2", 2, 4),
        ColumnGroup("Placeholder span 3", 5, 8),
        ColumnGroup("Last", 9, 9),
    ]
    return ReviewFigure(
        3,
        "bubble rows",
        "help.source.<code>.{seekers_nonburdened, seekers_burdened}, ten codes",
        bubble_rows(columns, rows, groups=groups, config=config),
    )


def figure_4(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    rows = [
        DumbbellRow(
            f"Item {i}",
            _summary(metrics, f"stigma.stig.item{i}.nonburdened"),
            _summary(metrics, f"stigma.stig.item{i}.burdened"),
        )
        for i in range(1, 6)
    ]
    return ReviewFigure(
        4,
        "dumbbell of means",
        "stigma.stig.item1..5.{nonburdened, burdened}",
        dumbbell(
            rows,
            series=(
                ("Without elevated burden", "nonburdened"),
                ("With elevated burden", "burdened"),
            ),
            lo=1,
            hi=10,
            axis_label="Mean on the scale from 1 to 10",
            config=config,
        ),
    )


def figure_5(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    order = ("FE20", ("FE06", "FE11"), ("FE01", "FE03"))
    bracket = Bracket("Absent", 3)
    rows = []
    for key, label in (
        ("nonburdened", "Without elevated burden"),
        ("burdened", "With elevated burden"),
    ):
        days = _distribution(metrics, f"absences.days.distribution.{key}")
        reported = _proportion(metrics, f"absences.absence.reported.{key}")
        by_code = dict(zip(days.categories, days.counts, strict=True))
        buckets = [
            sum(by_code[c] for c in ((part,) if isinstance(part, str) else part))
            for part in order
        ]
        counts = (*buckets, reported.n - reported.k)
        rows.append(StackedRow(label, counts, reported.n, bracket))
    segments = [
        Segment("More than 20 days", "absence_20"),
        Segment("6 to 20 days", "absence_6"),
        Segment("1 to 5 days", "absence_1"),
        Segment("No days", "absence_none"),
    ]
    return ReviewFigure(
        5,
        "stacked 100 % bars with bracket",
        "absences.days.distribution.{nonburdened, burdened}, "
        "absences.absence.reported.{nonburdened, burdened}",
        stacked_bars_100(rows, segments, config=config),
    )


def figure_6(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    suffixes: list[str | None] = [None, *LEVELS, "nonburdened", "burdened"]
    labels = ["All", "Level 1", "Level 2", "Level 3", "Level 4", "Without", "With"]
    rows = [
        DotRow(
            label,
            "burdened" if suffix == "burdened" else "nonburdened",
            divider_below=suffix in (None, "gym4"),
        )
        for label, suffix in zip(labels, suffixes, strict=True)
    ]
    # Placeholder reference values, not real references.
    scales = (
        ("exhaustion", "Scale A (4-24)", 4, 24, 12.0),
        ("cynicism", "Scale B (5-30)", 5, 30, 15.0),
        ("total", "Total (9-54)", 9, 54, 27.0),
    )
    panels = [
        DotPanel(
            title,
            lo,
            hi,
            [
                _summary(metrics, _join(f"burnout.sbi.{measure}", suffix))
                for suffix in suffixes
            ],
            [Reference("Placeholder", reference)],
        )
        for measure, title, lo, hi, reference in scales
    ]
    return ReviewFigure(
        6,
        "dot panels, one reference line each",
        "burnout.sbi.{exhaustion, cynicism, total}[.gymN, .nonburdened, .burdened]; "
        "reference values are placeholders",
        dot_panels(rows, panels, config=config),
    )


def figure_7(metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    suffixes: list[str | None] = [None, "w", "m", "nonburdened", "burdened"]
    labels = ["All", "Girls", "Boys", "Without elevated burden", "With elevated burden"]
    rows = [
        DotRow(
            label,
            "burdened" if suffix == "burdened" else "nonburdened",
            divider_below=suffix in (None, "m"),
        )
        for label, suffix in zip(labels, suffixes, strict=True)
    ]
    panel = DotPanel(
        None,
        0,
        40,
        [_summary(metrics, _join("resilience.res.total", s)) for s in suffixes],
        # Placeholder reference values, not real references.
        [Reference("Placeholder A", 22.0), Reference("Placeholder B", 30.0)],
    )
    return ReviewFigure(
        7,
        "dots, two reference lines",
        "resilience.res.total[.w, .m, .nonburdened, .burdened]; "
        "reference values are placeholders",
        dot_panels(
            rows, [panel], axis_label="Sum score (0 to 40 points)", config=config
        ),
    )


#: Invented placeholder topics and counts for figure 8 (the repository has no wishes
#: file).
PLACEHOLDER_WISHES = (
    ("Placeholder topic A", 44),
    ("Placeholder topic B", 31),
    ("Placeholder topic C", 22),
    ("Placeholder topic D", 17),
    ("Placeholder topic E", 9),
    ("Placeholder topic F", 4),
    ("Placeholder topic G", 0),
)


def figure_8(_metrics: MetricSet, config: ChartConfig) -> ReviewFigure:
    items = [BarItem(label, count) for label, count in PLACEHOLDER_WISHES]
    return ReviewFigure(
        8,
        "horizontal bars of counts",
        "invented placeholder topics and counts (the wishes file is not a metric)",
        horizontal_bars(items, axis_label="Number of mentions", config=config),
    )


FIGURES: tuple[Callable[[MetricSet, ChartConfig], ReviewFigure], ...] = (
    figure_1,
    figure_2,
    figure_3,
    figure_4,
    figure_5,
    figure_6,
    figure_7,
    figure_8,
)


def compute_review_metrics(responses_path: Path) -> MetricSet:
    """Metrics of a fixture with the normal pipeline (spec 2026.2, CSV export)."""
    spec = load_spec(SPEC_VERSION)
    responses = read_responses(responses_path, "csv", spec)
    return compute_metrics(responses, compute_features(responses, spec), spec)


def build_figures(metrics: MetricSet, config: ChartConfig) -> list[ReviewFigure]:
    """The eight figures in the order of the report."""
    return [build(metrics, config) for build in FIGURES]


# --------------------------------------------------------------------------------------
# Palette table
# --------------------------------------------------------------------------------------

#: What each colour is used for (English, for the review sheet only).
COLOR_ROLES: dict[str, str] = {
    "paper": "Background, gaps between segments, outline of dots",
    "nonburdened": "Without elevated burden (bubbles, dots, dumbbell)",
    "burdened": "With elevated burden (bubbles, dots, dumbbell)",
    "female_light": "Girls, outer bar (figure 1)",
    "female_dark": "Girls, inner bar (figure 1)",
    "male_light": "Boys, outer bar (figure 1)",
    "male_dark": "Boys, inner bar (figure 1)",
    "help_no": "Figure 2: no help sought",
    "help_noans": "Figure 2: no answer",
    "help_yes": "Figure 2: help sought",
    "absence_20": "Figure 5: more than 20 days",
    "absence_6": "Figure 5: 6 to 20 days",
    "absence_1": "Figure 5: 1 to 5 days",
    "absence_none": "Figure 5: no days",
    "bar": "Bars of figure 8",
    "reference_line": "Dashed reference lines (figures 6 and 7)",
    "connector": "Line between the two dots of the dumbbell (figure 4)",
    "ink": "Labels and values",
    "muted": "Secondary labels, n lines, dash marks, tick labels",
    "grid": "Grid lines",
    "divider": "Dividers between groups of rows",
    "axis": "Axis lines",
}

#: Pairs that are drawn next to each other (a mark and the mark or segment beside it).
NEIGHBOURS: tuple[tuple[str, str], ...] = (
    ("nonburdened", "burdened"),
    ("female_light", "female_dark"),
    ("male_light", "male_dark"),
    ("female_light", "male_light"),
    ("female_dark", "male_dark"),
    ("help_no", "help_noans"),
    ("help_noans", "help_yes"),
    ("absence_20", "absence_6"),
    ("absence_6", "absence_1"),
    ("absence_1", "absence_none"),
    ("connector", "nonburdened"),
)


@dataclass(frozen=True)
class PaletteRow:
    name: str
    role: str
    hex: str
    vs_white: float
    neighbour: str | None
    vs_neighbour: float | None
    grey: str
    luminance: float

    @property
    def white_flag(self) -> bool:
        return self.name != "paper" and self.vs_white < WHITE_MIN_RATIO

    @property
    def grey_flag(self) -> bool:
        # The contrast ratio of two colours is the ratio of their relative luminances.
        return self.vs_neighbour is not None and self.vs_neighbour < GREYSCALE_MIN_RATIO


def palette_rows(colors: dict[str, str]) -> list[PaletteRow]:
    """One row per colour; the neighbour is the first pair it appears in."""
    paired: dict[str, str] = {}
    for first, second in NEIGHBOURS:
        paired.setdefault(first, second)
        paired.setdefault(second, first)
    rows = []
    for name, color in colors.items():
        neighbour = paired.get(name)
        other = colors[neighbour] if neighbour else None
        rows.append(
            PaletteRow(
                name=name,
                role=COLOR_ROLES.get(name, ""),
                hex=color,
                vs_white=contrast_ratio(color, "#FFFFFF"),
                neighbour=neighbour,
                vs_neighbour=contrast_ratio(color, other) if other else None,
                grey=grey_hex(color),
                luminance=relative_luminance(color),
            )
        )
    return rows


def pair_rows(colors: dict[str, str]) -> list[tuple[str, str, float, bool]]:
    """``(first, second, ratio, hard_in_greyscale)`` for every neighbouring pair."""
    result = []
    for first, second in NEIGHBOURS:
        ratio = contrast_ratio(colors[first], colors[second])
        result.append((first, second, ratio, ratio < GREYSCALE_MIN_RATIO))
    return result


def _swatch(color: str) -> str:
    return f'<span class="sw" style="background:{color}"></span>'


def palette_html(colors: dict[str, str]) -> str:
    """The palette tables as HTML."""
    esc = html.escape
    body = []
    for row in palette_rows(colors):
        white = f"{row.vs_white:.2f}" + (" *" if row.white_flag else "")
        neighbour = (
            f"{esc(row.neighbour)}: {row.vs_neighbour:.2f}"
            if row.neighbour and row.vs_neighbour is not None
            else "&ndash;"
        )
        body.append(
            f"<tr><td>{_swatch(row.hex)}</td><td><strong>{esc(row.name)}</strong></td>"
            f"<td class=use>{esc(row.role)}</td><td class=m>{row.hex}</td>"
            f"<td class=n>{white}</td><td>{neighbour}</td>"
            f"<td class=g>{_swatch(row.grey)} <span class=m>{row.grey}</span></td>"
            f"<td class=n>{100 * row.luminance:.0f} %</td></tr>"
        )
    pairs = []
    for first, second, ratio, hard in pair_rows(colors):
        flag = "hard to tell apart in greyscale" if hard else "ok"
        pairs.append(
            f"<tr><td>{_swatch(colors[first])}{_swatch(colors[second])}</td>"
            f"<td>{esc(first)} / {esc(second)}</td><td class=n>{ratio:.2f}</td>"
            f"<td>{_swatch(grey_hex(colors[first]))}{_swatch(grey_hex(colors[second]))}</td>"
            f'<td class="{"bad" if hard else "good"}">{flag}</td></tr>'
        )
    return (
        "<h2>Palette</h2>"
        "<p>Every chart colour comes from <code>templates/design.toml</code> "
        "([chart] and "
        "[color]). Contrast ratios follow WCAG 2.x; * marks a colour below 3:1 against "
        "white (WCAG 1.4.11 for graphical objects): such colours are fills that are "
        "always labelled or bounded by their neighbour. Luminance is the relative "
        "luminance (white 100 %). The grey swatch is the colour in greyscale print.</p>"
        "<table class=pal><thead><tr><th></th><th>Colour</th><th>Use</th><th>Hex</th>"
        "<th>vs white</th><th>vs neighbour (contrast)</th><th>Greyscale</th>"
        "<th>Luminance</th></tr></thead><tbody>" + "".join(body) + "</tbody></table>"
        "<h2>Neighbouring pairs</h2>"
        f"<p>Pairs that are drawn next to each other. A pair is flagged when the "
        f"luminance ratio is below {GREYSCALE_MIN_RATIO}.</p>"
        "<table class=pal><thead><tr><th>Colours</th><th>Pair</th>"
        "<th>Contrast ratio</th>"
        "<th>In greyscale</th><th>Greyscale reading</th></tr></thead><tbody>"
        + "".join(pairs)
        + "</tbody></table>"
    )


# --------------------------------------------------------------------------------------
# The sheet
# --------------------------------------------------------------------------------------

SHEET_CSS = """
@page { size: A4; margin: 11mm 10mm 10mm; }
body { font: 8pt/1.35 var(--font-text); color: var(--color-ink); }
h1 { font: 600 13pt var(--font-heading); margin: 0 0 1mm; }
h2 { font: 600 11pt var(--font-heading); margin: 5mm 0 1.5mm; }
p { margin: 0 0 2mm; }
.lead { color: var(--color-muted); margin-bottom: 2mm; }
.cell { display: inline-block; vertical-align: top; width: 49.4%;
        margin-bottom: 1.5mm; }
.cell img, .big img { display: block; width: 100%; height: auto; }
.cell .box { border: var(--line-hair) solid var(--color-rule);
             border-radius: 2pt; padding: 1mm; }
.cell p.cap, .big p.cap { font-size: 7pt; margin: 0.5mm 0 0; }
.big { break-inside: avoid; margin-bottom: 5mm; }
.big .box { border: var(--line-hair) solid var(--color-rule);
            border-radius: 3pt; padding: 3mm; }
.big p.src { color: var(--color-muted); font-size: 7pt; margin: 1mm 0 0; }
.page { break-before: page; }
table.pal { border-collapse: collapse; width: 100%; font-size: 7.5pt; }
table.pal th { text-align: left; background: var(--color-tint); padding: 1mm 1.5mm; }
table.pal td { padding: 0.7mm 1.5mm;
               border-bottom: var(--line-hair) solid var(--color-rule);
               vertical-align: middle; }
td.n { text-align: right; }
td.n, td.m, td.g { white-space: nowrap; } td.m { font-family: var(--font-text); }
.sw { display: inline-block; width: 6mm; height: 3mm;
      border: var(--line-hair) solid var(--color-rule-strong); }
.bad { color: var(--color-ink); font-weight: 600; background: var(--color-tint); }
.good { color: var(--color-muted); }
code { font-size: 7pt; }
"""


def render_review_html(metrics: MetricSet, config: ChartConfig) -> str:
    """The complete review sheet as HTML (stylesheets linked from ``templates/``)."""
    tokens = load_design()
    figures = build_figures(metrics, config)
    esc = html.escape

    def caption(figure: ReviewFigure) -> str:
        return f"Figure {figure.number}: {esc(figure.kind)}"

    small = "".join(
        f'<div class="cell"><div class="box"><img src="{svg_data_uri(f.svg)}" '
        f'alt="{caption(f)}"></div><p class="cap">{caption(f)}</p></div>'
        for f in figures
    )
    big = "".join(
        f'<div class="big"><p class="cap"><strong>{caption(f)}</strong></p>'
        f'<div class="box"><img src="{svg_data_uri(f.svg)}" alt="{caption(f)}"></div>'
        f'<p class="src">Metrics: {esc(f.source)}</p></div>'
        for f in figures
    )
    css = render_token_css(tokens)
    return (
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        '<link rel="stylesheet" href="css/fonts.css">'
        f"<style>{css}\n{SHEET_CSS}</style></head><body>"
        "<h1>Chart review: figures 1 to 8 (synthetic fixture, placeholder labels)</h1>"
        '<p class="lead">All eight figures as small multiples; print size on the '
        "following pages; palette last. Reference lines are placeholder values; "
        "figure 8 uses invented topics. Numbers come from the synthetic "
        "600-response fixture.</p>"
        f"{small}"
        f'<div class="page"><h1>Figures at print size</h1>{big}</div>'
        f'<div class="page">{palette_html(dict(config.style.colors))}</div>'
        "</body></html>"
    )


def render_review(output: Path, responses: Path = DEFAULT_RESPONSES) -> None:
    """Render the review sheet to ``output`` (a PDF file)."""
    config = default_config()
    html_text = render_review_html(compute_review_metrics(responses), config)
    output.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_text, base_url=f"{TEMPLATES_DIR.as_uri()}/").write_pdf(output)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("output", type=Path, help="PDF file to write")
    parser.add_argument(
        "--responses",
        type=Path,
        default=DEFAULT_RESPONSES,
        help="synthetic responses CSV (questionnaire 2026.2)",
    )
    args: Any = parser.parse_args(argv)
    render_review(args.output, args.responses)
    return 0


if __name__ == "__main__":
    sys.exit(main())
