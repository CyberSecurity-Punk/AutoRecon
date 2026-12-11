"""Validate assessment command inputs offline."""

import ipaddress
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

import typer
from rich.console import Console

from autorecon.commands._common import (
    ConfigOption,
    OutputOption,
    TimeoutOption,
    WorkerOption,
    command_errors,
    command_settings,
    unavailable,
    validate_output_directory,
)
from autorecon.core.exceptions import ConfigurationError, TargetValidationError
from autorecon.core.scope import canonical_domain
from autorecon.storage.scope_review import ScopeReview
from autorecon.utils.evidence_file import require_local_file

Target = Annotated[str, typer.Option("--target", help="Target to validate locally.")]
TargetKind = Literal["host", "address range", "web URL"]
_TARGET_HINTS = {
    "host": "a hostname or IP address",
    "address range": "a hostname, IP address, or CIDR",
    "web URL": "an absolute HTTP or HTTPS URL without credentials",
}


def scan(
    ctx: typer.Context,
    target: Annotated[
        str, typer.Option("--target", help="Hostname, IPv4 or IPv6 address, or CIDR.")
    ],
    config: ConfigOption = None,
    output: OutputOption = None,
    workers: WorkerOption = None,
    timeout: TimeoutOption = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Validate options without creating files.")
    ] = False,
) -> None:
    """Validate full assessment options without connecting to the target."""
    with command_errors(ctx):
        _validate_target(target, "address range")
        settings = command_settings(
            ctx, config=config, timeout=timeout, workers=workers, output=output
        )
        validate_output_directory(settings.results_dir)
        if not dry_run:
            unavailable("Preflight passed. Scan execution is unavailable in Phase 2.")
        Console().print(
            "[green]Dry run passed.[/green] Target syntax and settings are valid.\n"
            f"Maximum workers: {settings.max_workers}  Timeout: {settings.default_timeout:g}s"
        )


def hosts(ctx: typer.Context, target: Target) -> None:
    """Validate a hostname or IP address for live-host detection."""
    _preview(ctx, target, "host", "Live-host detection")


def ports(
    ctx: typer.Context,
    target: Annotated[str | None, typer.Option(help="Target to validate locally.")] = None,
    scope_db: Annotated[Path | None, typer.Option(help="Existing scope database.")] = None,
    assessment_id: Annotated[
        UUID | None, typer.Option(help="Existing approved assessment UUID.")
    ] = None,
    authorized: Annotated[
        bool, typer.Option(help="Acknowledge authorization for the offline scope check.")
    ] = False,
    dry_run: Annotated[
        bool, typer.Option(help="Check target scope offline without recording evidence.")
    ] = False,
) -> None:
    """Validate a hostname, IP address, or CIDR offline."""
    with command_errors(ctx):
        if ctx.invoked_subcommand is not None:
            if target is not None or scope_db is not None or assessment_id is not None:
                raise ConfigurationError("Place import options after 'ports import'.")
            if authorized or dry_run:
                raise ConfigurationError("Place import options after 'ports import'.")
            return
        if target is None:
            raise ConfigurationError("--target is required.")
        _validate_target(target, "address range")
        command_settings(ctx)
        if not dry_run:
            if scope_db is not None or assessment_id is not None or authorized:
                raise ConfigurationError("Assessment options require --dry-run.")
            unavailable("Target syntax is valid. Port scanning is unavailable in Phase 2.")
        if not authorized or assessment_id is None or scope_db is None:
            raise ConfigurationError(
                "Dry run requires --authorized, --assessment-id, and --scope-db."
            )
        review = ScopeReview(require_local_file(scope_db), read_only=True)
        revision = review.validate_target(assessment_id, target.strip())
        Console().print(
            f"[green]Dry run passed.[/green] Target is in scope under pinned revision {revision}."
        )


def directories(
    ctx: typer.Context,
    target: Annotated[str | None, typer.Option(help="URL to validate locally.")] = None,
) -> None:
    """Validate an absolute HTTP or HTTPS URL for path discovery."""
    with command_errors(ctx):
        if ctx.invoked_subcommand is not None:
            if target is not None:
                raise ConfigurationError("Place import options after 'directories import'.")
            return
        if target is None:
            raise ConfigurationError("--target is required.")
    _preview(ctx, target, "web URL", "Directory discovery")


def _preview(ctx: typer.Context, target: str, kind: TargetKind, feature: str) -> None:
    with command_errors(ctx):
        _validate_target(target, kind)
        command_settings(ctx)
        unavailable(f"Target syntax is valid. {feature} is unavailable in Phase 2.")


def _validate_target(target: str, kind: TargetKind) -> None:
    value = target.strip()
    if not value or any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
        raise TargetValidationError("--target requires a non-empty value without whitespace.")
    match kind:
        case "host":
            valid = _is_host(value)
        case "address range":
            valid = _is_cidr(value) if "/" in value else _is_host(value)
        case "web URL":
            valid = _is_web_url(value)
    if not valid:
        raise TargetValidationError(f"Invalid --target. Supply {_TARGET_HINTS[kind]}.")


def _is_hostname(value: str) -> bool:
    try:
        canonical_domain(value)
    except ValueError:
        return False
    return True


def _is_host(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return _is_hostname(value)
    return True


def _is_cidr(value: str) -> bool:
    # A CIDR has an explicit prefix length and starts at its network boundary.
    prefix = value.rsplit("/", 1)[1]
    if not prefix.isascii() or not prefix.isdecimal():
        return False
    try:
        ipaddress.ip_network(value)
    except ValueError:
        return False
    return True


def _is_web_url(value: str) -> bool:
    if "\\" in value:
        return False
    try:
        url = urlsplit(value)
        port = url.port
        if url.hostname is None or "@" in url.netloc or url.netloc.endswith(":"):
            return False
        return (
            url.scheme in {"http", "https"}
            and _is_host(url.hostname)
            and (port is None or port > 0)
        )
    except ValueError:
        return False
