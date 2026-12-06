"""Chart style: palette from the design tokens, rc_context, byte-identical SVG."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

import matplotlib
import pytest

from spot_report.present.charts import ChartError, chart_style, default_config
from spot_report.present.charts.render import render_svg, svg_data_uri
from spot_report.present.charts.samples import SAMPLE_CHARTS, sample_chart
from spot_report.present.charts.style import (
    CHART_COLOR_NAMES,
    FONT_FILES,
    length_to_points,
)
from spot_report.present.design import load_design, parse_design

CHARTS_DIR = Path(__file__).resolve().parents[2] / "src/spot_report/present/charts"
HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def test_the_chart_section_defines_every_palette_colour() -> None:
    tokens = load_design()
    for name in CHART_COLOR_NAMES:
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", tokens.chart[name]), name
    assert set(CHART_COLOR_NAMES) <= set(tokens.chart)


def test_style_resolves_data_and_structure_colours_from_the_tokens() -> None:
    tokens = load_design()
    style = chart_style(tokens)
    for name in CHART_COLOR_NAMES:
        assert style.color(name) == tokens.chart[name]
    assert style.color("ink") == tokens.color["ink"]
    assert style.color("muted") == tokens.color["muted"]
    assert style.color("grid") == tokens.color["rule"]
    assert style.color("axis") == tokens.color["rule_strong"]


def test_unknown_colour_name_is_an_error() -> None:
    with pytest.raises(ChartError, match="unknown chart colour 'teal'"):
        chart_style().color("teal")


def test_a_missing_or_malformed_palette_colour_is_an_error() -> None:
    tokens = load_design()
    raw = {
        section: dict(getattr(tokens, section))
        for section in ("color", "font", "size", "space", "line", "radius", "page")
    }
    raw["chart"] = {name: tokens.chart[name] for name in CHART_COLOR_NAMES}
    del raw["chart"]["burdened"]
    with pytest.raises(ChartError, match="burdened"):
        chart_style(parse_design(raw))
    raw["chart"] = {name: tokens.chart[name] for name in CHART_COLOR_NAMES}
    raw["chart"]["burdened"] = "green"
    with pytest.raises(ChartError, match="burdened"):
        chart_style(parse_design(raw))


def test_figure_width_follows_the_page_margins_and_the_figure_box() -> None:
    # 210 mm - 2 * 20 mm margin - 2 * (9 pt padding + 0.75 pt border)
    style = chart_style()
    expected_pt = 210 / 25.4 * 72 - 2 * (length_to_points("20mm") + 9 + 0.75)
    assert style.width_in * 72 == pytest.approx(expected_pt)
    assert 6.2 < style.width_in < 6.7


@pytest.mark.parametrize(
    ("value", "points"),
    [("8.5pt", 8.5), ("1in", 72.0), ("25.4mm", 72.0), ("0.75pt", 0.75)],
)
def test_length_to_points(value: str, points: float) -> None:
    assert length_to_points(value) == pytest.approx(points)


def test_unsupported_lengths_are_rejected() -> None:
    with pytest.raises(ChartError):
        length_to_points("1.2em")


def test_sizes_and_line_widths_come_from_the_tokens() -> None:
    tokens = load_design()
    style = chart_style(tokens)
    assert style.label_size == length_to_points(tokens.size["table"])
    assert style.value_size == length_to_points(tokens.size["note"])
    assert style.small_size == length_to_points(tokens.size["micro"])
    assert style.hair == length_to_points(tokens.line["hair"])


def test_font_files_exist() -> None:
    style = chart_style()
    for role, relative in FONT_FILES.items():
        assert (style.fonts_dir / relative).is_file(), role


def test_rc_params_fix_hashsalt_and_text_as_paths() -> None:
    params = chart_style().rc_params()
    assert params["svg.fonttype"] == "path"
    assert params["svg.hashsalt"]


def test_rendering_does_not_change_the_global_rc_params() -> None:
    before = dict(matplotlib.rcParams)
    for kind in SAMPLE_CHARTS:
        sample_chart(kind)
    assert dict(matplotlib.rcParams) == before


@pytest.mark.parametrize("kind", sorted(SAMPLE_CHARTS))
def test_svg_has_outlined_text_no_date_and_the_bundled_fonts_only(kind: str) -> None:
    svg = sample_chart(kind)
    assert svg.startswith("<?xml")
    assert "<text" not in svg  # text is drawn as outlines
    assert "<dc:date>" not in svg
    assert "<dc:title>spot_report</dc:title>" in svg
    assert "DejaVu" not in svg  # no fallback font
    assert "Inter" in svg


@pytest.mark.parametrize("kind", sorted(SAMPLE_CHARTS))
def test_every_colour_in_the_svg_comes_from_the_tokens(kind: str) -> None:
    allowed = {color.lower() for color in load_design().colors()}
    used = {color.lower() for color in HEX.findall(sample_chart(kind))}
    assert used, kind
    assert used <= allowed, sorted(used - allowed)


def test_chart_code_has_no_colour_literals() -> None:
    for path in sorted(CHARTS_DIR.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", text.replace("# ", "")), path.name
        assert not re.search(
            r"""["'](?:white|black|red|green|blue|gray|grey)["']""", text
        )


@pytest.mark.parametrize("kind", sorted(SAMPLE_CHARTS))
def test_same_input_gives_byte_identical_svg(kind: str) -> None:
    first = sample_chart(kind).encode("utf-8")
    second = sample_chart(kind).encode("utf-8")
    assert first == second


def test_identical_svg_in_a_fresh_process() -> None:
    code = (
        "import hashlib\n"
        "from spot_report.present.charts.samples import SAMPLE_CHARTS, sample_chart\n"
        "digest = hashlib.sha256()\n"
        "for kind in sorted(SAMPLE_CHARTS):\n"
        "    digest.update(sample_chart(kind).encode('utf-8'))\n"
        "print(digest.hexdigest())\n"
    )
    local = hashlib.sha256()
    for kind in sorted(SAMPLE_CHARTS):
        local.update(sample_chart(kind).encode("utf-8"))
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == local.hexdigest()


def test_render_svg_uses_the_style_width_and_the_given_height() -> None:
    config = default_config()
    svg = render_svg(config.style, 2.0, lambda figure: figure.subplots())
    match = re.search(r'width="([\d.]+)pt" height="([\d.]+)pt"', svg)
    assert match is not None
    assert float(match.group(1)) == pytest.approx(config.style.width_in * 72, abs=0.5)
    assert float(match.group(2)) == pytest.approx(144, abs=0.5)


def test_svg_data_uri_round_trips() -> None:
    import base64

    uri = svg_data_uri("<svg/>")
    assert uri.startswith("data:image/svg+xml;base64,")
    assert base64.b64decode(uri.split(",", 1)[1]) == b"<svg/>"
