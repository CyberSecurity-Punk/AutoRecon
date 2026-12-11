"""Evaluate authorization boundaries using offline evidence."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address, ip_network
from typing import Literal, Self
from urllib.parse import urljoin, urlsplit

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

Address = IPv4Address | IPv6Address
Network = IPv4Network | IPv6Network
DNSFailure = Literal["dns_failed", "dns_timeout"]
Reason = Literal[
    "allowed",
    "invalid_target",
    "outside_scope",
    "expired_approval",
    "missing_answers",
    "dns_failed",
    "dns_timeout",
    "invalid_answer",
    "unapproved_address",
    "invalid_destination",
    "unapproved_destination",
    "unverifiable_peer",
    "peer_mismatch",
    "invalid_redirect",
    "cross_origin_redirect",
    "unapproved_origin",
]
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_AUTHORITY = re.compile(r"(?:\[[^\[\]]+\]|[^:\[\]]+)(?::[0-9]+)?")
_IPV4_NUMBER = re.compile(r"(?:[0-9]+|0x[0-9a-f]*)", re.IGNORECASE)
_MAPPED_NETWORK = IPv6Network("::ffff:0:0/96")


def canonical_domain(value: str) -> str:
    """Return a normalized DNS name or reject ambiguous syntax."""
    try:
        name = value.removesuffix(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValueError("Invalid domain name.") from None
    if (
        len(name) > 253
        or all(char in "0123456789." for char in name)
        or not all(_DNS_LABEL.fullmatch(label) for label in name.split("."))
    ):
        raise ValueError("Invalid domain name.")
    return name


def _address(value: str) -> Address:
    if not isinstance(value, str):
        raise ValueError("An IP address must be supplied as text.")
    address = ip_address(value)
    if isinstance(address, IPv6Address) and (address.scope_id or address.ipv4_mapped is not None):
        raise ValueError("Ambiguous IPv6 address.")
    return address


def canonical_host(value: str) -> str:
    """Normalize a single IP address or hostname using offline scope rules."""
    try:
        return str(_address(value))
    except ValueError:
        if any(char.isspace() or not char.isprintable() for char in value):
            raise ValueError("Invalid host.") from None
        return canonical_domain(value)


def _network(value: str) -> Network:
    if "%" in value:
        raise ValueError("Scoped IPv6 addresses are unsupported.")
    if "/" in value:
        prefix = value.rsplit("/", 1)[1]
        if not prefix.isascii() or not prefix.isdecimal():
            raise ValueError("Expected a CIDR prefix length.")
    try:
        network = ip_network(value)
    except ValueError:
        raise ValueError("Expected a valid IP address or canonical CIDR.") from None
    if isinstance(network, IPv6Network) and network.subnet_of(_MAPPED_NETWORK):
        raise ValueError("IPv4-mapped IPv6 ranges are unsupported.")
    return network


def _has_ambiguous_url_text(value: str) -> bool:
    return "\\" in value or any(
        char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value
    )


@dataclass(frozen=True)
class _Origin:
    scheme: str
    host: str
    port: int

    def __str__(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.scheme}://{host}:{self.port}"


def _origin(value: str) -> _Origin:
    if _has_ambiguous_url_text(value):
        raise ValueError("Invalid URL.")
    parts = urlsplit(value)
    if (
        parts.scheme not in {"http", "https"}
        or not _AUTHORITY.fullmatch(parts.netloc)
        or "@" in parts.netloc
        or parts.hostname is None
    ):
        raise ValueError("Expected an HTTP or HTTPS URL without credentials.")
    port = parts.port
    if port == 0:
        raise ValueError("Invalid port.")
    try:
        host = str(_address(parts.hostname))
    except ValueError:
        if parts.netloc.startswith("["):
            raise ValueError("Invalid IPv6 authority.") from None
        if (
            not parts.hostname.isascii()
            or parts.hostname.endswith(".")
            or _IPV4_NUMBER.fullmatch(parts.hostname.rsplit(".", 1)[-1])
        ):
            raise ValueError("Ambiguous web hostname.") from None
        host = canonical_domain(parts.hostname)
    return _Origin(parts.scheme, host, port or (443 if parts.scheme == "https" else 80))


def canonical_web_origin(value: str) -> tuple[str, str]:
    """Return the canonical HTTP(S) origin and its host for offline evidence."""
    origin = _origin(value)
    return str(origin), origin.host


class DomainRule(BaseModel):
    """An exact DNS name, optionally including its descendants."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    name: str
    include_subdomains: bool = False

    _normalize_name = field_validator("name")(canonical_domain)

    def matches(self, name: str) -> bool:
        return name == self.name or (self.include_subdomains and name.endswith(f".{self.name}"))


