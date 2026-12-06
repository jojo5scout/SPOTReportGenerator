"""``pack.yaml``: SPOT contact, logo file and content pack version.

Architecture section 8, ADR 0005 appendix A.5 (``contact.name``, ``contact.email``).

Schema (all keys required unless marked optional)::

    content_pack_version: <string>      # version of the content pack, e.g. "2026.2-1"
    contact:
      name: <string>                    # SPOT contact shown in the report
      email: <string>                   # must contain "@"
    logo: <string>                      # optional; plain file name in assets/

If ``logo`` is set, the file must exist in ``assets/`` of the content pack.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.fields import FieldChecker, load_yaml

__all__ = ["Contact", "PackConfig", "load_pack_config"]

FILE_NAME = "pack.yaml"
ASSETS_DIR = "assets"


@dataclass(frozen=True)
class Contact:
    name: str
    email: str


@dataclass(frozen=True)
class PackConfig:
    content_pack_version: str
    contact: Contact
    logo: Path | None = None


def load_pack_config(pack_dir: str | Path) -> PackConfig:
    """Read and validate ``<pack_dir>/pack.yaml``."""
    pack_dir = Path(pack_dir)
    check = FieldChecker(FILE_NAME, ContentPackError)
    data = load_yaml(pack_dir / FILE_NAME, ContentPackError)
    top = check.mapping(
        data,
        "",
        required=("content_pack_version", "contact"),
        optional=("logo",),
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
    )
