"""Versioned records for supplied TCP port observations."""

from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from autorecon.models.supplied_evidence import (
    MAX_SQLITE_INTEGER,
    ObservationTime,
    ProvenanceLabel,
    parse_supplied_observation,
)

MAX_PORT_RECORDS = 1_000
PortState = Literal["open", "closed", "filtered", "unknown"]
PORT_STATES: tuple[PortState, ...] = ("open", "closed", "filtered", "unknown")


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
    observed_at: ObservationTime
    source: ProvenanceLabel
    evidence_ref: ProvenanceLabel | None = None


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


def parse_port_observation(raw: str) -> tuple[PortObservation | None, str | None]:
    """Parse a bounded JSON line and return a redacted rejection reason."""
    return parse_supplied_observation(raw, PortObservation, "invalid_port_record")
