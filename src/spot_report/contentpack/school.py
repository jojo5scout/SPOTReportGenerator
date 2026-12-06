"""``schools/<school_id>.yaml``: the school configuration, and the cover choice.

Architecture section 8, ADR 0005 §3.16, appendix A.5 and Q1. The file name is the
school id of the manifest; school id and school name themselves always come from the
manifest and are not part of this file.

Schema (all keys required unless marked optional)::

    name_dative: <string>                    # name with preposition for running text
    canton: <string>                         # key of cantons/<canton>.yaml
    school_psychology: <string>              # name of the school psychology service
    school_psychology_item_text: <string>    # wording used for it in the survey
    school_social_work: <string>             # name of the school social work service
    school_psychology_contact: <string>
    school_social_work_contact: <string>
    cover_photo: <string>                    # optional; plain file name, a file in
                                             # schools/<school_id>/
    specialist_services:                     # optional; without it the canton's list
      mode: replace | extend                 #   is used unchanged
      services:                              # same entries as in the canton file
        - {name: <string>, scope: <string>, contact: <string>}
    waves:                                   # at least one entry
      <wave label>:                          # the manifest's wave.label; write it as
                                             # text or a whole number, not as a decimal
        enrolment:                           # number of enrolled pupils per level
          Gym1: <integer >= 0>
          Gym2: <integer >= 0>
          Gym3: <integer >= 0>
          Gym4: <integer >= 0>
        fieldwork_description: <string>      # how the survey was conducted

``specialist_services.mode`` makes the two options of the architecture explicit:
``replace`` shows only the school's services, ``extend`` shows the canton's services
followed by the school's (:func:`resolve_specialist_services`).

A missing file raises :class:`MissingSchoolConfigError` and a missing wave entry
:class:`MissingWaveError`; ``build`` maps both to exit code 3.

The cover (:func:`resolve_cover`) is variant B with the photo when ``cover_photo`` is
set and the file exists, otherwise variant A.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from spot_report.contentpack.canton import (
    CantonConfig,
    SpecialistService,
    parse_specialist_services,
)
from spot_report.contentpack.errors import (
    ContentPackError,
    MissingSchoolConfigError,
    MissingWaveError,
)
from spot_report.contentpack.fields import FieldChecker, load_yaml

__all__ = [
    "LEVELS",
    "Cover",
    "CoverVariant",
    "SchoolConfig",
    "ServicesMode",
    "ServicesOverride",
    "WaveConfig",
    "load_school_config",
    "resolve_cover",
    "resolve_specialist_services",
]

SCHOOLS_DIR = "schools"
# The levels of the report are fixed (ADR 0005 §2.4).
LEVELS = ("Gym1", "Gym2", "Gym3", "Gym4")
_SCHOOL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

_TEXT_FIELDS = (
    "name_dative",
    "canton",
    "school_psychology",
    "school_psychology_item_text",
    "school_social_work",
    "school_psychology_contact",
    "school_social_work_contact",
)


class ServicesMode(StrEnum):
    REPLACE = "replace"
    EXTEND = "extend"


class CoverVariant(StrEnum):
    A = "A"  # no photo
    B = "B"  # school-specific photo


@dataclass(frozen=True)
class ServicesOverride:
    mode: ServicesMode
    services: tuple[SpecialistService, ...]


@dataclass(frozen=True)
class WaveConfig:
    label: str
    enrolment: Mapping[str, int]
    fieldwork_description: str

    @property
    def enrolment_total(self) -> int:
        return sum(self.enrolment.values())


@dataclass(frozen=True)
class SchoolConfig:
    school_id: str
    file_name: str
    name_dative: str
    canton: str
    school_psychology: str
    school_psychology_item_text: str
    school_social_work: str
    school_psychology_contact: str
    school_social_work_contact: str
    waves: Mapping[str, WaveConfig]
    cover_photo: str | None = None
    specialist_services: ServicesOverride | None = None

    def wave(self, label: str) -> WaveConfig:
        """The entry of ``waves.<label>``; a missing entry is an error (exit code 3)."""
        try:
            return self.waves[label]
        except KeyError:
            raise MissingWaveError(
                f"{self.file_name}: waves has no entry for the wave being reported"
            ) from None


@dataclass(frozen=True)
class Cover:
    variant: CoverVariant
    photo: Path | None = None


def load_school_config(pack_dir: str | Path, school_id: str) -> SchoolConfig:
    """Read and validate ``<pack_dir>/schools/<school_id>.yaml``."""
    if not _SCHOOL_ID.fullmatch(school_id):
        raise ContentPackError("The school id has an invalid form")
    file_name = f"{school_id}.yaml"
    path = Path(pack_dir) / SCHOOLS_DIR / file_name
    if not path.is_file():
        raise MissingSchoolConfigError(f"{file_name}: school configuration not found")
    check = FieldChecker(file_name, ContentPackError)
    top = check.mapping(
        load_yaml(path, ContentPackError),
        "",
        required=(*_TEXT_FIELDS, "waves"),
        optional=("cover_photo", "specialist_services"),
    )
    texts = {key: check.text(top[key], key) for key in _TEXT_FIELDS}
    cover = top.get("cover_photo")
    return SchoolConfig(
        school_id=school_id,
        file_name=file_name,
        waves=_waves(top["waves"], check),
        cover_photo=None
        if cover is None
        else check.file_name_field(cover, "cover_photo"),
        specialist_services=_override(top.get("specialist_services"), check),
        **texts,
    )


def _override(
    raw: object, check: FieldChecker[ContentPackError]
) -> ServicesOverride | None:
    if raw is None:
        return None
    where = "specialist_services"
    fields = check.mapping(raw, where, required=("mode", "services"))
    try:
        mode = ServicesMode(fields["mode"])
    except ValueError:
        allowed = [m.value for m in ServicesMode]
        raise check.fail(f"{where}.mode", f"must be one of {allowed}") from None
    return ServicesOverride(
        mode=mode,
        services=parse_specialist_services(
            fields["services"], f"{where}.services", check
        ),
    )


def _waves(raw: object, check: FieldChecker[ContentPackError]) -> dict[str, WaveConfig]:
    if not isinstance(raw, dict) or not raw:
        raise check.fail("waves", "must be a non-empty mapping")
    waves = raw
    result: dict[str, WaveConfig] = {}
    for key, entry in waves.items():
        if isinstance(key, bool) or not isinstance(key, str | int):
            raise check.fail(
                "waves", "must have wave labels written as text or integers"
            )
        label = str(key)
        where = f"waves.{label}"
        fields = check.mapping(
            entry, where, required=("enrolment", "fieldwork_description")
        )
        enrolment = check.mapping(
            fields["enrolment"], f"{where}.enrolment", required=LEVELS
        )
        result[label] = WaveConfig(
            label=label,
            enrolment={
                level: check.integer(enrolment[level], f"{where}.enrolment.{level}", 0)
                for level in LEVELS
            },
            fieldwork_description=check.text(
                fields["fieldwork_description"], f"{where}.fieldwork_description"
            ),
        )
    return result


def resolve_specialist_services(
    school: SchoolConfig, canton: CantonConfig
) -> tuple[SpecialistService, ...]:
    """The services to show: the canton's, replaced or extended by the school's."""
    override = school.specialist_services
    if override is None:
        return canton.specialist_services
    if override.mode is ServicesMode.REPLACE:
        return override.services
    return canton.specialist_services + override.services


def resolve_cover(school: SchoolConfig, pack_dir: str | Path) -> Cover:
    """Variant B with the photo if ``cover_photo`` is set and exists, else variant A."""
    if school.cover_photo is None:
        return Cover(CoverVariant.A)
    photo = Path(pack_dir) / SCHOOLS_DIR / school.school_id / school.cover_photo
    if not photo.is_file():
        return Cover(CoverVariant.A)
    return Cover(CoverVariant.B, photo)
