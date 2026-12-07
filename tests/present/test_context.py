"""The full template context (R29): every key of ADR 0005 appendix A.5 and of R70."""

from __future__ import annotations

import copy
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from spot_report.contentpack import (
    ContentPackError,
    MissingWaveError,
    References,
    load_labels,
    load_references,
)
from spot_report.ingest.wishes import WishCategory, Wishes
from spot_report.present.context import CONTEXT_KEYS, build_context, load_report_text
from spot_report.present.formatting import DEFAULT_FORMAT
from spot_report.present.macro_context import (
    MacroContext,
    TableState,
    context_from_jinja,
)
from spot_report.present.macro_values import RawValueError
from spot_report.present.privacy import PrivacyConfig
from spot_report.present.rules import RULES
from tests.present.context_testkit import (
    DEMO_PACK,
    METRICS,
    demo_context,
    manifest_data,
)

# The inputs of ADR 0005 appendix A.5, by the name the template reads. The fields of a
# row are the names after the dot; "wishes" and "ref" are described in their own tests.
A5_SCHOOL = {
    "name",
    "name_dative",
    "canton",
    "canton_name",
    "school_psychology",
    "school_psychology_item_text",
    "school_social_work",
    "school_psychology_contact",
    "school_social_work_contact",
    "cover_photo",
    "enrolment",
    "enrolment_total",
    "fieldwork_description",
    "specialist_services",
}
A5_WAVE = {
    "fieldwork_start",
    "fieldwork_end",
    "questionnaire_version",
    "incomplete",
    "report_date",
}
A5_CONTACT = {"name", "email"}
# Keys the macros of R70 require or read (present/macro_context.py).
R70_KEYS = {
    "metrics",
    "labels",
    "privacy",
    "number_format",
    "rules",
    "school",
    "references",
    "figures",
}
# The remaining top-level names of A.5.
A5_TOP = {"school", "wave", "contact", "wishes", "ref", "labels", "rules", "config"}


def test_the_context_has_every_key_of_appendix_a5_and_of_the_macros() -> None:
    ctx = demo_context()
    assert set(ctx) >= A5_TOP
    assert set(ctx) >= R70_KEYS
    assert {"m", "draft", "config"} <= set(ctx)
    assert set(ctx["school"]) >= A5_SCHOOL
    assert set(ctx["wave"]) >= A5_WAVE
    assert set(ctx["contact"]) >= A5_CONTACT
    assert "min_group_size" in ctx["config"]


def test_the_keys_are_exactly_the_documented_ones() -> None:
    assert set(demo_context()) == set(CONTEXT_KEYS)
    assert set(demo_context(draft=True)) == set(CONTEXT_KEYS)


def test_the_module_docstring_names_every_key() -> None:
    import spot_report.present.context as module

    doc = module.__doc__ or ""
    for key in CONTEXT_KEYS:
        assert f"``{key}``" in doc, key


def test_metrics_and_m_are_the_same_object() -> None:
    ctx = demo_context()
    assert ctx["metrics"] is METRICS
    assert ctx["m"] is ctx["metrics"]


def test_the_macros_can_build_their_context_from_it() -> None:
    ctx = demo_context()
    mc = context_from_jinja(ctx.get, TableState())
    assert isinstance(mc, MacroContext)
    assert mc.metrics is METRICS
    assert mc.labels is ctx["labels"]
    assert mc.privacy == PrivacyConfig()
    assert mc.number_format == DEFAULT_FORMAT
    assert mc.rules is RULES
    assert mc.references is ctx["references"]
    assert mc.figures == {}
    assert mc.school["school_psychology"] == "Platzhalter Schulpsychologie"


def test_school_has_the_configuration_of_the_school_and_the_wave() -> None:
    school = demo_context()["school"]
    assert school["name"] == "Platzhalter Schule"  # from the manifest
    assert school["name_dative"] == "am Platzhalter-Gymnasium"
    assert school["canton"] == "demo-canton"
    assert school["canton_name"] == "Platzhalter-Kanton"
    assert school["school_psychology_item_text"] == "die Platzhalter-Schulpsychologin"
    assert school["school_social_work_contact"] == "schulsozialarbeit@example.org"
    assert school["cover_photo"] is None
    assert school["enrolment"] == {"Gym1": 210, "Gym2": 205, "Gym3": 198, "Gym4": 187}
    assert school["enrolment_total"] == 800
    assert school["fieldwork_description"].startswith("Platzhalter")


