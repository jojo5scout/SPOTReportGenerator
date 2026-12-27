"""Canton configuration and pack.yaml: malformed variants name file and field."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.contentpack import (
    ContentPackError,
    PackSettings,
    load_canton_config,
    load_pack_config,
)
from tests.contentpack.conftest import Change, Edit, Rewrite

CANTON = "cantons/demo-canton.yaml"


def test_canton_services_are_read(demo_pack: Path) -> None:
    canton = load_canton_config(demo_pack, "demo-canton")
    assert canton.canton == "demo-canton"
    assert [s.name for s in canton.specialist_services] == [
        "Platzhalter Fachstelle A",
        "Platzhalter Fachstelle B",
    ]
    assert canton.specialist_services[1].contact == "0000 000 00 00"


def test_canton_name_is_optional(demo_pack: Path, edit: Edit) -> None:
    assert load_canton_config(demo_pack, "demo-canton").name == "Platzhalter-Kanton"
    edit(CANTON, lambda doc: doc.pop("name"))
    assert load_canton_config(demo_pack, "demo-canton").name is None


def test_canton_name_must_be_text(demo_pack: Path, edit: Edit) -> None:
    edit(CANTON, lambda doc: doc.update(name=""))
    with pytest.raises(ContentPackError, match=r"demo-canton\.yaml.*name"):
        load_canton_config(demo_pack, "demo-canton")


def test_canton_may_have_no_services(demo_pack: Path, edit: Edit) -> None:
    edit(CANTON, lambda doc: doc.update(specialist_services=[]))
    assert load_canton_config(demo_pack, "demo-canton").specialist_services == ()


def test_missing_canton_file(demo_pack: Path) -> None:
    with pytest.raises(ContentPackError, match=r"^zz\.yaml: .*not found"):
        load_canton_config(demo_pack, "zz")


@pytest.mark.parametrize("canton", ["", "../x", "a/b", "a b"])
def test_canton_key_must_be_plain(demo_pack: Path, canton: str) -> None:
    with pytest.raises(ContentPackError, match="canton key"):
        load_canton_config(demo_pack, canton)


@pytest.mark.parametrize(
    ("document", "field"),
    [
        ({}, "specialist_services"),
        ({"specialist_services": "x"}, "specialist_services"),
        ({"specialist_services": ["x"]}, "specialist_services[0]"),
        (
            {"specialist_services": [{"name": "n", "scope": "s"}]},
            "specialist_services[0].contact",
        ),
        (
            {"specialist_services": [{"name": "", "scope": "s", "contact": "c"}]},
            "specialist_services[0].name",
        ),
        (
            {"specialist_services": [{"name": "n", "scope": 1, "contact": "c"}]},
            "specialist_services[0].scope",
        ),
        ({"specialist_services": [], "other": 1}, "document"),
    ],
)
def test_malformed_canton(
    demo_pack: Path, rewrite: Rewrite, document: object, field: str
) -> None:
    rewrite(CANTON, document)
    with pytest.raises(ContentPackError, match=r"^demo-canton\.yaml: ") as info:
        load_canton_config(demo_pack, "demo-canton")
    assert field in str(info.value)


# --- pack.yaml ----------------------------------------------------------------------


def test_settings_of_the_demo_pack(demo_pack: Path) -> None:
    assert load_pack_config(demo_pack).settings == PackSettings(10, ".")


def test_settings_default_without_the_section(demo_pack: Path, edit: Edit) -> None:
    edit("pack.yaml", lambda doc: doc.pop("settings"))
    assert load_pack_config(demo_pack).settings == PackSettings(10, ".")


def test_settings_keys_are_each_optional(demo_pack: Path, edit: Edit) -> None:
    edit("pack.yaml", lambda doc: doc.update(settings={"decimal_separator": ","}))
    assert load_pack_config(demo_pack).settings == PackSettings(10, ",")
    edit("pack.yaml", lambda doc: doc.update(settings={"min_group_size": 12}))
    assert load_pack_config(demo_pack).settings == PackSettings(12, ".")


@pytest.mark.parametrize("separator", ["\u202f", "\u00a0", "\u2019", ""])
def test_the_thousands_separator_is_a_setting(
    demo_pack: Path, edit: Edit, separator: str
) -> None:
    edit(
        "pack.yaml",
        lambda doc: doc.update(settings={"thousands_separator": separator}),
    )
    assert load_pack_config(demo_pack).settings.thousands_separator == separator


def test_pack_without_logo(demo_pack: Path, edit: Edit) -> None:
    edit("pack.yaml", lambda doc: doc.pop("logo"))
    assert load_pack_config(demo_pack).logo is None


@pytest.mark.parametrize(
    ("change", "field"),
    [
        (lambda d: d.pop("content_pack_version"), "content_pack_version"),
        (lambda d: d.pop("contact"), "contact"),
        (lambda d: d["contact"].pop("email"), "contact.email"),
        (lambda d: d["contact"].update(name=""), "contact.name"),
        (lambda d: d["contact"].update(email="no-at-sign"), "contact.email"),
        (lambda d: d["contact"].update(email=7), "contact.email"),
        (lambda d: d.update(contact="x"), "contact"),
        (lambda d: d.update(content_pack_version=3), "content_pack_version"),
        (lambda d: d.update(logo="missing.svg"), "logo"),
        (lambda d: d.update(logo="../logo.svg"), "logo"),
        (lambda d: d.update(extra=1), "document"),
        (lambda d: d.update(settings="x"), "settings"),
        (lambda d: d.update(settings={"other": 1}), "settings"),
        (lambda d: d.update(settings={"min_group_size": 9}), "settings.min_group_size"),
        (lambda d: d.update(settings={"min_group_size": 0}), "settings.min_group_size"),
        (
            lambda d: d.update(settings={"min_group_size": "10"}),
            "settings.min_group_size",
        ),
        (
            lambda d: d.update(settings={"min_group_size": True}),
            "settings.min_group_size",
        ),
        (
            lambda d: d.update(settings={"decimal_separator": ";"}),
            "settings.decimal_separator",
        ),
        (
            lambda d: d.update(settings={"thousands_separator": ","}),
            "settings.thousands_separator",
        ),
    ],
)
def test_malformed_pack_config(
    demo_pack: Path, edit: Edit, change: Change, field: str
) -> None:
    edit("pack.yaml", change)
    with pytest.raises(ContentPackError, match=r"^pack\.yaml: ") as info:
        load_pack_config(demo_pack)
    assert field in str(info.value)
