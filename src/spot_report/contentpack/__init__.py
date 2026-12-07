"""Content pack inputs: loaders with validation (architecture section 8).

The content pack holds all report text and the configuration of schools and cantons. It
lives outside the public repository (``SPOT_CONTENT_DIR``); ``examples/content-demo/``
is a public pack with placeholders. Every loader takes the pack directory, validates the
structure of its file and raises :class:`ContentPackError` naming file and field.

The package is named ``contentpack``, not ``content``, because ``content/`` is
ignored by ``.gitignore``.
"""

from __future__ import annotations

from spot_report.contentpack.canton import (
    CantonConfig,
    SpecialistService,
    load_canton_config,
)
from spot_report.contentpack.errors import (
    ContentPackError,
    MissingSchoolConfigError,
    MissingWaveError,
)
from spot_report.contentpack.labels import Labels, load_labels
from spot_report.contentpack.pack import (
    Contact,
    PackConfig,
    PackSettings,
    load_pack_config,
)
from spot_report.contentpack.references import References, load_references
from spot_report.contentpack.school import (
    LEVELS,
    Cover,
    CoverVariant,
    SchoolConfig,
    ServicesMode,
    ServicesOverride,
    WaveConfig,
    load_school_config,
    resolve_cover,
    resolve_specialist_services,
)

__all__ = [
    "LEVELS",
    "CantonConfig",
    "Contact",
    "ContentPackError",
    "Cover",
    "CoverVariant",
    "Labels",
    "MissingSchoolConfigError",
    "MissingWaveError",
    "PackConfig",
    "PackSettings",
    "References",
    "SchoolConfig",
    "ServicesMode",
    "ServicesOverride",
    "SpecialistService",
    "WaveConfig",
    "load_canton_config",
    "load_labels",
    "load_pack_config",
    "load_references",
    "load_school_config",
    "resolve_cover",
    "resolve_specialist_services",
]