class ScopeRules(BaseModel):
    """Immutable allowlist and exclusions for one scope revision."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    domains: tuple[DomainRule, ...] = ()
    networks: tuple[str, ...] = ()
    excluded_domains: tuple[DomainRule, ...] = ()
    excluded_networks: tuple[str, ...] = ()
    web_origins: tuple[str, ...] = ()

    @field_validator("networks", "excluded_networks")
    @classmethod
    def normalize_networks(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(str(_network(value)) for value in values)

    @field_validator("web_origins")
    @classmethod
    def normalize_origins(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        origins = []
        for value in values:
            try:
                origin = _origin(value)
                parts = urlsplit(value)
            except ValueError:
                raise ValueError("Expected a valid HTTP or HTTPS origin.") from None
            if parts.path not in {"", "/"} or "?" in value or "#" in value:
                raise ValueError("Web scope rules must be origins.")
            origins.append(str(origin))
        return tuple(origins)

    @model_validator(mode="after")
    def require_inclusion(self) -> Self:
        if not self.domains and not self.networks:
            raise ValueError("Scope requires at least one allowed domain or address range.")
        return self


@dataclass(frozen=True)
class Decision:
    """The result of evaluating supplied evidence."""

    reason: Reason

    @property
    def allowed(self) -> bool:
        return self.reason == "allowed"


class ScopePolicy:
    """Pure scope checks with no DNS, HTTP, or socket operations."""

    def __init__(self, rules: ScopeRules) -> None:
        self._rules = rules
        self._allow = tuple(_network(value) for value in rules.networks)
        self._deny = tuple(_network(value) for value in rules.excluded_networks)

    def target(self, value: str) -> Decision:
        if "://" in value:
            try:
                origin = _origin(value)
            except ValueError:
                return Decision("invalid_target")
            return self._web_target(origin)
        if "/" in value:
            try:
                network = _network(value)
            except ValueError:
                return Decision("invalid_target")
            return Decision("allowed" if self._network_allowed(network) else "outside_scope")
        try:
            network = ip_network(_address(value))
        except ValueError:
            try:
                name = canonical_domain(value)
            except ValueError:
                return Decision("invalid_target")
            allowed = any(rule.matches(name) for rule in self._rules.domains)
            excluded = any(rule.matches(name) for rule in self._rules.excluded_domains)
            return Decision("allowed" if allowed and not excluded else "outside_scope")
        return Decision("allowed" if self._network_allowed(network) else "outside_scope")

    def dns(
        self, host: str, answers: Sequence[str], *, failure: DNSFailure | None = None
    ) -> Decision:
        result = self._domain_answers(host, answers, failure=failure)
        return result if isinstance(result, Decision) else Decision("allowed")

    def peer(
        self,
        host: str,
        answers: Sequence[str],
        observed_ip: str | None,
        *,
        expected_ip: str | None = None,
    ) -> Decision:
        try:
            literal = _address(host)
        except ValueError:
            result = self._domain_answers(host, answers)
        else:
            decision = self.target(host)
            if not decision.allowed:
                return decision
            result = frozenset({literal})
        if isinstance(result, Decision):
            return result
        if expected_ip is not None:
            try:
                expected = _address(expected_ip)
            except ValueError:
                return Decision("invalid_destination")
            if expected not in result:
                return Decision("unapproved_destination")
            result = frozenset({expected})
        if observed_ip is None:
            return Decision("unverifiable_peer")
        try:
            matches = _address(observed_ip) in result
        except ValueError:
            return Decision("unverifiable_peer")
        return Decision("allowed" if matches else "peer_mismatch")

    def redirect(self, source: str, location: str, answers: Sequence[str]) -> Decision:
        try:
            origin = _origin(source)
            reference = urlsplit(location)
            if (
                not location
                or _has_ambiguous_url_text(location)
                or location.startswith("///")
                or (reference.scheme and not reference.netloc)
            ):
                return Decision("invalid_redirect")
            destination = _origin(urljoin(source, location))
        except ValueError:
            return Decision("invalid_redirect")
        if destination != origin:
            return Decision("cross_origin_redirect")
        decision = self._web_target(destination)
        if not decision.allowed:
            return decision
        try:
            _address(destination.host)
        except ValueError:
            result = self._answers(answers)
            return result if isinstance(result, Decision) else Decision("allowed")
        return Decision("allowed")

    def _network_allowed(self, network: Network) -> bool:
        excluded = any(
            network.version == rule.version and network.overlaps(rule) for rule in self._deny
        )
        return not excluded and any(
            network.version == rule.version and network.subnet_of(rule) for rule in self._allow
        )

    def _web_target(self, origin: _Origin) -> Decision:
        if str(origin) not in self._rules.web_origins:
            return Decision("unapproved_origin")
        return self.target(origin.host)

    def _domain_answers(
        self, host: str, answers: Sequence[str], *, failure: DNSFailure | None = None
    ) -> frozenset[Address] | Decision:
        try:
            name = canonical_domain(host)
        except ValueError:
            return Decision("invalid_target")
        decision = self.target(name)
        if not decision.allowed:
            return decision
        if failure is not None:
            if answers or failure not in ("dns_failed", "dns_timeout"):
                return Decision("invalid_answer")
            return Decision(failure)
        return self._answers(answers)

    def _answers(self, answers: Sequence[str]) -> frozenset[Address] | Decision:
        if not answers:
            return Decision("missing_answers")
        try:
            addresses = frozenset(_address(value) for value in answers)
        except ValueError:
            return Decision("invalid_answer")
        if any(not self._network_allowed(ip_network(address)) for address in addresses):
            return Decision("unapproved_address")
        return addresses
