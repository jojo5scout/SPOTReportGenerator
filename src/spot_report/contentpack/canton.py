"""``cantons/<canton>.yaml``: the specialist services shown in the conclusion.

Architecture section 8. Shared by all schools of a canton; a school may replace or
extend the list in its own configuration (:mod:`spot_report.contentpack.school`).

Schema::

    name: <string>                      # optional, the canton's name as printed
                                        # (default: the canton key)
    specialist_services:                # required, may be an empty list
      - name: <string>                  # required
        scope: <string>                 # required, what the service is for
        contact: <string>               # required, phone, address or both

The canton key is the value of ``canton`` in the school configuration; it must consist
of letters, digits, ``_`` and ``-`` (it becomes a file name).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from spot_report.contentpack.errors import ContentPackError
from spot_report.contentpack.fields import FieldChecker, load_yaml

__all__ = [
    "CantonConfig",
    "SpecialistService",
    "load_canton_config",
    "parse_specialist_services",
]

CANTONS_DIR = "cantons"
_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")


@dataclass(frozen=True)
class SpecialistService:
    name: str
    scope: str
    contact: str


@dataclass(frozen=True)
class CantonConfig:
    canton: str
    specialist_services: tuple[SpecialistService, ...]
    name: str | None = None


def parse_specialist_services(
    value: object, where: str, check: FieldChecker[ContentPackError]
) -> tuple[SpecialistService, ...]:
    """Validate a list of services (shared with the school configuration)."""
    services = []
    for index, entry in enumerate(check.sequence(value, where)):
        at = f"{where}[{index}]"
        fields = check.mapping(entry, at, required=("name", "scope", "contact"))
        services.append(
            SpecialistService(
                name=check.text(fields["name"], f"{at}.name"),
                scope=check.text(fields["scope"], f"{at}.scope"),
                contact=check.text(fields["contact"], f"{at}.contact"),
            )
        )
    return tuple(services)


def load_canton_config(pack_dir: str | Path, canton: str) -> CantonConfig:
    """Read and validate ``<pack_dir>/cantons/<canton>.yaml``."""
    file_name = f"{canton}.yaml"
    check = FieldChecker(file_name, ContentPackError)
    if not _KEY.fullmatch(canton):
        raise ContentPackError("The canton key has an invalid form")
    path = Path(pack_dir) / CANTONS_DIR / file_name
    if not path.is_file():
        raise ContentPackError(f"{file_name}: canton configuration not found")
    data = load_yaml(path, ContentPackError)
    top = check.mapping(data, "", required=("specialist_services",), optional=("name",))
    return CantonConfig(
        canton=canton,
        name=check.optional_text(top.get("name"), "name"),
        specialist_services=parse_specialist_services(
            top["specialist_services"], "specialist_services", check
        ),
    )
