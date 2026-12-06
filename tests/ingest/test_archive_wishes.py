"""The archive copies the wishes file named in the manifest (D13 amended, R28)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from spot_report.ingest import ArchiveError, archive_bundle, load_manifest, path_segment
from tests.conftest import FIXTURE_CSV, manifest_dict

DEMO_WISHES = Path(__file__).resolve().parents[2] / "examples/content-demo/wishes.yaml"


def make_bundle(base: Path, *, with_file: bool = True) -> Path:
    bundle = base / "bundle"
    bundle.mkdir()
    manifest = manifest_dict(wishes={"file": "wishes.yaml"})
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    shutil.copyfile(FIXTURE_CSV, bundle / "responses.csv")
    if with_file:
        shutil.copyfile(DEMO_WISHES, bundle / "wishes.yaml")
    (bundle / "freetext.csv").write_text("free text answers", encoding="utf-8")
    return bundle


def test_the_wishes_file_is_archived_byte_for_byte(tmp_path: Path) -> None:
    bundle = make_bundle(tmp_path)
    copy = archive_bundle(
        bundle, load_manifest(bundle / "manifest.json"), tmp_path / "archive"
    )
    assert sorted(p.name for p in copy.iterdir()) == [
        "manifest.json",
        "responses.csv",
        "wishes.yaml",
    ]
    assert (copy / "wishes.yaml").read_bytes() == DEMO_WISHES.read_bytes()


def test_a_missing_wishes_file_is_an_error_and_writes_nothing(tmp_path: Path) -> None:
    bundle = make_bundle(tmp_path, with_file=False)
    root = tmp_path / "archive"
    with pytest.raises(ArchiveError, match=r"wishes\.file"):
        archive_bundle(bundle, load_manifest(bundle / "manifest.json"), root)
    assert not root.exists()


@pytest.mark.parametrize("value", ["demo", "2026", "2026-27-2", "a.b_c"])
def test_path_segment_accepts_ordinary_names(value: str) -> None:
    assert path_segment(value, "school.id") == value


@pytest.mark.parametrize("value", ["..", "a/b", ".hidden", "x" * 101])
def test_path_segment_rejects_unsafe_names_without_echoing_them(value: str) -> None:
    with pytest.raises(ArchiveError) as excinfo:
        path_segment(value, "school.id")
    assert "school.id" in str(excinfo.value)
    assert value not in str(excinfo.value)
