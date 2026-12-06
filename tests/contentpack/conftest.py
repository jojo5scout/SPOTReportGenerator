"""Fixtures: a writable copy of the demo content pack and a YAML editing helper."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

DEMO_PACK = Path(__file__).resolve().parents[2] / "examples" / "content-demo"

Change = Callable[[Any], object]
Edit = Callable[[str, Change], None]
Rewrite = Callable[[str, object], None]


@pytest.fixture
def demo_pack(tmp_path: Path) -> Path:
    """A copy of ``examples/content-demo`` that a test may modify."""
    target = tmp_path / "pack"
    shutil.copytree(DEMO_PACK, target)
    return target


@pytest.fixture
def edit(demo_pack: Path) -> Edit:
    """``edit("schools/demo.yaml", fn)`` loads the YAML, applies ``fn`` and saves.

    ``fn`` mutates the loaded document in place; its return value is ignored.
    """

    def apply(relative: str, change: Change) -> None:
        path = demo_pack / relative
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        change(document)
        path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")

    return apply


@pytest.fixture
def rewrite(demo_pack: Path) -> Rewrite:
    """``rewrite("cantons/x.yaml", document)`` replaces the whole file."""

    def apply(relative: str, document: object) -> None:
        text = yaml.safe_dump(document, allow_unicode=True)
        (demo_pack / relative).write_text(text, encoding="utf-8")

    return apply
