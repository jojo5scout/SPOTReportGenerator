"""The reference values and bibliography sections the pack's templates use (R39).

A template reads a reference value as ``ref.<group>.<field>``, through an alias
(``{% set H = ref.<group> %}`` and then ``H.<field>``) or with
``ref_pct("<group>.<field>")``, and names bibliography sections in
``bibliography(ref, sections=[...])``. :func:`check_template_references` finds these
uses in the templates of a content pack and fails if ``references.yaml`` has no entry
for one of them, so that a missing value stops the build before rendering (exit 3)
instead of leaving a gap in a report.

The scan is textual and deliberately simple: it follows the forms above, which are the
forms the templates use. ``ref.appendix_rows`` is the list of table A1, not a group.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.references import References

__all__ = ["ReferenceUse", "check_template_references", "template_reference_uses"]

REPORTS_DIR = "reports"
_NOT_A_GROUP = frozenset({"appendix_rows", "bibliography"})

_NAME = r"[A-Za-z_][A-Za-z0-9_]*"
_DIRECT = re.compile(rf"\bref\.({_NAME})(?:\.({_NAME}))?")
_ALIAS = re.compile(rf"\{{%-?\s*set\s+({_NAME})\s*=\s*ref\.({_NAME})\s*-?%\}}")
_REF_PCT = re.compile(r"""\bref_pct\(\s*["']([^"'.]+)\.([^"']+)["']""")
_SECTIONS = re.compile(r"\bbibliography\([^)]*?sections\s*=\s*\[([^\]]*)\]")
_STRING = re.compile(r"""["']([^"']*)["']""")
_COMMENT = re.compile(r"\{#.*?#\}", re.S)


@dataclass(frozen=True)
class ReferenceUse:
    """One use: ``kind`` is ``value`` (group, field or None) or ``section``."""

    template: str
    kind: str
    name: str
    field: str | None = None


def _uses_in(text: str, template: str) -> list[ReferenceUse]:
    text = _COMMENT.sub("", text)
    uses = []
    for match in _DIRECT.finditer(text):
        group, field = match.group(1), match.group(2)
        if group not in _NOT_A_GROUP:
            uses.append(ReferenceUse(template, "value", group, field))
    for match in _ALIAS.finditer(text):
        alias, group = match.group(1), match.group(2)
        if group in _NOT_A_GROUP:
            continue
        rest = text[match.end() :]
        fields = sorted(set(re.findall(rf"\b{alias}\.({_NAME})", rest)))
        uses.extend(ReferenceUse(template, "value", group, f) for f in fields)
    for match in _REF_PCT.finditer(text):
        uses.append(ReferenceUse(template, "value", match.group(1), match.group(2)))
    for match in _SECTIONS.finditer(text):
        uses.extend(
            ReferenceUse(template, "section", name)
            for name in _STRING.findall(match.group(1))
        )
    return uses


def template_reference_uses(pack_dir: str | Path) -> list[ReferenceUse]:
    """Every use of a reference value or bibliography section in the templates."""
    root = Path(pack_dir) / REPORTS_DIR
    uses: set[ReferenceUse] = set()
    for path in sorted(root.rglob("*.html")):
        template = path.relative_to(Path(pack_dir)).as_posix()
        uses.update(_uses_in(path.read_text(encoding="utf-8"), template))
    return sorted(uses, key=lambda u: (u.template, u.kind, u.name, u.field or ""))


def _missing(use: ReferenceUse, references: References) -> bool:
    if use.kind == "section":
        return use.name not in references.bibliography
    group = references.ref.get(use.name)
    if group is None:
        return True
    return use.field is not None and use.field not in group


def check_template_references(pack_dir: str | Path, references: References) -> None:
    """Fail if a template uses a reference value or section ``references.yaml`` lacks.

    The message names the template and the key, never a value.
    """
    missing = [u for u in template_reference_uses(pack_dir) if _missing(u, references)]
    if not missing:
        return
    lines = []
    for use in missing:
        if use.kind == "section":
            what = f"bibliography section {use.name!r}"
        elif use.field is None or use.name not in references.ref:
            what = f"reference group {use.name!r}"
        else:
            what = f"reference value {use.name}.{use.field}"
        lines.append(f"{use.template}: {what}")
    raise ContentPackError(
        "references.yaml has no entry for what the templates use: " + "; ".join(lines)
    )
