"""Typed, caller-supplied HTTP observations and stored metadata."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_HTTP_RECORDS = 1_000
Outcome = Literal["reachable", "unreachable", "failed"]
ErrorCategory = Literal[
    "dns_failed",
    "dns_timeout",
    "connection_refused",
    "network_unreachable",
    "timeout",
    "connection_failed",
    "tls_invalid",
    "tls_expired",
]
MetadataText = Annotated[str, Field(max_length=200)]
AddressText = Annotated[str, Field(max_length=64)]
_UNREACHABLE_ERRORS = {"connection_refused", "network_unreachable"}
_TLS_ERRORS = {"tls_invalid", "tls_expired"}


class HTTPMetadata(BaseModel):
    """Bounded metadata retained with the imported observation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    title: MetadataText | None = None
    server: MetadataText | None = None
    content_type: MetadataText | None = None
    tls_valid: bool | None = None
    tls_expires_at: AwareDatetime | None = None
    response_time_ms: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None

    @field_validator("title", "server", "content_type")
    @classmethod
    def printable_metadata(cls, value: str | None) -> str | None:
        if value is not None and not value.isprintable():
            raise ValueError("Response metadata must be printable text.")
        return value


class HTTPObservation(BaseModel):
    """An observation to review without making any HTTP request."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)

    hostname: Annotated[str, Field(min_length=1, max_length=254)]
    scheme: Literal["http", "https"]
    outcome: Outcome
    observed_at: AwareDatetime
    http_status: Annotated[int, Field(ge=100, le=599)] | None = None
    error_category: ErrorCategory | None = None
    dns_answers: Annotated[tuple[AddressText, ...], Field(max_length=64)] = ()
    expected_ip: AddressText | None = None
    observed_peer: AddressText | None = None
    final_url: Annotated[str, Field(max_length=2048)] | None = None
    metadata: HTTPMetadata = Field(default_factory=HTTPMetadata)

    @property
    def port(self) -> int:
        return 443 if self.scheme == "https" else 80

    @model_validator(mode="after")
    def check_outcome(self) -> Self:
        if self.scheme == "http" and (
            self.metadata.tls_valid is not None
            or self.metadata.tls_expires_at is not None
            or self.error_category in _TLS_ERRORS
        ):
            raise ValueError("TLS evidence requires HTTPS.")
        if self.outcome == "reachable":
            if self.http_status is None or self.error_category is not None:
                raise ValueError("A reachable observation requires a response status.")
            if self.metadata.tls_valid is False:
                raise ValueError("A reachable HTTPS observation cannot report invalid TLS.")
        elif (
            self.http_status is not None
            or self.final_url is not None
            or self.error_category is None
        ):
            raise ValueError(
                "An unsuccessful observation requires an error and no response status."
            )
        elif (self.outcome == "unreachable") != (self.error_category in _UNREACHABLE_ERRORS):
            raise ValueError(
                "Classify only refused connections or unreachable networks as unreachable."
            )
        return self


@dataclass(frozen=True)
class HTTPImportSummary:
    received: int
    reachable: int
    unreachable: int
    rejected: int
    failed: int


@dataclass(frozen=True)
class StoredHTTPObservation:
    observation_id: int
    assessment_id: UUID
    scope_id: UUID
    revision: int
    hostname: str
    scheme: str
    port: int
    outcome: str
    http_status: int | None
    error_category: str | None
    final_origin: str | None
    observed_at: datetime
    imported_at: datetime
    source: str
    metadata: HTTPMetadata
