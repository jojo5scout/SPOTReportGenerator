"""``labels.yaml``: German labels of the report (answers, items, groups, wordings).

Architecture section 8, ADR 0005 appendix A.5. The loader checks the structure, never
the wording. Top-level sections (all required unless marked optional)::

    LEVELS:                  # code table; codes exactly Gym1, Gym2, Gym3, Gym4 in order
      Gym1: <label>
    SIPHQ: {<code>: <label>}            # code tables: non-empty, string keys and values
    PHQ9_ANSWERS: {<code>: <label>}
    DIAGQ1: {<code>: <label>}
    HELP_DATIVE: {<code>: <label>}      # dative wording per help source code
    FEHLTAGQ1:                          # per questionnaire version a code table
      "2026.2": {<code>: <label>}
    SBI_ITEMS_SHORT:                    # list, in item order
      - {short: <string>, subscale: <string>}
    STIG_ITEMS:                         # list; pos is 1, 2, 3, ... (unique)
      - pos: <integer >= 1>
        topic: <string>
        text: <string>                  # may contain {SCHULPSYCHOLOGIE_ITEMTEXT}
        anchors: <string>
        compare:                        # sentences with the placeholders {A} and {B}
          higher: <string>
          similar: <string>
          lower: <string>
    help_groups:                        # list, in display order
      - key: <string>                   # unique
        label: <string>
        options: [<code>, ...]          # at least one
    WISH_CATEGORIES:                    # per category key of the wishes file
      <key>: {label: <string>, meaning: <string>}
    SHARE_BANDS:                        # verbal share bands (rule D)
      <band key>: {text: <string>, verb: <string>}

Further top-level sections are allowed (the template may use more label groups); they
must consist of mappings, lists and strings only, and are kept unchanged in
``Labels.other``. YAML reads unquoted ``yes``, ``no``, ``on``, ``off`` and numbers as
non-strings: quote such keys and values. Keys of the wish categories must be those the
wishes file uses; whether they match is not checked here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.fields import FieldChecker, load_yaml
from spot_report.contentpack.school import LEVELS

__all__ = [
    "HelpGroup",
    "Labels",
    "SbiItem",
    "StigItem",
    "WishCategoryLabel",
    "load_labels",
]

FILE_NAME = "labels.yaml"
CODE_TABLES = ("SIPHQ", "PHQ9_ANSWERS", "DIAGQ1", "HELP_DATIVE")
KNOWN_SECTIONS = (
    "LEVELS",
    *CODE_TABLES,
    "FEHLTAGQ1",
    "SBI_ITEMS_SHORT",
    "STIG_ITEMS",
    "help_groups",
    "WISH_CATEGORIES",
    "SHARE_BANDS",
)
COMPARE_KEYS = ("higher", "similar", "lower")


@dataclass(frozen=True)
class SbiItem:
    short: str
    subscale: str


@dataclass(frozen=True)
class StigItem:
    pos: int
    topic: str
    text: str
    anchors: str
    compare: Mapping[str, str]


@dataclass(frozen=True)
class HelpGroup:
    key: str
    label: str
    options: tuple[str, ...]


@dataclass(frozen=True)
class WishCategoryLabel:
    label: str
    meaning: str


@dataclass(frozen=True)
class Labels:
    levels: Mapping[str, str]
    siphq: Mapping[str, str]
    phq9_answers: Mapping[str, str]
    diagq1: Mapping[str, str]
    help_dative: Mapping[str, str]
    fehltagq1: Mapping[str, Mapping[str, str]]
    sbi_items_short: tuple[SbiItem, ...]
    stig_items: tuple[StigItem, ...]
    help_groups: tuple[HelpGroup, ...]
    wish_categories: Mapping[str, WishCategoryLabel]
    share_bands: Mapping[str, Mapping[str, str]]
    other: Mapping[str, Any]

    def __getattr__(self, name: str) -> object:
        """A section by its ``labels.yaml`` name (``labels.LEVELS``, ``labels.REPORT``).

        The report template addresses sections by their file names in upper case; a
        known section maps to its field (``LEVELS`` -> ``levels``), any other to
        :attr:`other`. Only called for names that are not attributes.
        """
        if name.startswith("_") or not name.isupper():
            raise AttributeError(name)
        field = name.lower()
        if field in self.__dataclass_fields__:
            return getattr(self, field)
        if name in self.other:
            return self.other[name]
        raise AttributeError(name)


def load_labels(pack_dir: str | Path) -> Labels:
    """Read and validate ``<pack_dir>/labels.yaml``."""
    check = FieldChecker(FILE_NAME, ContentPackError)
    data = load_yaml(Path(pack_dir) / FILE_NAME, ContentPackError)
    if not isinstance(data, dict):
        raise check.fail("", "must be a mapping")
    missing = [name for name in KNOWN_SECTIONS if name not in data]
    if missing:
        raise check.fail("", f"is missing required sections: {missing}")
    levels = _code_table(check, data["LEVELS"], "LEVELS")
    if tuple(levels) != LEVELS:
        raise check.fail("LEVELS", f"must have exactly the codes {list(LEVELS)}")
    tables = {name: _code_table(check, data[name], name) for name in CODE_TABLES}
    others = {
        str(key): _plain_tree(check, value, str(key))
        for key, value in data.items()
        if key not in KNOWN_SECTIONS
    }
    return Labels(
        levels=levels,
        siphq=tables["SIPHQ"],
        phq9_answers=tables["PHQ9_ANSWERS"],
        diagq1=tables["DIAGQ1"],
        help_dative=tables["HELP_DATIVE"],
        fehltagq1=_per_version(check, data["FEHLTAGQ1"]),
        sbi_items_short=_sbi_items(check, data["SBI_ITEMS_SHORT"]),
        stig_items=_stig_items(check, data["STIG_ITEMS"]),
        help_groups=_help_groups(check, data["help_groups"]),
        wish_categories=_wish_categories(check, data["WISH_CATEGORIES"]),
        share_bands=_share_bands(check, data["SHARE_BANDS"]),
        other=others,
    )


def _code_table(
    check: FieldChecker[ContentPackError], raw: object, where: str
) -> dict[str, str]:
    table = check.table(raw, where)
    return {key: check.text(value, f"{where}.{key}") for key, value in table.items()}


def _per_version(
    check: FieldChecker[ContentPackError], raw: object
) -> dict[str, dict[str, str]]:
    where = "FEHLTAGQ1"
    versions = check.table(raw, where)
    return {
        version: _code_table(check, table, f"{where}.{version}")
        for version, table in versions.items()
    }


def _sbi_items(
    check: FieldChecker[ContentPackError], raw: object
) -> tuple[SbiItem, ...]:
    where = "SBI_ITEMS_SHORT"
    entries = check.sequence(raw, where)
    if not entries:
        raise check.fail(where, "must not be empty")
    items = []
    for index, entry in enumerate(entries):
        at = f"{where}[{index}]"
        fields = check.mapping(entry, at, required=("short", "subscale"))
        items.append(
            SbiItem(
                short=check.text(fields["short"], f"{at}.short"),
                subscale=check.text(fields["subscale"], f"{at}.subscale"),
            )
        )
    return tuple(items)


def _stig_items(
    check: FieldChecker[ContentPackError], raw: object
) -> tuple[StigItem, ...]:
    where = "STIG_ITEMS"
    entries = check.sequence(raw, where)
    if not entries:
        raise check.fail(where, "must not be empty")
    items = []
    seen: set[int] = set()
    for index, entry in enumerate(entries):
        at = f"{where}[{index}]"
        fields = check.mapping(
            entry, at, required=("pos", "topic", "text", "anchors", "compare")
        )
        pos = check.integer(fields["pos"], f"{at}.pos", 1)
        if pos in seen:
            raise check.fail(f"{at}.pos", "repeats the position of an earlier item")
        seen.add(pos)
        compare = check.mapping(fields["compare"], f"{at}.compare", COMPARE_KEYS)
        items.append(
            StigItem(
                pos=pos,
                topic=check.text(fields["topic"], f"{at}.topic"),
                text=check.text(fields["text"], f"{at}.text"),
                anchors=check.text(fields["anchors"], f"{at}.anchors"),
                compare={
                    key: check.text(compare[key], f"{at}.compare.{key}")
                    for key in COMPARE_KEYS
                },
            )
        )
    return tuple(items)


def _help_groups(
    check: FieldChecker[ContentPackError], raw: object
) -> tuple[HelpGroup, ...]:
    where = "help_groups"
    entries = check.sequence(raw, where)
    if not entries:
        raise check.fail(where, "must not be empty")
    groups = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        at = f"{where}[{index}]"
        fields = check.mapping(entry, at, required=("key", "label", "options"))
        key = check.text(fields["key"], f"{at}.key")
        if key in seen:
            raise check.fail(f"{at}.key", "repeats the key of an earlier group")
        seen.add(key)
        options = check.sequence(fields["options"], f"{at}.options")
        if not options:
            raise check.fail(f"{at}.options", "must not be empty")
        groups.append(
            HelpGroup(
                key=key,
                label=check.text(fields["label"], f"{at}.label"),
                options=tuple(
                    check.text(option, f"{at}.options[{i}]")
                    for i, option in enumerate(options)
                ),
            )
        )
    return tuple(groups)


def _wish_categories(
    check: FieldChecker[ContentPackError], raw: object
) -> dict[str, WishCategoryLabel]:
    where = "WISH_CATEGORIES"
    table = check.table(raw, where)
    result = {}
    for key, entry in table.items():
        at = f"{where}.{key}"
        fields = check.mapping(entry, at, required=("label", "meaning"))
        result[key] = WishCategoryLabel(
            label=check.text(fields["label"], f"{at}.label"),
            meaning=check.text(fields["meaning"], f"{at}.meaning"),
        )
    return result


def _share_bands(
    check: FieldChecker[ContentPackError], raw: object
) -> dict[str, dict[str, str]]:
    where = "SHARE_BANDS"
    table = check.table(raw, where)
    result = {}
    for key, entry in table.items():
        at = f"{where}.{key}"
        fields = check.mapping(entry, at, required=("text", "verb"))
        result[key] = {
            "text": check.text(fields["text"], f"{at}.text"),
            "verb": check.text(fields["verb"], f"{at}.verb"),
        }
    return result


def _plain_tree(
    check: FieldChecker[ContentPackError], value: object, where: str
) -> object:
    """Accept mappings with text keys, lists and strings; reject anything else."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in value:
            if not isinstance(key, str):
                raise check.fail(where, "must have text keys")
        return {
            key: _plain_tree(check, item, f"{where}.{key}")
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [
            _plain_tree(check, item, f"{where}[{index}]")
            for index, item in enumerate(value)
        ]
    raise check.fail(where, "may contain only mappings, lists and strings")
