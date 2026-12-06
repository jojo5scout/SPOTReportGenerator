"""``references.yaml``: reference values, rows of table A1 and the bibliography.

Architecture section 8, ADR 0005 appendix A.5. It is the only source of reference values
and citations used by the templates, table A1 and the bibliography. Reference values
never appear in this repository; the demo file holds artificial placeholders only. The
loader checks the structure, never the numbers or the wording.

Schema (all keys required unless marked optional)::

    ref:                                 # at least one entry
      <key>:                             # a reference group, e.g. one study
        <field>: <number>                # at least one field; integers or decimals
    appendix_rows:                       # list, one entry per row of table A1, in order
      - metric: <string>
        citation_short: <string>
        value_text: <string>             # optional or null (a row without a value)
        population: <string>             # optional or null
        year: <string or integer>        # optional or null
        limitation: <string>             # optional or null
    bibliography:                        # at least one section, in display order
      <section name>:                    # a list, may be empty
        - key: <string>                  # unique over the whole file
          citation: <string>             # the full reference

The values of ``ref`` are reached from templates as ``ref.<key>.<field>``; the section
names are those the template passes to ``bibliography``. Whether every value shown in
the report has a row in table A1 and an entry in the bibliography is not checked here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.fields import FieldChecker, load_yaml

__all__ = ["AppendixRow", "BibliographyEntry", "References", "load_references"]

FILE_NAME = "references.yaml"


@dataclass(frozen=True)
class AppendixRow:
    metric: str
    citation_short: str
    value_text: str | None = None
    population: str | None = None
    year: str | None = None
    limitation: str | None = None


@dataclass(frozen=True)
class BibliographyEntry:
    key: str
    citation: str


@dataclass(frozen=True)
class References:
    ref: Mapping[str, Mapping[str, float]]
    appendix_rows: tuple[AppendixRow, ...]
    bibliography: Mapping[str, tuple[BibliographyEntry, ...]]


def load_references(pack_dir: str | Path) -> References:
    """Read and validate ``<pack_dir>/references.yaml``."""
    check = FieldChecker(FILE_NAME, ContentPackError)
    top = check.mapping(
        load_yaml(Path(pack_dir) / FILE_NAME, ContentPackError),
        "",
        required=("ref", "appendix_rows", "bibliography"),
    )
    return References(
        ref=_ref(check, top["ref"]),
        appendix_rows=_rows(check, top["appendix_rows"]),
        bibliography=_bibliography(check, top["bibliography"]),
    )


def _ref(
    check: FieldChecker[ContentPackError], raw: object
) -> dict[str, dict[str, float]]:
    where = "ref"
    groups = check.table(raw, where)
    result = {}
    for key, group in groups.items():
        at = f"{where}.{key}"
        fields = check.table(group, at)
        result[key] = {
            name: check.number(value, f"{at}.{name}") for name, value in fields.items()
        }
    return result


def _rows(
    check: FieldChecker[ContentPackError], raw: object
) -> tuple[AppendixRow, ...]:
    where = "appendix_rows"
    rows = []
    for index, entry in enumerate(check.sequence(raw, where)):
        at = f"{where}[{index}]"
        fields = check.mapping(
            entry,
            at,
            required=("metric", "citation_short"),
            optional=("value_text", "population", "year", "limitation"),
        )
        year = fields.get("year")
        if isinstance(year, int) and not isinstance(year, bool):
            year = str(year)
        rows.append(
            AppendixRow(
                metric=check.text(fields["metric"], f"{at}.metric"),
                citation_short=check.text(
                    fields["citation_short"], f"{at}.citation_short"
                ),
                value_text=check.optional_text(
                    fields.get("value_text"), f"{at}.value_text"
                ),
                population=check.optional_text(
                    fields.get("population"), f"{at}.population"
                ),
                year=check.optional_text(year, f"{at}.year"),
                limitation=check.optional_text(
                    fields.get("limitation"), f"{at}.limitation"
                ),
            )
        )
    return tuple(rows)


def _bibliography(
    check: FieldChecker[ContentPackError], raw: object
) -> dict[str, tuple[BibliographyEntry, ...]]:
    where = "bibliography"
    sections = check.table(raw, where)
    seen: set[str] = set()
    result = {}
    for name, entries in sections.items():
        at = f"{where}.{name}"
        parsed = []
        for index, entry in enumerate(check.sequence(entries, at)):
            item = f"{at}[{index}]"
            fields = check.mapping(entry, item, required=("key", "citation"))
            key = check.text(fields["key"], f"{item}.key")
            if key in seen:
                raise check.fail(f"{item}.key", "repeats the key of an earlier entry")
            seen.add(key)
            parsed.append(
                BibliographyEntry(
                    key=key, citation=check.text(fields["citation"], f"{item}.citation")
                )
            )
        result[name] = tuple(parsed)
    return result
