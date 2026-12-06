"""Settings read from the environment.

Functions take the environment as a mapping (``os.environ`` in production, a plain
dict in tests), so there is no global state. What a command does when a setting is
absent is decided by the command, not here.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

ARCHIVE_DIR_VAR = "SPOT_ARCHIVE_DIR"
STORE_VAR = "SPOT_STORE"
CONTENT_DIR_VAR = "SPOT_CONTENT_DIR"
DEFAULT_CONTENT_DIR = Path("content")


def archive_dir(env: Mapping[str, str]) -> Path | None:
    """The bundle archive root from ``SPOT_ARCHIVE_DIR``; ``None`` if unset or empty."""
    value = env.get(ARCHIVE_DIR_VAR, "").strip()
    return Path(value) if value else None


def store_path(env: Mapping[str, str]) -> Path | None:
    """The snapshot store file from ``SPOT_STORE``; ``None`` if unset or empty."""
    value = env.get(STORE_VAR, "").strip()
    return Path(value) if value else None


def content_dir(env: Mapping[str, str]) -> Path:
    """The content pack directory: ``SPOT_CONTENT_DIR``, else ``./content``.

    Unlike the archive and the store, the content pack has a default location
    (architecture section 8). Whether the directory exists is checked by the loaders.
    """
    value = env.get(CONTENT_DIR_VAR, "").strip()
    return Path(value) if value else DEFAULT_CONTENT_DIR
