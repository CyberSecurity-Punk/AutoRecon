"""Validation shared by versioned evidence supplied by an operator."""

import json
import re
from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BaseModel, BeforeValidator, ValidationError

from autorecon.core.exceptions import ConfigurationError
from autorecon.models.hostnames import validate_source_label

MAX_SQLITE_INTEGER = 2**63 - 1
MAX_RECORD_LENGTH = 16_384
_OBSERVATION_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:[Zz]|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _parse_observation_time(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not _OBSERVATION_TIME.fullmatch(value):
        raise ValueError("Use an ISO timestamp with seconds and a timezone.")
    return datetime.fromisoformat(value.upper())


def _observation_time_utc(value: datetime) -> datetime:
    try:
        return value.astimezone(UTC)
    except OverflowError:
        raise ValueError("The UTC observation time is out of range.") from None


def _validate_provenance(value: str) -> str:
    try:
        validate_source_label(value)
    except ConfigurationError:
        raise ValueError("Use a bounded provenance label.") from None
    return value


ObservationTime = Annotated[
    AwareDatetime, BeforeValidator(_parse_observation_time), AfterValidator(_observation_time_utc)
]
ProvenanceLabel = Annotated[str, AfterValidator(_validate_provenance)]


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field.")
    return fields


def _reject_constant(_: str) -> None:
    raise ValueError("Unsupported JSON constant.")


def parse_supplied_observation[Observation: BaseModel](
    raw: str, model: type[Observation], invalid_record: str
) -> tuple[Observation | None, str | None]:
    """Parse a bounded JSON line and return stable codes without input values."""
    if not isinstance(raw, str) or len(raw) > MAX_RECORD_LENGTH:
        return None, invalid_record
    try:
        json.loads(raw, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None, "invalid_json"
    try:
        return model.model_validate_json(raw), None
    except ValidationError as exc:
        detail = exc.errors(include_url=False, include_context=False, include_input=False)[0]
        reason = {
            "missing": "missing_field",
            "extra_forbidden": "unsupported_field",
            "json_invalid": "invalid_json",
        }.get(detail["type"])
        if reason is not None:
            return None, reason
        location = detail["loc"]
        field = str(location[0]) if location else ""
        return None, f"invalid_{field}" if field in model.model_fields else invalid_record
