"""Errors of the content pack loaders.

Every message names the file and the field (``labels.yaml: STIG_ITEMS[2].topic must be
a non-empty string``) and never contains a value read from the file. The caller
(``build``, roadmap R28) maps :class:`MissingSchoolConfigError` and
:class:`MissingWaveError` to exit code 3 (architecture section 8).
"""

from __future__ import annotations


class ContentPackError(ValueError):
    """A content pack file is missing, unreadable, malformed or violates its schema."""


class MissingSchoolConfigError(ContentPackError):
    """``schools/<school_id>.yaml`` does not exist."""


class MissingWaveError(ContentPackError):
    """The school configuration has no ``waves.<label>`` entry for the wave."""
