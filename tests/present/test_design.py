"""Design tokens: loading, validation, CSS rendering and the rules of templates/css/."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from spot_report.present.design import (
    CSS_SECTIONS,
    DEFAULT_DESIGN_PATH,
    TEMPLATES_DIR,
    DesignError,
    css_variable_name,
    load_design,
    parse_design,
    render_token_css,
)

CSS_DIR = TEMPLATES_DIR / "css"
CSS_FILES = sorted(CSS_DIR.glob("*.css"))

# Colour literals: hex, rgb(a), hsl(a) and the named colours a stylesheet might use.
COLOR_LITERAL = re.compile(
    r"#[0-9A-Fa-f]{3,8}\b|\b(?:rgba?|hsla?)\(|"
    r"(?<![\w-])(?:white|black|red|green|blue|gray|grey|silver|orange|yellow)(?![\w-])",
)
# Ids in selectors: #name-with-parts.
SELECTOR_ID = re.compile(r"#([A-Za-z][\w-]*)")
FIXED_TABLE_IDS = {f"tab-A{n}" for n in range(1, 6)}


def minimal_raw() -> dict[str, dict[str, str]]:
    return {
        "color": {"ink": "#000000"},
        "font": {"text": "Inter"},
        "size": {"body": "10pt"},
        "space": {"md": "9pt"},
        "line": {"hair": "0.75pt"},
        "radius": {"small": "2pt"},
        "page": {"margin_top": "24mm"},
    }


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def test_default_design_loads_with_every_section() -> None:
    tokens = load_design()
    assert DEFAULT_DESIGN_PATH.is_file()
    for section in CSS_SECTIONS:
        assert getattr(tokens, section), section
    assert tokens.color["ink"] == "#142E1A"
    assert tokens.page["margin_top"] == "24mm"
    assert tokens.page["margin_side"] == "20mm"
    assert tokens.page["margin_bottom"] == "22mm"


def test_chart_section_holds_the_chart_palette_as_hex_colours() -> None:
    chart = load_design().chart
    assert chart  # the palette of R27; the names are checked in test_chart_style.py
    assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", value) for value in chart.values())


def test_variable_names_use_section_and_hyphens() -> None:
    assert css_variable_name("color", "tint_soft") == "--color-tint-soft"
    variables = load_design().css_variables()
    assert variables["--color-ink"] == "#142E1A"
    assert variables["--page-margin-top"] == "24mm"
    assert all(name.startswith("--") and "_" not in name for name in variables)


def test_token_css_defines_the_same_variables_on_root_and_page() -> None:
    css = render_token_css(load_design())
    root, page = css.split("@page")
    assert root.startswith(":root {")
    for name, value in load_design().css_variables().items():
        assert f"{name}: {value};" in root
        assert f"{name}: {value};" in page


def test_tokens_are_read_only() -> None:
    tokens = load_design()
    with pytest.raises(TypeError):
        tokens.color["ink"] = "#FFFFFF"  # type: ignore[index]


def test_colors_collects_the_color_section_in_upper_case() -> None:
    raw = minimal_raw()
    raw["color"] = {"ink": "#0a0b0c"}
    raw["chart"] = {"female": "#112233", "note": "text"}  # type: ignore[assignment]
    assert parse_design(raw).colors() == {"#0A0B0C", "#112233"}


@pytest.mark.parametrize(
    ("section", "name", "value"),
    [
        ("color", "ink", "red"),
        ("color", "ink", "#12345"),
        ("size", "body", "10pt; color: red"),
        ("size", "body", ""),
        ("size", "body", 10),
    ],
)
def test_malformed_tokens_are_rejected(section: str, name: str, value: object) -> None:
    raw = minimal_raw()
    raw[section][name] = value  # type: ignore[assignment]
    with pytest.raises(DesignError, match=name):
        parse_design(raw)


def test_a_section_must_be_a_table() -> None:
    raw: dict[str, object] = dict(minimal_raw())
    raw["size"] = "10pt"
    with pytest.raises(DesignError, match="size"):
        parse_design(raw)


def test_every_colour_of_the_css_comes_from_the_tokens() -> None:
    assert CSS_FILES, "no stylesheets found"
    for path in CSS_FILES:
        found = COLOR_LITERAL.findall(strip_comments(path.read_text(encoding="utf-8")))
        assert not found, f"{path.name} has colour literals: {found}"


def test_every_custom_property_used_by_the_css_is_defined() -> None:
    defined = set(load_design().css_variables())
    used = set()
    for path in CSS_FILES:
        used |= set(re.findall(r"var\((--[\w-]+)", path.read_text(encoding="utf-8")))
    assert used
    assert used <= defined, sorted(used - defined)


def test_no_number_based_chapter_or_table_ids_remain() -> None:
    ids: set[str] = set()
    for path in CSS_FILES:
        # Ids occur in selectors, not in values: drop declaration blocks first.
        css = re.sub(r"\{[^{}]*\}", "{}", strip_comments(path.read_text("utf-8")))
        ids |= set(SELECTOR_ID.findall(css))
    assert {"chap-core", "tab-wishes", "anh-tables"} <= ids
    numbered = {
        name for name in ids if re.search(r"-\d|-[A-Z]\d", name)
    } - FIXED_TABLE_IDS
    assert not numbered, sorted(numbered)
    assert FIXED_TABLE_IDS & ids == {"tab-A1", "tab-A3"}


def test_the_canvas_only_block_is_not_shipped() -> None:
    css = (CSS_DIR / "report.css").read_text(encoding="utf-8")
    assert ".sheet" not in css
    assert "kapitel" not in css


def test_grouprow_has_a_style() -> None:
    css = (CSS_DIR / "report.css").read_text(encoding="utf-8")
    assert "tr.grouprow" in css


GERMAN_WORDS = re.compile(
    r"\b(Seite|Kapitel|Inhaltsverzeichnis|Anhang|Tabelle|Abbildung|Bericht|Schule|"
    r"Entwurf|Wichtigster|Befund|von)\b|[äöüÄÖÜß]"
)


def template_text_files() -> list[Path]:
    suffixes = {".html", ".css", ".toml", ".md"}
    return [
        path
        for path in sorted(TEMPLATES_DIR.rglob("*"))
        if path.is_file() and path.suffix in suffixes and "fonts" not in path.parts
    ]


def test_templates_contain_no_german_words() -> None:
    files = template_text_files()
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        # "von" is also a name inside licence texts; the fonts folder is excluded above.
        assert not GERMAN_WORDS.search(text), path.relative_to(TEMPLATES_DIR)


def test_font_files_and_licences_are_bundled() -> None:
    fonts_css = (CSS_DIR / "fonts.css").read_text(encoding="utf-8")
    urls = re.findall(r'url\("([^"]+)"\)', fonts_css)
    assert len(urls) == 8
    for url in urls:
        assert (CSS_DIR / url).resolve().is_file(), url
    for family in ("inter", "jost"):
        licence = TEMPLATES_DIR / "fonts" / family / "OFL.txt"
        assert "SIL OPEN FONT LICENSE" in licence.read_text(encoding="utf-8").upper()
    assert (TEMPLATES_DIR / "fonts" / "README.md").is_file()
