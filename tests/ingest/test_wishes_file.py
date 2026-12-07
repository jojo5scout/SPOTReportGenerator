"""Wishes file: valid documents, every kind of invalid one, the check against ANGE1.

Messages must name file and field and must never contain a category key, an example or
another value from the file.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from spot_report.ingest import (
    WishesError,
    check_against_yes_answers,
    load_wishes,
    parse_wishes,
)
from spot_report.ingest.wishes import check_category_keys

DEMO_FILE = (
    Path(__file__).resolve().parents[2] / "examples" / "content-demo" / "wishes.yaml"
)

VALID: dict[str, Any] = {
    "schema_version": 1,
    "persons_with_text": 7,
    "mentions_total": 9,
    "categories": [
        {"key": "alpha", "mentions": 6, "examples": ["paraphrase one", "two"]},
        {"key": "beta", "mentions": 3, "examples": []},
    ],
}


def document(
    change: Callable[[dict[str, Any]], object] | None = None,
) -> dict[str, Any]:
    doc = copy.deepcopy(VALID)
    if change is not None:
        change(doc)
    return doc


def test_valid_document_is_parsed() -> None:
    wishes = parse_wishes(VALID)
    assert wishes.schema_version == 1
    assert wishes.persons_with_text == 7
    assert wishes.mentions_total == 9
    assert [c.key for c in wishes.categories] == ["alpha", "beta"]
    assert wishes.categories[0].examples == ("paraphrase one", "two")
    assert wishes.categories[1].examples == ()


def test_no_categories_with_zero_mentions_is_valid() -> None:
    doc = document(
        lambda d: d.update(persons_with_text=0, mentions_total=0, categories=[])
    )
    assert parse_wishes(doc).categories == ()


def test_demo_wishes_file_loads() -> None:
    wishes = load_wishes(DEMO_FILE, yes_count=20)
    assert wishes.mentions_total == sum(c.mentions for c in wishes.categories)


def test_wishes_are_immutable() -> None:
    wishes = parse_wishes(VALID)
    with pytest.raises(AttributeError):
        wishes.persons_with_text = 1  # type: ignore[misc]


SECRET = "SECRET-TEXT"

MALFORMED = [
    pytest.param(lambda d: d.pop("schema_version"), "schema_version", id="no-version"),
    pytest.param(lambda d: d.pop("categories"), "categories", id="no-categories"),
    pytest.param(
        lambda d: d.pop("persons_with_text"), "persons_with_text", id="no-persons"
    ),
    pytest.param(lambda d: d.pop("mentions_total"), "mentions_total", id="no-total"),
    pytest.param(
        lambda d: d.update(schema_version=2), "schema_version", id="version-2"
    ),
    pytest.param(
        lambda d: d.update(schema_version="1"), "schema_version", id="version-text"
    ),
    pytest.param(
        lambda d: d.update(persons_with_text=-1),
        "persons_with_text",
        id="negative-persons",
    ),
    pytest.param(
        lambda d: d.update(persons_with_text="7"),
        "persons_with_text",
        id="persons-text",
    ),
    pytest.param(
        lambda d: d.update(persons_with_text=2.5),
        "persons_with_text",
        id="persons-decimal",
    ),
    pytest.param(
        lambda d: d.update(persons_with_text=True),
        "persons_with_text",
        id="persons-bool",
    ),
    pytest.param(
        lambda d: d.update(mentions_total=-9), "mentions_total", id="negative-total"
    ),
    pytest.param(
        lambda d: d.update(mentions_total=10), "mentions_total", id="total-too-high"
    ),
    pytest.param(
        lambda d: d.update(mentions_total=8), "mentions_total", id="total-too-low"
    ),
    pytest.param(
        lambda d: d.update(categories="x"), "categories", id="categories-text"
    ),
    pytest.param(
        lambda d: d.update(categories={"a": 1}), "categories", id="categories-mapping"
    ),
    pytest.param(
        lambda d: d["categories"].append(SECRET),
        "categories[2]",
        id="category-not-mapping",
    ),
    pytest.param(lambda d: d["categories"][0].pop("key"), "categories[0]", id="no-key"),
    pytest.param(
        lambda d: d["categories"][0].update(key=""), "categories[0].key", id="empty-key"
    ),
    pytest.param(
        lambda d: d["categories"][1].update(key="alpha"),
        "categories[1].key",
        id="duplicate-key",
    ),
    pytest.param(
        lambda d: d["categories"][0].update(mentions=-6),
        "categories[0].mentions",
        id="negative-mentions",
    ),
    pytest.param(
        lambda d: d["categories"][0].update(mentions="6"),
        "categories[0].mentions",
        id="mentions-text",
    ),
    pytest.param(
        lambda d: d["categories"][0].pop("examples"), "categories[0]", id="no-examples"
    ),
    pytest.param(
        lambda d: d["categories"][0].update(examples="one"),
        "categories[0].examples",
        id="examples-text",
    ),
    pytest.param(
        lambda d: d["categories"][0].update(examples=["a", 3]),
        "categories[0].examples[1]",
        id="example-number",
    ),
    pytest.param(
        lambda d: d["categories"][0].update(examples=["a", " "]),
        "categories[0].examples[1]",
        id="example-blank",
    ),
    pytest.param(
        lambda d: d.update({SECRET: 1}), "1 unknown key", id="unknown-top-key"
    ),
    pytest.param(
        lambda d: d["categories"][0].update({SECRET: 1}),
        "categories[0]",
        id="unknown-category-key",
    ),
]


@pytest.mark.parametrize(("change", "field"), MALFORMED)
def test_malformed_names_file_and_field_and_hides_values(
    change: Callable[[dict[str, Any]], object],
    field: str,
) -> None:
    with pytest.raises(WishesError, match=r"^wishes\.yaml: ") as info:
        parse_wishes(document(change))
    message = str(info.value)
    assert field in message
    assert SECRET not in message
    assert "alpha" not in message
    assert "paraphrase" not in message


@pytest.mark.parametrize("value", [[], "text", 3, None])
def test_top_level_must_be_a_mapping(value: object) -> None:
    with pytest.raises(WishesError, match=r"^wishes\.yaml: the document must be"):
        parse_wishes(value)


def test_file_name_is_taken_from_the_path(tmp_path: Path) -> None:
    path = tmp_path / "my-wishes.yaml"
    path.write_text(yaml.safe_dump(document(lambda d: d.update(mentions_total=1))))
    with pytest.raises(WishesError, match=r"^my-wishes\.yaml: mentions_total"):
        load_wishes(path)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(WishesError, match=r"^wishes\.yaml: cannot read"):
        load_wishes(tmp_path / "wishes.yaml")


@pytest.mark.parametrize(
    "content", ["persons_with_text: [", "schema_version: 1\nschema_version: 1\n"]
)
def test_broken_yaml_is_reported_without_content(tmp_path: Path, content: str) -> None:
    path = tmp_path / "wishes.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(WishesError, match=r"^wishes\.yaml: .*line") as info:
        load_wishes(path)
    assert "persons_with_text" not in str(info.value)
    assert "schema_version" not in str(info.value)


def test_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "wishes.yaml"
    path.write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(WishesError, match=r"^wishes\.yaml: cannot read"):
        load_wishes(path)


# --- the number of yes answers to ANGE1 -----------------------------------------------


@pytest.mark.parametrize(
    ("yes_count", "accepted"),
    [(6, False), (7, True), (8, True), (100, True), (0, False)],
    ids=["fewer-by-one", "equal", "more", "far-more", "no-yes-answers"],
)
def test_persons_with_text_against_yes_answers(yes_count: int, accepted: bool) -> None:
    wishes = parse_wishes(VALID)  # persons_with_text = 7
    if accepted:
        check_against_yes_answers(wishes, yes_count)
        return
    with pytest.raises(WishesError) as info:
        check_against_yes_answers(wishes, yes_count)
    message = str(info.value)
    assert message.startswith("wishes.yaml: persons_with_text (7)")
    assert f"ANGE1 ({yes_count})" in message
    assert "alpha" not in message


def test_load_wishes_checks_the_yes_count_when_given(tmp_path: Path) -> None:
    path = tmp_path / "wishes.yaml"
    path.write_text(yaml.safe_dump(VALID), encoding="utf-8")
    assert load_wishes(path).persons_with_text == 7  # no yes count: no check
    assert load_wishes(path, yes_count=7).persons_with_text == 7
    with pytest.raises(WishesError, match="persons_with_text"):
        load_wishes(path, yes_count=6)


@pytest.mark.parametrize("yes_count", [-1, True])
def test_invalid_yes_count_is_a_programming_error(yes_count: int) -> None:
    with pytest.raises(ValueError, match="yes_count"):
        check_against_yes_answers(parse_wishes(VALID), yes_count)


# --- mentions against persons and category keys (decided 2026-12-07) ------------------


def test_fewer_mentions_than_persons_with_text_is_rejected() -> None:
    doc = document(lambda d: d.update(persons_with_text=10))
    with pytest.raises(WishesError) as info:
        parse_wishes(doc)
    message = str(info.value)
    assert message == (
        "wishes.yaml: mentions_total (9) must be at least persons_with_text (10)"
    )


def test_as_many_mentions_as_persons_is_valid() -> None:
    assert parse_wishes(document(lambda d: d.update(persons_with_text=9)))


def test_known_category_keys_pass() -> None:
    check_category_keys(parse_wishes(document()), ["alpha", "beta", "gamma"])


def test_unknown_category_keys_are_named_by_position_only() -> None:
    doc = document(lambda d: d["categories"][1].update(key=SECRET))
    with pytest.raises(WishesError) as info:
        check_category_keys(parse_wishes(doc), ["alpha"])
    message = str(info.value)
    assert message == (
        "wishes.yaml: 1 category key(s) have no entry in WISH_CATEGORIES of "
        "labels.yaml: categories[1].key"
    )
    assert SECRET not in message
