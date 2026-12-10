"""Versioned records for supplied TCP port observations."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator

from autorecon.core.exceptions import ConfigurationError
from autorecon.models.hostnames import validate_source_label

MAX_PORT_RECORDS = 1_000
MAX_PORT_RECORD_LENGTH = 16_384
MAX_SQLITE_INTEGER = 2**63 - 1
PortState = Literal["open", "closed", "filtered", "unknown"]
PORT_STATES: tuple[PortState, ...] = ("open", "closed", "filtered", "unknown")
_OBSERVATION_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)
_FIELD_REASONS = {
    "schema_version": "invalid_schema_version",
    "assessment_id": "invalid_assessment_id",
    "scope_revision": "invalid_scope_revision",
    "target": "invalid_target",
    "port": "invalid_port",
    "protocol": "invalid_protocol",
    "state": "invalid_state",
    "observed_at": "invalid_observed_at",
    "source": "invalid_source",
    "evidence_ref": "invalid_evidence_ref",
}


class PortObservation(BaseModel):
    """A supplied observation with a declared assessment and scope revision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    schema_version: Annotated[int, Field(ge=1, le=1)]
    assessment_id: UUID
    scope_revision: Annotated[int, Field(ge=1, le=MAX_SQLITE_INTEGER)]
    target: Annotated[str, Field(min_length=1, max_length=254)]
    port: Annotated[int, Field(ge=1, le=65535)]
    protocol: Literal["tcp"]
    state: PortState
    observed_at: AwareDatetime
    source: str
    evidence_ref: str | None = None

    @field_validator("observed_at", mode="before")
    @classmethod
    def parse_observation_time(cls, value: object) -> datetime:
        if isinstance(value, datetime):
            return value
        if not isinstance(value, str) or not _OBSERVATION_TIME.fullmatch(value):
            raise ValueError("Use an ISO timestamp with seconds and a timezone.")
        return datetime.fromisoformat(value.upper())

    @field_validator("observed_at")
    @classmethod
    def require_representable_utc(cls, value: datetime) -> datetime:
        try:
            return value.astimezone(UTC)
        except OverflowError:
            raise ValueError("The UTC observation time is out of range.") from None

    @field_validator("source", "evidence_ref")
    @classmethod
    def validate_provenance(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                validate_source_label(value)
            except ConfigurationError:
                raise ValueError("Use a bounded provenance label.") from None
        return value


@dataclass(frozen=True)
class PortImportSummary:
    assessment_id: UUID
    scope_revision: int
    received: int
    accepted: int
    rejected: int
    duplicates: int
    state_counts: dict[str, int]
    rejection_reasons: dict[str, int]
    sources: tuple[str, ...]


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field.")
    return fields


def _reject_constant(_: str) -> None:
    raise ValueError("Unsupported JSON constant.")


def parse_port_observation(raw: str) -> tuple[PortObservation | None, str | None]:
    """Parse a bounded JSON line and return a redacted rejection reason."""
    if not isinstance(raw, str) or len(raw) > MAX_PORT_RECORD_LENGTH:
        return None, "invalid_port_record"
    try:
        json.loads(raw, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None, "invalid_json"
    try:
        return PortObservation.model_validate_json(raw), None
    except ValidationError as exc:
        detail = exc.errors(include_url=False, include_context=False, include_input=False)[0]
        if detail["type"] == "missing":
            return None, "missing_field"
        if detail["type"] == "extra_forbidden":
            return None, "unsupported_field"
        if detail["type"] == "json_invalid":
            return None, "invalid_json"
        location = detail["loc"]
        field = str(location[0]) if location else ""
        return None, _FIELD_REASONS.get(field, "invalid_port_record")
