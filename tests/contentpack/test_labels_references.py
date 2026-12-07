"""labels.yaml and references.yaml: structure checks name file and field."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.contentpack import ContentPackError, load_labels, load_references
from spot_report.present.macro_context import LABEL_SECTIONS
from tests.contentpack.conftest import Change, Edit, Rewrite

# --- labels ----------------------------------------------------------------------

#: The sections of the demo labels that are not in the loader's schema.
DEMO_EXTRA_SECTIONS = {"REPORT", "FIGURES", *LABEL_SECTIONS}


def test_labels_demo_values(demo_pack: Path) -> None:
    labels = load_labels(demo_pack)
    assert list(labels.levels) == ["Gym1", "Gym2", "Gym3", "Gym4"]
    assert labels.fehltagq1["2026.2"]["FE01"]
    assert labels.help_groups[0].key == "private"
    assert labels.help_groups[0].options == ("FAMI", "FREU")
    assert labels.stig_items[0].compare["higher"]
    assert set(labels.share_bands["below_20"]) == {"text", "verb"}
    # Extra sections of the demo pack: the words of cover, layout and headings (REPORT,
    # R28/R29) and the sections the report macros read (R70).
    assert set(labels.other) == DEMO_EXTRA_SECTIONS


def test_labels_extra_sections_are_kept(demo_pack: Path, edit: Edit) -> None:
    edit("labels.yaml", lambda d: d.update(EXTRA={"a": ["x", "y"], "b": "z"}))
    other = load_labels(demo_pack).other
    assert other["EXTRA"] == {"a": ["x", "y"], "b": "z"}
    assert set(other) == {"EXTRA", *DEMO_EXTRA_SECTIONS}


def _stig(index: int = 0) -> Change:
    return lambda d: d["STIG_ITEMS"][index]


LABEL_CASES = [
    pytest.param(lambda d: d.pop("LEVELS"), "required sections", id="missing-section"),
    pytest.param(lambda d: d.pop("SHARE_BANDS"), "SHARE_BANDS", id="missing-bands"),
    pytest.param(lambda d: d.update(LEVELS=[]), "LEVELS", id="levels-not-mapping"),
    pytest.param(
        lambda d: d.update(LEVELS={"Gym1": "a", "Gym2": "b"}),
        "LEVELS",
        id="levels-incomplete",
    ),
    pytest.param(
        lambda d: d["LEVELS"].update(Gym1=""), "LEVELS.Gym1", id="empty-level-label"
    ),
    pytest.param(
        lambda d: d["DIAGQ1"].update(DEPR=3), "DIAGQ1.DEPR", id="label-not-text"
    ),
    pytest.param(lambda d: d.update(SIPHQ={}), "SIPHQ", id="empty-table"),
    pytest.param(lambda d: d["SIPHQ"].update({0: "x"}), "SIPHQ", id="non-text-key"),
    pytest.param(lambda d: d.update(FEHLTAGQ1=["x"]), "FEHLTAGQ1", id="per-version"),
    pytest.param(
        lambda d: d["FEHLTAGQ1"].update({"2026.2": {}}),
        "FEHLTAGQ1.2026.2",
        id="empty-version-table",
    ),
    pytest.param(
        lambda d: d.update(SBI_ITEMS_SHORT=[]), "SBI_ITEMS_SHORT", id="no-sbi-items"
    ),
    pytest.param(
        lambda d: d["SBI_ITEMS_SHORT"][2].pop("subscale"),
        "SBI_ITEMS_SHORT[2].subscale",
        id="sbi-item-incomplete",
    ),
    pytest.param(
        lambda d: _stig()(d).update(pos=0), "STIG_ITEMS[0].pos", id="pos-below-one"
    ),
    pytest.param(
        lambda d: _stig(1)(d).update(pos=1), "STIG_ITEMS[1].pos", id="pos-repeated"
    ),
    pytest.param(
        lambda d: _stig()(d).update(pos="1"), "STIG_ITEMS[0].pos", id="pos-text"
    ),
    pytest.param(
        lambda d: _stig()(d)["compare"].pop("lower"),
        "STIG_ITEMS[0].compare",
        id="compare-incomplete",
    ),
    pytest.param(
        lambda d: _stig()(d)["compare"].update(lower=""),
        "STIG_ITEMS[0].compare.lower",
        id="compare-empty",
    ),
    pytest.param(
        lambda d: _stig()(d).pop("anchors"), "STIG_ITEMS[0]", id="stig-missing-anchors"
    ),
    pytest.param(
        lambda d: d["help_groups"][1].update(key="private"),
        "help_groups[1].key",
        id="group-key-repeated",
    ),
    pytest.param(
        lambda d: d["help_groups"][0].update(options=[]),
        "help_groups[0].options",
        id="group-without-options",
    ),
    pytest.param(
        lambda d: d["help_groups"][0].update(options=[1]),
        "help_groups[0].options[0]",
        id="option-not-text",
    ),
    pytest.param(
        lambda d: d["WISH_CATEGORIES"]["demo_a"].pop("meaning"),
        "WISH_CATEGORIES.demo_a",
        id="category-without-meaning",
    ),
    pytest.param(
        lambda d: d["SHARE_BANDS"]["below_20"].update(verb=None),
        "SHARE_BANDS.below_20.verb",
        id="band-without-verb",
    ),
    pytest.param(
        lambda d: d.update(EXTRA={"n": 1}), "EXTRA.n", id="extra-section-with-number"
    ),
]


@pytest.mark.parametrize(("change", "field"), LABEL_CASES)
def test_malformed_labels(
    demo_pack: Path, edit: Edit, change: Change, field: str
) -> None:
    edit("labels.yaml", change)
    with pytest.raises(ContentPackError, match=r"^labels\.yaml: ") as info:
        load_labels(demo_pack)
    assert field in str(info.value)


def test_labels_top_level_must_be_a_mapping(demo_pack: Path, rewrite: Rewrite) -> None:
    rewrite("labels.yaml", ["x"])
    with pytest.raises(ContentPackError, match=r"^labels\.yaml: "):
        load_labels(demo_pack)


# --- references -------------------------------------------------------------------


def test_references_demo_values(demo_pack: Path) -> None:
    references = load_references(demo_pack)
    assert references.ref["demo_study_a"]["mean"] == 50.0
    assert references.ref["demo_study_a"]["n"] == 1000
    assert references.appendix_rows[0].year == "2020"
    assert references.appendix_rows[1].population is None
    assert list(references.bibliography) == [
        "Instrumente",
        "Referenzwerte",
        "Weitere Literatur",
    ]
    assert references.bibliography["Referenzwerte"][0].key == "demo_study_a"


def test_references_may_have_empty_bibliography_section(
    demo_pack: Path, edit: Edit
) -> None:
    edit("references.yaml", lambda d: d["bibliography"].update({"Leer": []}))
    assert load_references(demo_pack).bibliography["Leer"] == ()


REFERENCE_CASES = [
    pytest.param(lambda d: d.pop("ref"), "ref", id="missing-ref"),
    pytest.param(lambda d: d.update(ref={}), "ref", id="empty-ref"),
    pytest.param(lambda d: d.update(ref=[1]), "ref", id="ref-list"),
    pytest.param(
        lambda d: d["ref"].update(demo_study_a={}), "ref.demo_study_a", id="empty-group"
    ),
    pytest.param(
        lambda d: d["ref"]["demo_study_a"].update(mean="50"),
        "ref.demo_study_a.mean",
        id="value-text",
    ),
    pytest.param(
        lambda d: d["ref"]["demo_study_a"].update(mean=True),
        "ref.demo_study_a.mean",
        id="value-bool",
    ),
    pytest.param(
        lambda d: d["ref"]["demo_study_a"].update(mean=float("inf")),
        "ref.demo_study_a.mean",
        id="value-infinite",
    ),
    pytest.param(
        lambda d: d["ref"]["demo_study_a"].update(mean=None),
        "ref.demo_study_a.mean",
        id="value-null",
    ),
    pytest.param(lambda d: d.pop("appendix_rows"), "appendix_rows", id="missing-rows"),
    pytest.param(
        lambda d: d.update(appendix_rows="x"), "appendix_rows", id="rows-text"
    ),
    pytest.param(
        lambda d: d["appendix_rows"][0].pop("metric"),
        "appendix_rows[0]",
        id="row-without-metric",
    ),
    pytest.param(
        lambda d: d["appendix_rows"][1].update(citation_short=""),
        "appendix_rows[1].citation_short",
        id="row-empty-citation",
    ),
    pytest.param(
        lambda d: d["appendix_rows"][0].update(value_text=50.0),
        "appendix_rows[0].value_text",
        id="row-value-number",
    ),
    pytest.param(
        lambda d: d["appendix_rows"][0].update(year=[2020]),
        "appendix_rows[0].year",
        id="row-year-list",
    ),
    pytest.param(
        lambda d: d["appendix_rows"][0].update(unknown="x"),
        "appendix_rows[0]",
        id="row-unknown-key",
    ),
    pytest.param(lambda d: d.update(bibliography={}), "bibliography", id="no-sections"),
    pytest.param(
        lambda d: d["bibliography"].update(Instrumente="x"),
        "bibliography.Instrumente",
        id="section-not-list",
    ),
    pytest.param(
        lambda d: d["bibliography"]["Instrumente"].append("x"),
        "bibliography.Instrumente[1]",
        id="entry-not-mapping",
    ),
    pytest.param(
        lambda d: d["bibliography"]["Instrumente"][0].pop("citation"),
        "bibliography.Instrumente[0]",
        id="entry-without-citation",
    ),
    pytest.param(
        lambda d: d["bibliography"]["Referenzwerte"][1].update(key="demo_study_a"),
        "bibliography.Referenzwerte[1].key",
        id="entry-key-repeated",
    ),
]


@pytest.mark.parametrize(("change", "field"), REFERENCE_CASES)
def test_malformed_references(
    demo_pack: Path, edit: Edit, change: Change, field: str
) -> None:
    edit("references.yaml", change)
    with pytest.raises(ContentPackError, match=r"^references\.yaml: ") as info:
        load_references(demo_pack)
    assert field in str(info.value)


def test_labels_sections_by_their_file_names(demo_pack: Path) -> None:
    labels = load_labels(demo_pack)
    assert labels.levels == labels.LEVELS
    assert labels.stig_items == labels.STIG_ITEMS
    assert labels.other["REPORT"] == labels.REPORT
    with pytest.raises(AttributeError):
        _ = labels.NO_SUCH_SECTION
    with pytest.raises(AttributeError):
        _ = labels.levels_lower_case_unknown
