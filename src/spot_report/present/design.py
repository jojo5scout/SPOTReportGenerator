"""Design tokens: colours, fonts, sizes and spacing of the report.

The tokens live in ``templates/design.toml`` and are the single source for every colour
of the report (ADR 0005 section 3.14). Two consumers read them:

* the CSS: :meth:`DesignTokens.css_variables` and :func:`render_token_css` turn them
  into custom properties named ``--<section>-<name>`` (underscores become hyphens), e.g.
  ``color.tint_soft`` becomes ``--color-tint-soft``;
* the chart style (R27): :attr:`DesignTokens.color` and :attr:`DesignTokens.chart` give
  the colours as ``#RRGGBB`` strings.

This module only reads the TOML file; it formats no numbers and draws nothing.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

# Source checkout layout: <repo>/src/spot_report/present/design.py, <repo>/templates/.
TEMPLATES_DIR = Path(__file__).resolve().parents[3] / "templates"
DEFAULT_DESIGN_PATH = TEMPLATES_DIR / "design.toml"

# Sections rendered into CSS custom properties, in output order. `chart` is read by the
# chart style only.
CSS_SECTIONS = ("color", "font", "size", "space", "line", "radius", "page")

_HEX_COLOR = re.compile(r"#[0-9A-Fa-f]{6}")


class DesignError(ValueError):
    """The design file is malformed. The message names the section and key."""


def _frozen(table: Mapping[str, Any]) -> Mapping[str, Any]:
    return MappingProxyType(dict(table))


@dataclass(frozen=True)
class DesignTokens:
    """The tokens of ``design.toml`` by section.

    Each section maps a token name to its string value (a colour such as ``#395F3D`` or
    a CSS value such as ``8.5pt``). ``chart`` holds whatever the chart palette defines
    (R27) and is not rendered into CSS.
    """

    color: Mapping[str, str]
    font: Mapping[str, str]
    size: Mapping[str, str]
    space: Mapping[str, str]
    line: Mapping[str, str]
    radius: Mapping[str, str]
    page: Mapping[str, str]
    chart: Mapping[str, Any]

    def css_variables(self) -> dict[str, str]:
        """Return every CSS-rendered token as ``{"--color-ink": "#142E1A", ...}``."""
        variables: dict[str, str] = {}
        for section in CSS_SECTIONS:
            for name, value in getattr(self, section).items():
                variables[css_variable_name(section, name)] = value
        return variables

    def colors(self) -> frozenset[str]:
        """All colour literals the design defines (UPPER-case, for checks)."""
        found = {value.upper() for value in self.color.values()}
        found.update(
            value.upper()
            for value in self.chart.values()
            if isinstance(value, str) and _HEX_COLOR.fullmatch(value)
        )
        return frozenset(found)


def css_variable_name(section: str, name: str) -> str:
    """Return the custom property name: ``("color", "ink")`` gives ``--color-ink``."""
    return f"--{section}-{name.replace('_', '-')}"


def load_design(path: Path | None = None) -> DesignTokens:
    """Read the design tokens from ``path`` (default: ``templates/design.toml``)."""
    source = DEFAULT_DESIGN_PATH if path is None else path
    with source.open("rb") as handle:
        raw = tomllib.load(handle)
    return parse_design(raw)


def parse_design(raw: Mapping[str, Any]) -> DesignTokens:
    """Validate the parsed TOML and build the tokens."""
    sections: dict[str, Mapping[str, Any]] = {}
    for section in (*CSS_SECTIONS, "chart"):
        table = raw.get(section, {})
        if not isinstance(table, dict):
            raise DesignError(f"design section [{section}] must be a table")
        sections[section] = _frozen(table)
    for section in CSS_SECTIONS:
        for name, value in sections[section].items():
            if not isinstance(value, str) or not value.strip():
                raise DesignError(f"design token {section}.{name} must be a string")
            if ";" in value or "{" in value or "}" in value:
                raise DesignError(f"design token {section}.{name} is not a CSS value")
    for name, value in sections["color"].items():
        if not _HEX_COLOR.fullmatch(value):
            raise DesignError(f"design color {name} must be written as #RRGGBB")
    return DesignTokens(
        color=sections["color"],
        font=sections["font"],
        size=sections["size"],
        space=sections["space"],
        line=sections["line"],
        radius=sections["radius"],
        page=sections["page"],
        chart=sections["chart"],
    )


def render_token_css(tokens: DesignTokens) -> str:
    """Render the custom properties as CSS.

    The same declarations go into ``:root`` (for the document) and ``@page`` (page
    margin boxes do not inherit from the document, so they need their own copy).
    """
    lines = [f"  {name}: {value};" for name, value in tokens.css_variables().items()]
    body = "\n".join(lines)
    return f":root {{\n{body}\n}}\n@page {{\n{body}\n}}\n"
