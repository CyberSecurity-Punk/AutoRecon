"""Records for importing hostname observations into an assessment."""

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from autorecon.core.exceptions import ConfigurationError

MAX_HOSTNAME_ROWS = 10_000
DEFAULT_MAX_ACCEPTED = 1_000
_SOURCE_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def validate_source_label(source: str) -> None:
    """Accept a bounded provenance label for an imported file."""
    if not isinstance(source, str) or not _SOURCE_LABEL.fullmatch(source):
        raise ConfigurationError(
            "Use a source label of 1–64 letters, digits, dots, hyphens, or underscores."
        )


@dataclass(frozen=True)
class HostnameImportSummary:
    discovered: int
    accepted: int
    rejected: int
    duplicates: int


@dataclass(frozen=True)
class HostnameObservation:
    assessment_id: UUID
    scope_id: UUID
    revision: int
    hostname: str
    original_hostname: str
    source: str
    first_seen_at: datetime
    observed_at: datetime
