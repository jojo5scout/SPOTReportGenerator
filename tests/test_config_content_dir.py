"""``config.content_dir``: ``SPOT_CONTENT_DIR``, else ``./content`` (R28)."""

from __future__ import annotations

from pathlib import Path

from spot_report import config


def test_content_dir_from_the_environment() -> None:
    assert config.content_dir({"SPOT_CONTENT_DIR": "/some/pack"}) == Path("/some/pack")


def test_content_dir_defaults_to_content_in_the_working_directory() -> None:
    assert config.content_dir({}) == Path("content")
    assert config.content_dir({"SPOT_CONTENT_DIR": "  "}) == Path("content")
