"""``pack.yaml``: SPOT contact, logo file, content pack version and report settings.

Architecture section 8, ADR 0005 appendix A.5 (``contact.name``, ``contact.email``).

Schema (all keys required unless marked optional)::

    content_pack_version: <string>      # version of the content pack, e.g. "2026.2-1"
    contact:
      name: <string>                    # SPOT contact shown in the report
      email: <string>                   # must contain "@"
    logo: <string>                      # optional; plain file name in assets/
    settings:                           # optional; every key optional
      min_group_size: <integer >= 10>   # rule 1 of architecture section 9; default 10
      decimal_separator: "." | ","      # of numbers in the report; default "."
      thousands_separator: <string>     # of numbers with five or more digits; one of
                                        # U+202F (default), U+00A0, U+2019, "" (none)

If ``logo`` is set, the file must exist in ``assets/`` of the content pack.
``settings`` is the one place for these settings (decided by Johannes on
2026-12-07 and 2026-12-27): ``build`` reads them from the content pack it renders
with. A minimum group size below 10 is rejected (architecture section 9).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.fields import FieldChecker, load_yaml

__all__ = ["Contact", "PackConfig", "PackSettings", "load_pack_config"]

FILE_NAME = "pack.yaml"
ASSETS_DIR = "assets"

#: Rule 1 of architecture section 9: the smallest allowed minimum group size.
MIN_GROUP_SIZE_FLOOR = 10
DECIMAL_SEPARATORS = (".", ",")
THOUSANDS_SEPARATORS = ("\u202f", "\u00a0", "\u2019", "")


@dataclass(frozen=True)
class Contact:
    name: str
    email: str


@dataclass(frozen=True)
class PackSettings:
    """Report settings of the content pack (``settings`` of ``pack.yaml``)."""

    min_group_size: int = MIN_GROUP_SIZE_FLOOR
    decimal_separator: str = "."
    thousands_separator: str = "\u202f"


@dataclass(frozen=True)
class PackConfig:
    content_pack_version: str
    contact: Contact
    logo: Path | None = None
    settings: PackSettings = PackSettings()


def load_pack_config(pack_dir: str | Path) -> PackConfig:
    """Read and validate ``<pack_dir>/pack.yaml``."""
    pack_dir = Path(pack_dir)
    check = FieldChecker(FILE_NAME, ContentPackError)
    data = load_yaml(pack_dir / FILE_NAME, ContentPackError)
    top = check.mapping(
        data,
        "",
        required=("content_pack_version", "contact"),
        optional=("logo", "settings"),
    )
    contact = check.mapping(top["contact"], "contact", required=("name", "email"))
    email = check.text(contact["email"], "contact.email")
    if "@" not in email:
        raise check.fail("contact.email", "must be an e-mail address")
    logo_name = top.get("logo")
    logo = None
    if logo_name is not None:
        name = check.file_name_field(logo_name, "logo")
        logo = pack_dir / ASSETS_DIR / name
        if not logo.is_file():
            raise check.fail("logo", f"names a file that is not in {ASSETS_DIR}/")
    return PackConfig(
        content_pack_version=check.text(
            top["content_pack_version"], "content_pack_version"
        ),
        contact=Contact(name=check.text(contact["name"], "contact.name"), email=email),
        logo=logo,
        settings=_settings(check, top.get("settings")),
    )


def _settings(check: FieldChecker[ContentPackError], raw: object) -> PackSettings:
    """``settings``: absent or empty means the defaults."""
    if raw is None:
        return PackSettings()
    fields = check.mapping(
        raw,
        "settings",
        optional=("min_group_size", "decimal_separator", "thousands_separator"),
    )
    defaults = PackSettings()
    minimum = defaults.min_group_size
    if "min_group_size" in fields:
        minimum = check.integer(
            fields["min_group_size"], "settings.min_group_size", MIN_GROUP_SIZE_FLOOR
        )
    separator = defaults.decimal_separator
    if "decimal_separator" in fields:
        separator = fields["decimal_separator"]
        if separator not in DECIMAL_SEPARATORS:
            raise check.fail(
                "settings.decimal_separator",
                f"must be one of {list(DECIMAL_SEPARATORS)}",
            )
    thousands = defaults.thousands_separator
    if "thousands_separator" in fields:
        thousands = fields["thousands_separator"]
        if thousands not in THOUSANDS_SEPARATORS:
            raise check.fail(
                "settings.thousands_separator",
                f"must be one of {list(THOUSANDS_SEPARATORS)!a}",
            )
    return PackSettings(
        min_group_size=minimum,
        decimal_separator=separator,
        thousands_separator=thousands,
    )