def test_the_canton_services_are_resolved() -> None:
    services = demo_context()["school"]["specialist_services"]
    assert [s["name"] for s in services] == [
        "Platzhalter Fachstelle A",
        "Platzhalter Fachstelle B",
    ]
    assert set(services[0]) == {"name", "scope", "contact"}


def _pack_with_school_services(tmp_path: Path, mode: str) -> Path:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    path = pack / "schools" / "demo.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["specialist_services"] = {
        "mode": mode,
        "services": [{"name": "Eigene Stelle", "scope": "s", "contact": "c"}],
    }
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return pack


@pytest.mark.parametrize(
    ("mode", "names"),
    [
        ("replace", ["Eigene Stelle"]),
        (
            "extend",
            ["Platzhalter Fachstelle A", "Platzhalter Fachstelle B", "Eigene Stelle"],
        ),
    ],
)
def test_school_services_replace_or_extend_the_canton_services(
    tmp_path: Path, mode: str, names: list[str]
) -> None:
    pack = _pack_with_school_services(tmp_path, mode)
    ctx = demo_context(pack)
    assert [s["name"] for s in ctx["school"]["specialist_services"]] == names


def test_wave_has_dates_version_and_incomplete_count() -> None:
    wave = demo_context()["wave"]
    assert wave == {
        "label": "2026",
        "fieldwork_start": None,
        "fieldwork_end": "15. Mai 2026",
        "report_date": "6. Dezember 2026",
        "report_date_iso": "2026-12-06",
        "questionnaire_version": "2026.2",
        "incomplete": 7,
    }


def test_wave_with_a_start_date_and_without_counts() -> None:
    data = manifest_data(fieldwork_start="2026-04-20")
    del data["responses"]["counts"]
    wave = demo_context(manifest=data)["wave"]
    assert wave["fieldwork_start"] == "20. April 2026"
    assert wave["incomplete"] is None


def test_a_wave_without_a_school_entry_is_a_content_pack_error() -> None:
    data = manifest_data()
    data["wave"]["label"] = "2099"
    with pytest.raises(MissingWaveError):
        demo_context(manifest=data)


def test_contact_comes_from_the_pack() -> None:
    assert demo_context()["contact"] == {
        "name": "Platzhalter Kontaktperson",
        "email": "kontakt@example.org",
    }


def test_references_and_the_template_view_ref() -> None:
    ctx = demo_context()
    assert isinstance(ctx["references"], References)
    ref = ctx["ref"]
    assert ref["demo_study_a"]["female"] == 40.0
    assert ref["appendix_rows"] is ctx["references"].appendix_rows
    assert list(ref["bibliography"]) == list(ctx["references"].bibliography)


def test_a_reference_group_must_not_shadow_the_table_rows(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, pack)
    path = pack / "references.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["ref"]["appendix_rows"] = {"n": 1}
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert "appendix_rows" in load_references(pack).ref
    with pytest.raises(ContentPackError, match="appendix_rows"):
        demo_context(pack)


def test_rules_labels_privacy_and_configuration() -> None:
    ctx = demo_context()
    assert ctx["rules"] is RULES
    assert ctx["rules"].min_compare_n == 30
    assert ctx["labels"].levels["Gym1"] == "Gym1"
    assert ctx["privacy"] == PrivacyConfig(10)
    assert ctx["number_format"] == DEFAULT_FORMAT
    assert ctx["config"] == {"min_group_size": 10}


def test_a_larger_minimum_group_size_reaches_the_configuration() -> None:
    ctx = demo_context(privacy=PrivacyConfig(15))
    assert ctx["privacy"].min_group_size == 15
    assert ctx["config"]["min_group_size"] == 15


def test_figures_are_empty_without_charts() -> None:
    assert demo_context()["figures"] == {}


def test_figures_given_by_the_build_reach_the_context() -> None:
    charts = {"abb_wuensche": "<svg/>"}
    ctx = demo_context(figures=charts)
    assert ctx["figures"] == charts
    assert ctx["figures"] is not charts


def test_wishes_none_in_a_draft_and_without_a_file() -> None:
    wishes = Wishes(6, 6, (WishCategory("demo_a", 6, ("x",)),))
    assert demo_context(draft=True, wishes=wishes)["wishes"] is None
    assert demo_context()["wishes"] is None


