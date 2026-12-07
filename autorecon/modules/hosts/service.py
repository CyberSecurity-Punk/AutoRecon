"""Validate supplied HTTP observation evidence without contacting targets."""

from datetime import datetime
from urllib.parse import urlsplit

from pydantic import ValidationError

from autorecon.core.scope import ScopePolicy
from autorecon.models.http_observations import HTTPObservation


def parse_http_observation(raw: str) -> HTTPObservation | None:
    """Parse a bounded JSON record without exposing untrusted input in errors."""
    if not isinstance(raw, str) or len(raw) > 16_384:
        return None
    try:
        return HTTPObservation.model_validate_json(raw)
    except ValidationError:
        return None


def review_http_observation(
    hostname: str,
    observation: HTTPObservation,
    policy: ScopePolicy,
    approved_at: datetime,
    now: datetime,
) -> str:
    """Review an observation's origin, time, and any supplied address evidence."""
    if not approved_at <= observation.observed_at <= now:
        return "observation_outside_approval"
    origin = f"{observation.scheme}://{hostname}:{observation.port}"
    result = policy.target(origin)
    if not result.allowed:
        return result.reason
    reachable = observation.outcome == "reachable"
    if reachable or observation.dns_answers:
        result = policy.dns(hostname, observation.dns_answers)
        if not result.allowed:
            return result.reason
        if observation.error_category in {"dns_failed", "dns_timeout"}:
            return "conflicting_dns_evidence"
    if reachable or observation.expected_ip is not None or observation.observed_peer is not None:
        if observation.expected_ip is None or observation.observed_peer is None:
            return "unverifiable_peer"
        result = policy.peer(
            hostname,
            observation.dns_answers,
            observation.observed_peer,
            expected_ip=observation.expected_ip,
        )
        if not result.allowed:
            return result.reason
    if observation.final_url is not None:
        try:
            parts = urlsplit(observation.final_url)
        except ValueError:
            return "invalid_redirect"
        if not parts.scheme or not parts.netloc:
            return "invalid_redirect"
        return policy.redirect(origin, observation.final_url, observation.dns_answers).reason
    return "allowed"
