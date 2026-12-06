"""The demo content pack loads, and every loader reports a missing or broken file."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.contentpack import (
    LEVELS,
    ContentPackError,
    load_canton_config,
    load_labels,
    load_pack_config,
    load_references,
    load_school_config,
)
from spot_report.ingest import load_wishes


def test_demo_pack_loads(demo_pack: Path) -> None:
    pack = load_pack_config(demo_pack)
    assert pack.contact.email.endswith("@example.org")
    assert pack.logo is not None
    assert pack.logo.is_file()

    school = load_school_config(demo_pack, "demo")
    canton = load_canton_config(demo_pack, school.canton)
    assert canton.specialist_services
    wave = school.wave("2026")
    assert tuple(wave.enrolment) == LEVELS
    assert wave.enrolment_total == 340

    labels = load_labels(demo_pack)
    assert tuple(labels.levels) == LEVELS
    assert len(labels.stig_items) == 5

    references = load_references(demo_pack)
    assert references.ref
    assert references.appendix_rows[1].value_text is None

    wishes = load_wishes(demo_pack / "wishes.yaml", yes_count=20)
    # Every wish category of the demo wishes file has a label.
    assert {c.key for c in wishes.categories} <= set(labels.wish_categories)


@pytest.mark.parametrize(
    ("loader", "file_name"),
    [
        (load_pack_config, "pack.yaml"),
        (load_labels, "labels.yaml"),
        (load_references, "references.yaml"),
    ],
)
def test_missing_file_names_the_file(
    demo_pack: Path, loader: object, file_name: str
) -> None:
    (demo_pack / file_name).unlink()
    with pytest.raises(ContentPackError, match=file_name):
        loader(demo_pack)  # type: ignore[operator]


@pytest.mark.parametrize(
    ("loader", "file_name"),
    [
        (load_pack_config, "pack.yaml"),
        (load_labels, "labels.yaml"),
        (load_references, "references.yaml"),
    ],
)
@pytest.mark.parametrize(
    "content", ["a: [unclosed", "a: 1\na: 2\n", "- just\n- a list\n", ""]
)
def test_broken_yaml_names_the_file(
    demo_pack: Path, loader: object, file_name: str, content: str
) -> None:
    (demo_pack / file_name).write_text(content, encoding="utf-8")
    with pytest.raises(ContentPackError, match=file_name):
        loader(demo_pack)  # type: ignore[operator]


def test_yaml_error_does_not_quote_the_file(demo_pack: Path) -> None:
    (demo_pack / "pack.yaml").write_text("secret_value: [unclosed", encoding="utf-8")
    with pytest.raises(ContentPackError) as info:
        load_pack_config(demo_pack)
    assert "secret_value" not in str(info.value)
    assert "line" in str(info.value)


def test_duplicate_key_reports_line_not_key(demo_pack: Path) -> None:
    (demo_pack / "pack.yaml").write_text("x_key: 1\nx_key: 2\n", encoding="utf-8")
    with pytest.raises(ContentPackError, match=r"repeated key \(line 2\)") as info:
        load_pack_config(demo_pack)
    assert "x_key" not in str(info.value)