def test_wishes_have_labels_and_meaning() -> None:
    wishes = Wishes(8, 8, (WishCategory("demo_a", 8, ("x",)),))
    (category,) = demo_context(wishes=wishes)["wishes"]["categories"]
    assert category["label"] == "Platzhalter Thema A"
    assert category["meaning"] == "Platzhalter Erklärung A"
    assert category["mentions"] == "8"


def test_chapters_have_sections_with_numbers_and_key_based_ids() -> None:
    chapters = {c["key"]: c for c in demo_context()["chapters"]}
    assert [c["number"] for c in chapters.values()] == list(range(1, 10))
    assert [s["number"] for s in chapters["help"]["sections"]] == [
        "5.1",
        "5.2",
        "5.3",
        "5.4",
    ]
    assert chapters["help"]["sections"][2] == {
        "key": "diagnoses",
        "number": "5.3",
        "id": "sec-help-diagnoses",
        "title": "Platzhalter-Abschnitt Diagnosen",
    }
    assert chapters["core"]["id"] == "chap-core"
    assert chapters["core"]["sections"] == []


def test_appendices_are_lettered_with_key_based_ids() -> None:
    ctx = demo_context()
    assert [(a["letter"], a["id"]) for a in ctx["appendices"]] == [
        ("A", "anh-method"),
        ("B", "anh-instruments"),
        ("C", "anh-references"),
        ("D", "anh-items"),
        ("E", "anh-tables"),
        ("F", "anh-literature"),
    ]
    assert ctx["appendix_range"] == "A\u2013F"
    assert ctx["appendix_title"] == "Platzhalter-Anhang"


def test_ids_are_built_from_keys_not_from_numbers() -> None:
    ctx = demo_context()
    ids = []
    for chapter in ctx["chapters"]:
        assert chapter["id"] == f"chap-{chapter['key']}"
        ids.append(chapter["id"])
        for section in chapter["sections"]:
            assert section["id"] == f"sec-{chapter['key']}-{section['key']}"
            ids.append(section["id"])
    for appendix in ctx["appendices"]:
        assert appendix["id"] == f"anh-{appendix['key']}"
        ids.append(appendix["id"])
    assert len(set(ids)) == len(ids)


def test_a_missing_section_title_is_named() -> None:
    labels = load_labels(DEMO_PACK)
    report = copy.deepcopy(dict(labels.other["REPORT"]))
    del report["sections"]["help"]["stigma"]
    broken = replace(labels, other={**labels.other, "REPORT": report})
    with pytest.raises(ContentPackError, match=r"stigma"):
        load_report_text(broken)


@pytest.mark.parametrize("part", ["sections", "appendices", "appendix_title"])
def test_the_new_report_words_are_required(part: str) -> None:
    labels = load_labels(DEMO_PACK)
    report = copy.deepcopy(dict(labels.other["REPORT"]))
    del report[part]
    broken = replace(labels, other={**labels.other, "REPORT": report})
    with pytest.raises(ContentPackError, match=part):
        load_report_text(broken)


def test_an_appendix_without_a_title_is_named() -> None:
    labels = load_labels(DEMO_PACK)
    report = copy.deepcopy(dict(labels.other["REPORT"]))
    del report["appendices"]["items"]
    broken = replace(labels, other={**labels.other, "REPORT": report})
    with pytest.raises(ContentPackError, match=r"appendices\.items"):
        load_report_text(broken)


def test_build_context_does_not_change_its_inputs() -> None:
    import inspect

    assert "content_dir" in inspect.signature(build_context).parameters
    first = demo_context()
    second = demo_context()
    assert first["chapters"] == second["chapters"]
    assert first["school"] == second["school"]


def test_the_demo_pack_has_every_label_section_of_the_macros() -> None:
    from spot_report.present.macro_context import LABEL_SECTIONS

    other: Any = load_labels(DEMO_PACK).other
    assert set(LABEL_SECTIONS) <= set(other)


def test_wish_totals_are_raw_numbers_that_cannot_be_printed() -> None:
    wishes = Wishes(7, 9, (WishCategory("demo_a", 9, ("x",)),))
    context = demo_context(wishes=wishes)["wishes"]
    assert context["persons_with_text"] == 7
    assert context["mentions_total"] > context["persons_with_text"]
    with pytest.raises(RawValueError):
        str(context["persons_with_text"])
