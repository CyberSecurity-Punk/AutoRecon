"""Versioned, caller-supplied directory and web-path observations."""

import re
from dataclasses import dataclass
from typing import Annotated, Literal
from unicodedata import normalize
from urllib.parse import unquote
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from autorecon.models.supplied_evidence import (
    MAX_SQLITE_INTEGER,
    ObservationTime,
    ProvenanceLabel,
    parse_supplied_observation,
)

MAX_DIRECTORY_RECORDS = 1_000
MAX_DIRECTORY_PATH_LENGTH = 2_048
DirectoryClassification = Literal[
    "reported_found",
    "reported_not_found",
    "reported_forbidden",
    "reported_redirect",
    "reported_error",
    "unknown",
]
DIRECTORY_CLASSIFICATIONS: tuple[DirectoryClassification, ...] = (
    "reported_found",
    "reported_not_found",
    "reported_forbidden",
    "reported_redirect",
    "reported_error",
    "unknown",
)
_SEGMENT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~!$&'()*+,=:@"
_ESCAPE = re.compile(r"%[0-9A-Fa-f]{2}")
_PATH_SYNTAX = re.compile(rf"(?:[{re.escape(_SEGMENT_CHARS)}/]|{_ESCAPE.pattern})+")
_MEDIA_TYPE = re.compile(r"[A-Za-z0-9][A-Za-z0-9!#$&^_.+-]*/[A-Za-z0-9][A-Za-z0-9!#$&^_.+-]*")


def canonical_directory_path(raw: str) -> str:
    """Validate an absolute URL path and uppercase escape digits without decoding it."""
    if (
        len(raw) > MAX_DIRECTORY_PATH_LENGTH
        or not raw.startswith("/")
        or "//" in raw
        or not _PATH_SYNTAX.fullmatch(raw)
    ):
        raise ValueError("Supply a valid absolute URL path.")

    for segment in raw[1:].split("/"):
        try:
            decoded = unquote(segment, errors="strict")
        except UnicodeDecodeError:
            raise ValueError("Path escapes must encode valid UTF-8.") from None
        if any(char != " " and not char.isprintable() for char in decoded):
            raise ValueError("Path contains a control or nonprinting character.")
        comparable = normalize("NFKC", decoded)
        if comparable in {".", ".."} or any(
            char.isascii() and char not in _SEGMENT_CHARS + " " for char in comparable
        ):
            raise ValueError("Path contains a dot segment or ambiguous delimiter.")

    return _ESCAPE.sub(lambda match: match[0].upper(), raw)


class DirectoryObservation(BaseModel):
    """Reported evidence for a single path, with no live verification."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    schema_version: Annotated[int, Field(ge=1, le=1)]
    assessment_id: UUID
    scope_revision: Annotated[int, Field(ge=1, le=MAX_SQLITE_INTEGER)]
    target_url: Annotated[str, Field(min_length=1, max_length=2_048)]
    path: Annotated[str, Field(min_length=1, max_length=MAX_DIRECTORY_PATH_LENGTH)]
    reported_status_code: Annotated[int, Field(ge=100, le=599)] | None = None
    reported_content_length: Annotated[int, Field(ge=0, le=MAX_SQLITE_INTEGER)] | None = None
    content_type: Annotated[str, Field(min_length=1, max_length=128)] | None = None
    observed_at: ObservationTime
    source: ProvenanceLabel
    evidence_ref: ProvenanceLabel | None = None

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        canonical_directory_path(value)
        return value

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, value: str | None) -> str | None:
        if value is not None and not _MEDIA_TYPE.fullmatch(value):
            raise ValueError("Use a bare media type without parameters.")
        return value

    @property
    def reported_classification(self) -> DirectoryClassification:
        status = self.reported_status_code
        if status is None or status < 200:
            return "unknown"
        if status < 300:
            return "reported_found"
        if status < 400:
            return "reported_redirect"
        if status == 403:
            return "reported_forbidden"
        if status in {404, 410}:
            return "reported_not_found"
        return "reported_error"


@dataclass(frozen=True)
class DirectoryImportSummary:
    assessment_id: UUID
    scope_revision: int
    received: int
    accepted: int
    rejected: int
    duplicates: int
    classification_counts: dict[str, int]
    rejection_reasons: dict[str, int]
    sources: tuple[str, ...]


def parse_directory_observation(raw: str) -> tuple[DirectoryObservation | None, str | None]:
    """Parse a bounded JSON line and return a redacted rejection reason."""
    return parse_supplied_observation(raw, DirectoryObservation, "invalid_directory_record")
