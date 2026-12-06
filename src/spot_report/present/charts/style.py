"""Chart style: colours, fonts, sizes and line widths from the design tokens.

Everything a chart looks like comes from ``templates/design.toml`` (ADR 0005 section
3.14, amended 2026-12-06): data colours and chart structure (axis, grid, dividers,
reference line) from the ``[chart]`` section, text colours from ``[color]`` (the
``report.css`` tokens), sizes and line widths from ``[size]`` and ``[line]``, and the
figure width from the page margins, so that a chart is drawn at the size it is printed
(fonts then have the size of the tokens).

Matplotlib is configured per chart with :func:`matplotlib.rc_context`
(:meth:`ChartStyle.rc_params`); ``rcParams`` are never changed globally and ``pyplot``
is not used (charts are ``matplotlib.figure.Figure`` objects, nothing is registered
globally). For a byte-identical result for identical input:

* ``svg.fonttype`` is ``path``: text becomes outlines, so the chart looks the same
  without the font on the machine and the PDF embeds no extra font;
* ``svg.hashsalt`` is a fixed string (matplotlib derives element ids from it);
* the SVG carries no date and a fixed creator
  (:func:`spot_report.present.charts.render.render_svg`).

Fonts: Inter and Jost are the files in ``templates/fonts/``. They are not registered
with matplotlib's font manager; every text gets a ``FontProperties`` that points at the
file (:meth:`ChartStyle.font`), so a font of the same name installed on the machine can
never be used instead and no global state changes.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Final, Literal

from matplotlib.font_manager import FontProperties

from spot_report.present.design import TEMPLATES_DIR, DesignTokens, load_design
from spot_report.present.formatting import DEFAULT_FORMAT, NumberFormat
from spot_report.present.privacy import PrivacyConfig

__all__ = [
    "A4_WIDTH_MM",
    "CHART_COLOR_NAMES",
    "ChartConfig",
    "ChartError",
    "ChartStyle",
    "FontRole",
    "chart_style",
    "default_config",
    "length_to_points",
]

#: Page width the figure width is derived from (architecture section 10: A4).
A4_WIDTH_MM: Final = 210.0

#: Fixed salt of matplotlib's SVG element ids; part of the byte-identical output.
SVG_HASHSALT: Final = "spot-report-charts"

#: Names the ``[chart]`` section must define (data colours of all figures).
CHART_COLOR_NAMES: Final = (
    "paper",
    "nonburdened",
    "burdened",
    "female_light",
    "female_dark",
    "male_light",
    "male_dark",
    "help_no",
    "help_noans",
    "help_yes",
    "absence_20",
    "absence_6",
    "absence_1",
    "absence_none",
    "bar",
    "axis",
    "grid",
    "divider",
    "reference_line",
    "connector",
)

#: Text colours taken from ``[color]`` (they stay those of ``report.css``): chart
#: role -> token name.
STRUCTURE_COLORS: Final = {
    "ink": "ink",  # labels, values
    "muted": "muted",  # secondary labels, "<5" and "-" marks, tick labels
}

FontRole = Literal["text", "text_italic", "text_medium", "text_semibold", "heading"]

#: Font file of each role, relative to ``templates/fonts/``.
FONT_FILES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "text": "inter/Inter-Regular.ttf",
        "text_italic": "inter/Inter-Italic.ttf",
        "text_medium": "inter/Inter-Medium.ttf",
        "text_semibold": "inter/Inter-SemiBold.ttf",
        "heading": "jost/Jost-600-Semi.ttf",
    }
)

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_LENGTH = re.compile(r"(\d+(?:\.\d+)?)(pt|mm|in)")
_POINTS_PER_INCH: Final = 72.0
_MM_PER_INCH: Final = 25.4


class ChartError(ValueError):
    """A chart input or the chart palette is invalid (messages: names and counts)."""


def length_to_points(value: str) -> float:
    """Convert a CSS length of the design (``8.5pt``, ``20mm``, ``1in``) to points."""
    match = _LENGTH.fullmatch(value.strip())
    if match is None:
        raise ChartError(f"unsupported length {value!r}; use pt, mm or in")
    number, unit = float(match.group(1)), match.group(2)
    if unit == "pt":
        return number
    if unit == "mm":
        return number / _MM_PER_INCH * _POINTS_PER_INCH
    return number * _POINTS_PER_INCH


@dataclass(frozen=True)
class ChartStyle:
    """Resolved look of the charts.

    ``colors`` maps names to ``#RRGGBB``: the names of :data:`CHART_COLOR_NAMES` and
    the text names of :data:`STRUCTURE_COLORS`. Sizes are in points, ``width_in``
    in inches. ``fonts_dir`` is where the font files are.
    """

    colors: Mapping[str, str]
    fonts_dir: Path
    width_in: float
    label_size: float  # row and category labels, axis tick labels
    value_size: float  # values at bars and dots, legend
    small_size: float  # n lines, "<5" call-outs, reference labels
    title_size: float  # panel titles (heading font)
    hair: float  # thin lines: axes, grid, outlines
    medium: float  # reference lines
    thick: float  # dumbbell connector
    svg_hashsalt: str = SVG_HASHSALT
    mark_diameter: float = 7.0  # dot marker diameter in points
    bar_height: float = 0.62  # height of a horizontal bar in row units
    segment_gap: float = 1.5  # white gap between stacked segments in points
    metadata: Mapping[str, str | None] = field(
        default_factory=lambda: MappingProxyType(
            {"Date": None, "Creator": "spot_report"}
        )
    )

    def color(self, name: str) -> str:
        """The colour called ``name``; unknown names raise :class:`ChartError`."""
        try:
            return self.colors[name]
        except KeyError:
            raise ChartError(f"unknown chart colour {name!r}") from None

    def font(self, role: FontRole, size: float) -> FontProperties:
        """Font properties that point at the bundled font file of ``role``."""
        return FontProperties(fname=str(self.fonts_dir / FONT_FILES[role]), size=size)

    def rc_params(self) -> dict[str, object]:
        """The matplotlib settings of one chart, for :func:`matplotlib.rc_context`."""
        return {
            "svg.fonttype": "path",
            "svg.hashsalt": self.svg_hashsalt,
            "figure.facecolor": self.color("paper"),
            "savefig.facecolor": self.color("paper"),
            "axes.facecolor": self.color("paper"),
            "axes.edgecolor": self.color("axis"),
            "axes.linewidth": self.hair,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.unicode_minus": False,
            "text.color": self.color("ink"),
            "xtick.color": self.color("muted"),
            "ytick.color": self.color("ink"),
            "xtick.major.width": self.hair,
            "ytick.major.width": self.hair,
            "grid.color": self.color("grid"),
            "grid.linewidth": self.hair,
            "lines.solid_capstyle": "butt",
        }


def chart_style(
    tokens: DesignTokens | None = None, *, fonts_dir: Path | None = None
) -> ChartStyle:
    """Build the chart style from the design tokens (default: ``design.toml``)."""
    tokens = load_design() if tokens is None else tokens
    colors: dict[str, str] = {}
    for name in CHART_COLOR_NAMES:
        value = tokens.chart.get(name)
        if not isinstance(value, str) or not _HEX.fullmatch(value):
            raise ChartError(f"design [chart] needs a colour {name} written as #RRGGBB")
        colors[name] = value
    for role, token in STRUCTURE_COLORS.items():
        colors[role] = tokens.color[token]

    margin_side = length_to_points(tokens.page["margin_side"])
    box_padding = length_to_points(tokens.space["md"])  # padding of figure.fig
    box_border = length_to_points(tokens.line["hair"])
    page_width = A4_WIDTH_MM / _MM_PER_INCH * _POINTS_PER_INCH
    width_pt = page_width - 2 * (margin_side + box_padding + box_border)

    return ChartStyle(
        colors=MappingProxyType(colors),
        fonts_dir=TEMPLATES_DIR / "fonts" if fonts_dir is None else fonts_dir,
        width_in=width_pt / _POINTS_PER_INCH,
        label_size=length_to_points(tokens.size["table"]),
        value_size=length_to_points(tokens.size["note"]),
        small_size=length_to_points(tokens.size["micro"]),
        title_size=length_to_points(tokens.size["small"]),
        hair=length_to_points(tokens.line["hair"]),
        medium=length_to_points(tokens.line["medium"]),
        thick=length_to_points(tokens.line["accent"]),
    )


@dataclass(frozen=True)
class ChartConfig:
    """Everything a chart helper needs besides its data.

    ``privacy`` supplies rule 1 (``group_shown``) and rule 2 (through ``chart_label``);
    ``number_format`` supplies the decimal separator and the percent sign spacing of
    every number in a label. The font family names of the tokens are not used: the
    font files are fixed (see the module docstring).
    """

    style: ChartStyle
    privacy: PrivacyConfig = field(default_factory=PrivacyConfig)
    number_format: NumberFormat = DEFAULT_FORMAT


def default_config(tokens: DesignTokens | None = None) -> ChartConfig:
    """The configuration of a normal report: design tokens, minimum group size 10."""
    return ChartConfig(style=chart_style(tokens))
