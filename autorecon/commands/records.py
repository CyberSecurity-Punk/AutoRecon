"""Reserve command entry points for history and reports."""

import re
from enum import StrEnum
from typing import Annotated

import typer

from autorecon.commands._common import command_errors, command_settings, unavailable
from autorecon.core.exceptions import ConfigurationError

_SCAN_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,127}")


class ReportFormat(StrEnum):
    """Formats accepted by the report command."""

    HTML = "html"
    MARKDOWN = "markdown"
    JSON = "json"


def history(ctx: typer.Context) -> None:
    """Show the availability of saved assessment history."""
    with command_errors(ctx):
        command_settings(ctx)
        unavailable("Scan history is unavailable in Phase 2.")


def report(
    ctx: typer.Context,
    scan_id: Annotated[str, typer.Option("--scan-id", help="Identifier of a saved assessment.")],
    format_: Annotated[
        ReportFormat, typer.Option("--format", case_sensitive=False, help="Report format.")
    ] = ReportFormat.HTML,
) -> None:
    """Validate a report request for a saved assessment."""
    with command_errors(ctx):
        if not _SCAN_ID.fullmatch(scan_id):
            raise ConfigurationError(
                "--scan-id must start with a letter or digit and use at most 128 letters, "
                "digits, hyphens, or underscores."
            )
        command_settings(ctx)
        unavailable(f"Report generation ({format_.value}) is unavailable in Phase 2.")
