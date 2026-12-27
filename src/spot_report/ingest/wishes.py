"""The wishes file of the input bundle (architecture section 8, ADR 0005 §3.17).

SPOT's manual review of the free-text answers to ``ANGE2`` (D14) produces one
``wishes.yaml`` per wave. The program reads only this file, never the free text. The
file holds paraphrased examples only and never original answers.

Schema (all keys required)::

    schema_version: 1
    persons_with_text: <integer >= 0>    # persons who wrote a text
    mentions_total: <integer >= 0>       # mentions over all categories
    categories:                          # list, may be empty
      - key: <string>                    # unique; the key of WISH_CATEGORIES in
                                         # labels.yaml
        mentions: <integer >= 0>
        examples: [<string>, ...]        # paraphrased; may be empty

The order of the categories matters: the report shows those with 1 to 4 mentions as
``<5`` in the order of the file (ADR 0006). Write them in a fixed order, the same for
every school, not sorted by their number of mentions.

Checks: types, non-negative integers, unique category keys, ``mentions_total`` equal
to the sum of the categories' ``mentions`` and at least ``persons_with_text`` (every
person with a text has at least one mention; decided by Johannes on 2026-12-07),
(:func:`check_against_yes_answers`) ``persons_with_text`` at most the number of yes
answers to ``ANGE1`` (the follow-up text question is shown only after a yes and is not
mandatory), and (:func:`check_category_keys`) every category key known to
``WISH_CATEGORIES`` of ``labels.yaml``. The caller counts the yes answers from the
responses and passes the known keys; this module never reads responses or labels.

Messages name the file, the field path (``categories[2].mentions``) and counts. They
never contain a category key, an example or any other value from the file, and an
unexpected key is reported by count only.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.fields import FieldChecker, load_yaml
from spot_report.metrics.wishes import SUGGESTION_QUESTION

__all__ = [
    "SUPPORTED_SCHEMA_VERSION",
    "WishCategory",
    "Wishes",
    "WishesError",
    "check_against_yes_answers",
    "check_category_keys",
    "load_wishes",
    "parse_wishes",
]

SUPPORTED_SCHEMA_VERSION = 1


class WishesError(ValueError):
    """The wishes file is unreadable, malformed or inconsistent."""


@dataclass(frozen=True)
class WishCategory:
    key: str
    mentions: int
    examples: tuple[str, ...]


@dataclass(frozen=True)
class Wishes:
    persons_with_text: int
    mentions_total: int
    categories: tuple[WishCategory, ...]
    schema_version: int = SUPPORTED_SCHEMA_VERSION


def load_wishes(path: str | Path, *, yes_count: int | None = None) -> Wishes:
    """Read and validate a wishes file.

    With ``yes_count`` (the number of yes answers to ``ANGE1``) the file is also
    checked against it (:func:`check_against_yes_answers`).
    """
    path = Path(path)
    data = load_yaml(path, WishesError)
    wishes = parse_wishes(data, file_name=path.name)
    if yes_count is not None:
        check_against_yes_answers(wishes, yes_count, file_name=path.name)
    return wishes


def parse_wishes(data: object, *, file_name: str = "wishes.yaml") -> Wishes:
    """Validate a parsed wishes document and build :class:`Wishes`."""
    check = FieldChecker(file_name, WishesError, name_unknown_keys=False)
    top = check.mapping(
        data,
        "",
        required=(
            "schema_version",
            "persons_with_text",
            "mentions_total",
            "categories",
        ),
    )
    version = check.integer(top["schema_version"], "schema_version")
    if version != SUPPORTED_SCHEMA_VERSION:
        raise check.fail(
            "schema_version",
            f"is not supported (supported: {SUPPORTED_SCHEMA_VERSION})",
        )
    persons = check.integer(top["persons_with_text"], "persons_with_text", 0)
    total = check.integer(top["mentions_total"], "mentions_total", 0)
    categories = tuple(_categories(check, top["categories"]))
    summed = sum(category.mentions for category in categories)
    if summed != total:
        raise check.fail(
            "mentions_total",
            f"({total}) must equal the sum of the categories' mentions ({summed})",
        )
    if total < persons:
        raise check.fail(
            "mentions_total",
            f"({total}) must be at least persons_with_text ({persons})",
        )
    return Wishes(
        schema_version=version,
        persons_with_text=persons,
        mentions_total=total,
        categories=categories,
    )


def _categories(check: FieldChecker[WishesError], raw: object) -> list[WishCategory]:
    result: list[WishCategory] = []
    first_index: dict[str, int] = {}
    for index, entry in enumerate(check.sequence(raw, "categories")):
        at = f"categories[{index}]"
        fields = check.mapping(entry, at, required=("key", "mentions", "examples"))
        key = check.text(fields["key"], f"{at}.key")
        if key in first_index:
            raise check.fail(
                f"{at}.key", f"repeats the key of categories[{first_index[key]}]"
            )
        first_index[key] = index
        examples = check.sequence(fields["examples"], f"{at}.examples")
        result.append(
            WishCategory(
                key=key,
                mentions=check.integer(fields["mentions"], f"{at}.mentions", 0),
                examples=tuple(
                    check.text(example, f"{at}.examples[{i}]")
                    for i, example in enumerate(examples)
                ),
            )
        )
    return result


def check_against_yes_answers(
    wishes: Wishes, yes_count: int, *, file_name: str = "wishes.yaml"
) -> None:
    """Raise :class:`WishesError` if more persons wrote a text than answered yes."""
    if isinstance(yes_count, bool) or yes_count < 0:
        raise ValueError("yes_count must be a non-negative integer")
    if wishes.persons_with_text > yes_count:
        raise WishesError(
            f"{file_name}: persons_with_text ({wishes.persons_with_text}) is greater "
            f"than the number of yes answers to {SUGGESTION_QUESTION} ({yes_count})"
        )


def check_category_keys(
    wishes: Wishes, known: Iterable[str], *, file_name: str = "wishes.yaml"
) -> None:
    """Raise :class:`WishesError` if a category key is not in ``known``.

    ``known`` are the keys of ``WISH_CATEGORIES`` in ``labels.yaml``. The message names
    the positions of the unknown keys and their number, never a key.
    """
    allowed = set(known)
    unknown = [
        f"categories[{index}].key"
        for index, category in enumerate(wishes.categories)
        if category.key not in allowed
    ]
    if unknown:
        raise WishesError(
            f"{file_name}: {len(unknown)} category key(s) have no entry in "
            f"WISH_CATEGORIES of labels.yaml: {', '.join(unknown)}"
        )
