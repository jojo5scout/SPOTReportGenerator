"""Numbers of tables and figures, assigned by key (architecture section 10).

Main tables and figures are numbered in order of appearance, each with its own counter
(``1``, ``2``, ...). Tables of an appendix get the appendix letter as prefix and their
own counter (``tab(key, appendix="E")`` gives ``E1``, ``E2``, ...). The fixed numbers
``A1`` to ``A5`` are written in the template and never pass through here. The functions
return the number only (``4``, ``E3``); words such as "Tabelle" are report text.

References may point forward (a sentence in chapter 4 names a table of appendix E), so a
template is rendered twice (``render_two_pass`` in ``render/environment.py``):

1. *collect*: definitions (``table``, ``figure``) are counted in order of appearance and
   their keys recorded; references return a placeholder; the output is discarded.
2. *print*: definitions return the same numbers again (and must, otherwise the template
   is not deterministic and an error is raised); references are looked up in the keys of
   the first pass.

Outside the two passes (*live* mode, the initial state) a definition registers itself
and a reference works only for a key defined earlier. That is enough to render a single
macro in a test.

The state belongs to one :class:`Numbering` instance, which a ``ReportEnvironment``
owns; there is no module-level state. An environment is not meant to render two reports
at the same time.
"""

from __future__ import annotations

from enum import Enum

__all__ = ["Numbering", "NumberingError"]


class NumberingError(ValueError):
    """A key is used twice, a reference points to an unknown key, or a pass differs."""


class _Mode(Enum):
    LIVE = "live"
    COLLECT = "collect"
    PRINT = "print"


_PLACEHOLDER = "?"


class Numbering:
    """Counters and key registry for tables and figures of one report."""

    def __init__(self) -> None:
        self._mode = _Mode.LIVE
        self._registry: dict[str, dict[str, str]] = {"table": {}, "figure": {}}
        self._counters: dict[tuple[str, str], int] = {}
        self._defined: dict[str, set[str]] = {"table": set(), "figure": set()}

    # -- passes ------------------------------------------------------------------

    def reset(self) -> None:
        """Forget everything and return to live mode."""
        self._mode = _Mode.LIVE
        self._registry = {"table": {}, "figure": {}}
        self._restart_counters()

    def begin_collect(self) -> None:
        """Start the first pass: forget all keys and count from the start."""
        self._mode = _Mode.COLLECT
        self._registry = {"table": {}, "figure": {}}
        self._restart_counters()

    def begin_print(self) -> None:
        """Start the second pass: keep the collected keys, count from the start."""
        self._mode = _Mode.PRINT
        self._restart_counters()

    def _restart_counters(self) -> None:
        self._counters = {}
        self._defined = {"table": set(), "figure": set()}

    # -- definitions ---------------------------------------------------------------

    def table(self, key: str | None = None, appendix: str | None = None) -> str:
        """Number of the table defined here.

        ``key`` identifies the table for references (``None``: a table that is never
        referenced). ``appendix`` is the prefix of an appendix table counter (``"E"``).
        """
        if appendix is not None and not appendix.isalpha():
            raise NumberingError(
                f"appendix must be a letter prefix such as 'E', got {appendix!r}"
            )
        return self._define("table", key, appendix or "")

    def figure(self, key: str | None = None) -> str:
        """Number of the figure defined here (main figures only)."""
        return self._define("figure", key, "")

    def _define(self, kind: str, key: str | None, prefix: str) -> str:
        counter = (kind, prefix)
        self._counters[counter] = self._counters.get(counter, 0) + 1
        number = f"{prefix}{self._counters[counter]}"
        if key is None:
            return number
        _check_key(kind, key)
        if key in self._defined[kind]:
            raise NumberingError(f"duplicate {kind} key {key!r}")
        self._defined[kind].add(key)
        known = self._registry[kind].get(key)
        if self._mode is _Mode.PRINT:
            if known != number:
                raise NumberingError(
                    f"{kind} key {key!r} got number {number} in the second pass "
                    f"but {known} in the first: the template is not deterministic"
                )
        else:
            self._registry[kind][key] = number
        return number

    # -- references ----------------------------------------------------------------

    def table_ref(self, key: str) -> str:
        """Number of the table with ``key``, wherever it is defined."""
        return self._ref("table", key)

    def figure_ref(self, key: str) -> str:
        """Number of the figure with ``key``, wherever it is defined."""
        return self._ref("figure", key)

    def _ref(self, kind: str, key: str) -> str:
        _check_key(kind, key)
        if self._mode is _Mode.COLLECT:
            return _PLACEHOLDER
        try:
            return self._registry[kind][key]
        except KeyError:
            raise NumberingError(f"reference to unknown {kind} key {key!r}") from None


def _check_key(kind: str, key: object) -> None:
    if not isinstance(key, str) or not key:
        raise NumberingError(f"a {kind} key must be a non-empty string, got {key!r}")
