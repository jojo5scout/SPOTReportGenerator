"""Field-level validation shared by the YAML loaders.

:class:`FieldChecker` raises the error class it was created with. Messages start
with the file name, then the field path (``waves.2026.enrolment.Gym1``,
``categories[0].key``) and say what is wrong; they never contain a value from the
file. Only the structural key names of the schema may be named. With
``name_unknown_keys=False`` (wishes file) an unexpected key is reported by count only,
because there a key could carry free text.

:func:`load_yaml` reads a file with ``yaml.safe_load`` and rejects duplicate mapping
keys. YAML parser messages quote the file and are therefore never passed on; only the
line number is.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml

__all__ = ["FieldChecker", "load_yaml"]


class _DuplicateKeyError(yaml.YAMLError):
    def __init__(self, line: int) -> None:
        super().__init__()
        self.line = line


class _UniqueKeyLoader(yaml.SafeLoader):
    """``SafeLoader`` that rejects a mapping with a repeated key."""

    def construct_mapping(
        self, node: yaml.MappingNode, deep: bool = False
    ) -> dict[Any, Any]:
        seen: set[object] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)
            try:
                if key in seen:
                    raise _DuplicateKeyError(key_node.start_mark.line + 1)
                seen.add(key)
            except TypeError:  # unhashable key; the base class reports it
                break
        return super().construct_mapping(node, deep)


def load_yaml[E: ValueError](path: str | Path, error: type[E]) -> object:
    """Parse a YAML file; problems raise ``error`` without quoting file content."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise error(f"{path.name}: cannot read the file") from None
    try:
        return yaml.load(text, Loader=_UniqueKeyLoader)
    except _DuplicateKeyError as exc:
        raise error(f"{path.name}: has a repeated key (line {exc.line})") from None
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (line {mark.line + 1})" if mark is not None else ""
        raise error(f"{path.name}: is not valid YAML{where}") from None


class FieldChecker[E: ValueError]:
    """Validators bound to one file name and one error class."""

    def __init__(
        self, file_name: str, error: type[E], *, name_unknown_keys: bool = True
    ) -> None:
        self.file_name = file_name
        self._error = error
        self._name_unknown_keys = name_unknown_keys

    def fail(self, where: str, problem: str) -> E:
        """The error to raise: ``<file>: <where> <problem>``; ``where`` may be empty."""
        subject = where or "the document"
        return self._error(f"{self.file_name}: {subject} {problem}")

    def mapping(
        self,
        value: object,
        where: str,
        required: Iterable[str] = (),
        optional: Iterable[str] = (),
    ) -> Mapping[str, Any]:
        """A mapping with exactly the given keys (``required`` must all be present)."""
        if not isinstance(value, dict):
            raise self.fail(where, "must be a mapping")
        required = tuple(required)
        allowed = set(required) | set(optional)
        unknown = [key for key in value if key not in allowed]
        if unknown:
            if self._name_unknown_keys:
                names = sorted(str(key) for key in unknown)
                raise self.fail(where, f"has unknown keys: {names}")
            raise self.fail(where, f"has {len(unknown)} unknown key(s)")
        missing = [key for key in required if key not in value]
        if missing:
            names = [self.join(where, key) for key in missing]
            raise self.fail("", f"is missing required fields: {names}")
        return value

    def table(self, value: object, where: str) -> Mapping[str, Any]:
        """A non-empty mapping whose keys are strings (the keys are not checked)."""
        if not isinstance(value, dict) or not value:
            raise self.fail(where, "must be a non-empty mapping")
        for key in value:
            if not isinstance(key, str) or not key.strip():
                raise self.fail(where, "must have non-empty text keys")
        return value

    def sequence(self, value: object, where: str) -> list[Any]:
        if not isinstance(value, list):
            raise self.fail(where, "must be a list")
        return value

    def text(self, value: object, where: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise self.fail(where, "must be a non-empty string")
        return value

    def optional_text(self, value: object, where: str) -> str | None:
        return None if value is None else self.text(value, where)

    def integer(self, value: object, where: str, minimum: int | None = None) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise self.fail(where, "must be an integer")
        if minimum is not None and value < minimum:
            if minimum == 0:
                raise self.fail(where, "must not be negative")
            raise self.fail(where, f"must be at least {minimum}")
        return value

    def number(self, value: object, where: str) -> float:
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise self.fail(where, "must be a number")
        if value != value or value in (float("inf"), float("-inf")):
            raise self.fail(where, "must be a finite number")
        return value

    def pattern(self, value: object, where: str, pattern: re.Pattern[str]) -> str:
        text = self.text(value, where)
        if not pattern.fullmatch(text):
            raise self.fail(where, "has an invalid form")
        return text

    def file_name_field(self, value: object, where: str) -> str:
        """A bare file name without a directory part."""
        name = self.text(value, where)
        if "/" in name or "\\" in name or name in {".", ".."} or name.startswith("."):
            raise self.fail(where, "must be a plain file name without a directory")
        return name

    @staticmethod
    def join(where: str, key: object) -> str:
        return f"{where}.{key}" if where else str(key)
