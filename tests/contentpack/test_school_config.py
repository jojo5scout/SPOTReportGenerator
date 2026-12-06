"""School configuration (schools/<school_id>.yaml), cover and services resolution."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from spot_report.contentpack import (
    ContentPackError,
    CoverVariant,
    MissingSchoolConfigError,
    MissingWaveError,
    ServicesMode,
    SpecialistService,
    load_canton_config,
    load_school_config,
    resolve_cover,
    resolve_specialist_services,
)
from tests.contentpack.conftest import Change, Edit

FILE = "schools/demo.yaml"


def test_demo_school_values(demo_pack: Path) -> None:
    school = load_school_config(demo_pack, "demo")
    assert school.school_id == "demo"
    assert school.canton == "demo-canton"
    assert school.cover_photo is None
    assert school.specialist_services is None
    wave = school.wave("2026")
    assert wave.label == "2026"
    assert wave.enrolment == {"Gym1": 210, "Gym2": 205, "Gym3": 198, "Gym4": 187}
    assert wave.enrolment_total == 800


def test_missing_school_file_is_a_dedicated_error(demo_pack: Path) -> None:
    with pytest.raises(MissingSchoolConfigError, match=r"unknown\.yaml"):
        load_school_config(demo_pack, "unknown")


def test_missing_wave_entry_is_a_dedicated_error(demo_pack: Path) -> None:
    school = load_school_config(demo_pack, "demo")
    with pytest.raises(MissingWaveError, match=r"demo\.yaml: waves"):
        school.wave("2031")


@pytest.mark.parametrize("school_id", ["", "../demo", "a/b", ".hidden", "a b"])
def test_school_id_must_be_a_plain_name(demo_pack: Path, school_id: str) -> None:
    with pytest.raises(ContentPackError, match="school id"):
        load_school_config(demo_pack, school_id)


def test_integer_wave_label_is_read_as_text(demo_pack: Path, edit: Edit) -> None:
    edit(FILE, lambda doc: doc["waves"].update({2027: doc["waves"]["2026"]}))
    assert load_school_config(demo_pack, "demo").wave("2027").label == "2027"


def _drop(*path: str) -> Change:
    def change(doc: Any) -> None:  # noqa: ANN401
        node = doc
        for step in path[:-1]:
            node = node[step]
        del node[path[-1]]

    return change


def _set(value: object, *path: str) -> Change:
    def change(doc: Any) -> None:  # noqa: ANN401
        node = doc
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = value

    return change


MALFORMED = [
    pytest.param(_drop("name_dative"), "name_dative", id="missing-text-field"),
    pytest.param(_drop("waves"), "waves", id="missing-waves"),
    pytest.param(_set("", "canton"), "canton", id="empty-text"),
    pytest.param(_set(5, "school_psychology"), "school_psychology", id="text-not-str"),
    pytest.param(_set({}, "waves"), "waves", id="no-waves"),
    pytest.param(_set([], "waves"), "waves", id="waves-not-mapping"),
    pytest.param(_set(2026.1, "waves"), "waves", id="waves-scalar"),
    pytest.param(
        lambda doc: doc["waves"].update({2026.1: doc["waves"]["2026"]}),
        "waves",
        id="decimal-wave-label",
    ),
    pytest.param(
        _drop("waves", "2026", "enrolment", "Gym3"),
        "waves.2026.enrolment.Gym3",
        id="missing-level",
    ),
    pytest.param(
        _set(1, "waves", "2026", "enrolment", "Gym5"),
        "waves.2026.enrolment",
        id="unknown-level",
    ),
    pytest.param(
        _set(-1, "waves", "2026", "enrolment", "Gym1"),
        "waves.2026.enrolment.Gym1",
        id="negative-enrolment",
    ),
    pytest.param(
        _set("100", "waves", "2026", "enrolment", "Gym1"),
        "waves.2026.enrolment.Gym1",
        id="enrolment-text",
    ),
    pytest.param(
        _set(True, "waves", "2026", "enrolment", "Gym1"),
        "waves.2026.enrolment.Gym1",
        id="enrolment-bool",
    ),
    pytest.param(
        _set(10.5, "waves", "2026", "enrolment", "Gym1"),
        "waves.2026.enrolment.Gym1",
        id="enrolment-decimal",
    ),
    pytest.param(
        _drop("waves", "2026", "fieldwork_description"),
        "waves.2026",
        id="missing-description",
    ),
    pytest.param(_set("x/y.jpg", "cover_photo"), "cover_photo", id="photo-with-dir"),
    pytest.param(_set(3, "cover_photo"), "cover_photo", id="photo-not-str"),
    pytest.param(_set("a", "extra_key"), "document", id="unknown-key"),
    pytest.param(
        _set({"mode": "merge", "services": []}, "specialist_services"),
        "specialist_services.mode",
        id="bad-mode",
    ),
    pytest.param(
        _set({"mode": "extend"}, "specialist_services"),
        "specialist_services",
        id="services-missing",
    ),
    pytest.param(
        _set({"mode": "extend", "services": "x"}, "specialist_services"),
        "specialist_services.services",
        id="services-not-list",
    ),
    pytest.param(
        _set(
            {"mode": "extend", "services": [{"name": "n", "scope": "s"}]},
            "specialist_services",
        ),
        "specialist_services.services[0]",
        id="service-incomplete",
    ),
]


@pytest.mark.parametrize(("change", "field"), MALFORMED)
def test_malformed_school_config_names_file_and_field(
    demo_pack: Path, edit: Edit, change: Change, field: str
) -> None:
    edit(FILE, change)
    with pytest.raises(ContentPackError, match=r"^demo\.yaml: ") as info:
        load_school_config(demo_pack, "demo")
    assert field in str(info.value)


def test_error_message_does_not_echo_the_value(demo_pack: Path, edit: Edit) -> None:
    edit(FILE, _set("not a number SECRET", "waves", "2026", "enrolment", "Gym1"))
    with pytest.raises(ContentPackError) as info:
        load_school_config(demo_pack, "demo")
    assert "SECRET" not in str(info.value)


# --- cover -------------------------------------------------------------------------


def test_cover_without_photo_entry_is_variant_a(demo_pack: Path) -> None:
    cover = resolve_cover(load_school_config(demo_pack, "demo"), demo_pack)
    assert cover.variant is CoverVariant.A
    assert cover.photo is None


def test_cover_with_entry_and_file_is_variant_b(demo_pack: Path, edit: Edit) -> None:
    edit(FILE, _set("cover.jpg", "cover_photo"))
    photo_dir = demo_pack / "schools" / "demo"
    photo_dir.mkdir()
    (photo_dir / "cover.jpg").write_bytes(b"synthetic placeholder, not an image")
    cover = resolve_cover(load_school_config(demo_pack, "demo"), demo_pack)
    assert cover.variant is CoverVariant.B
    assert cover.photo == photo_dir / "cover.jpg"


def test_cover_with_entry_but_missing_file_is_variant_a(
    demo_pack: Path, edit: Edit
) -> None:
    edit(FILE, _set("cover.jpg", "cover_photo"))
    cover = resolve_cover(load_school_config(demo_pack, "demo"), demo_pack)
    assert cover.variant is CoverVariant.A
    assert cover.photo is None


def test_cover_photo_in_wrong_directory_is_variant_a(
    demo_pack: Path, edit: Edit
) -> None:
    edit(FILE, _set("cover.jpg", "cover_photo"))
    (demo_pack / "cover.jpg").write_bytes(b"x")
    (demo_pack / "schools" / "cover.jpg").write_bytes(b"x")
    cover = resolve_cover(load_school_config(demo_pack, "demo"), demo_pack)
    assert cover.variant is CoverVariant.A


# --- specialist services ----------------------------------------------------------


def _own_service() -> dict[str, str]:
    return {"name": "Own", "scope": "Own scope", "contact": "own@example.org"}


@pytest.mark.parametrize(
    ("override", "expected_names"),
    [
        (None, ["Platzhalter Fachstelle A", "Platzhalter Fachstelle B"]),
        ({"mode": "replace", "services": [_own_service()]}, ["Own"]),
        (
            {"mode": "extend", "services": [_own_service()]},
            ["Platzhalter Fachstelle A", "Platzhalter Fachstelle B", "Own"],
        ),
        ({"mode": "replace", "services": []}, []),
    ],
    ids=["canton-only", "replace", "extend", "replace-with-none"],
)
def test_specialist_services_resolution(
    demo_pack: Path,
    edit: Edit,
    override: dict[str, Any] | None,
    expected_names: list[str],
) -> None:
    if override is not None:
        edit(FILE, _set(override, "specialist_services"))
    school = load_school_config(demo_pack, "demo")
    canton = load_canton_config(demo_pack, school.canton)
    services = resolve_specialist_services(school, canton)
    assert [s.name for s in services] == expected_names
    assert all(isinstance(s, SpecialistService) for s in services)
    if override is not None:
        assert school.specialist_services is not None
        assert school.specialist_services.mode is ServicesMode(override["mode"])
