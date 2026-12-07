"""R39: every reference value and bibliography section a template uses must exist."""

from __future__ import annotations

from pathlib import Path

import pytest

from spot_report.contentpack import ContentPackError, load_references
from spot_report.contentpack.reference_keys import (
    check_template_references,
    template_reference_uses,
)

CHAPTER = "reports/initial/resilience.html"


def add(pack: Path, text: str, name: str = CHAPTER) -> None:
    path = pack / name
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def check(pack: Path) -> None:
    check_template_references(pack, load_references(pack))


def test_the_demo_pack_has_every_value_its_templates_use(demo_pack: Path) -> None:
    check(demo_pack)
    uses = template_reference_uses(demo_pack)
    values = {(u.name, u.field) for u in uses if u.kind == "value"}
    assert ("demo_study_c", "female_15plus") in values  # through an alias
    assert ("demo_study_a", "female") in values  # through ref_pct
    assert ("demo_study_c", "mean") in values  # direct
    sections = {u.name for u in uses if u.kind == "section"}
    assert sections == {"Instrumente", "Referenzwerte", "Weitere Literatur"}


def test_the_table_rows_are_not_a_reference_group(demo_pack: Path) -> None:
    uses = template_reference_uses(demo_pack)
    assert all(u.name != "appendix_rows" for u in uses)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("{{ num(ref.demo_study_z.mean, 1) }}", "reference group 'demo_study_z'"),
        (
            "{{ num(ref.demo_study_a.median, 1) }}",
            "reference value demo_study_a.median",
        ),
        (
            "{% set X = ref.demo_study_b %}{{ num(X.q3, 1) }}",
            "reference value demo_study_b.q3",
        ),
        (
            '{{ ref_pct("demo_study_b.diverse") }}',
            "reference value demo_study_b.diverse",
        ),
        (
            '{{ bibliography(ref, sections=["Instrumente", "Fehlt"]) }}',
            "bibliography section 'Fehlt'",
        ),
    ],
)
def test_a_missing_entry_stops_with_template_and_key(
    demo_pack: Path, text: str, message: str
) -> None:
    add(demo_pack, text)
    with pytest.raises(ContentPackError, match=r"references\.yaml") as error:
        check(demo_pack)
    assert f"{CHAPTER}: {message}" in str(error.value)


def test_comments_are_not_uses(demo_pack: Path) -> None:
    add(demo_pack, "{# ref.demo_study_z.mean #}")
    check(demo_pack)


def test_every_template_folder_is_scanned(demo_pack: Path) -> None:
    (demo_pack / "reports" / "other").mkdir()
    (demo_pack / "reports" / "other" / "part.html").write_text(
        "{{ num(ref.demo_study_z.n) }}", encoding="utf-8"
    )
    with pytest.raises(ContentPackError, match=r"reports/other/part\.html"):
        check(demo_pack)
