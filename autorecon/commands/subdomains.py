"""CLI for importing local, supplied hostname observations."""

from pathlib import Path
from typing import Annotated
from uuid import UUID

import typer
from rich.console import Console
from rich.table import Table

from autorecon.commands._common import command_errors, command_settings, unavailable
from autorecon.core.exceptions import ConfigurationError, TargetValidationError
from autorecon.core.scope import canonical_domain
from autorecon.models.hostnames import MAX_HOSTNAME_ROWS, validate_source_label
from autorecon.modules.subdomains.service import read_hostname_file, require_local_file
from autorecon.storage.scope_review import ScopeReview


def subdomains(
    ctx: typer.Context,
    target: Annotated[
        str, typer.Option("--target", help="Base domain for the supplied hostnames.")
    ],
    input_file: Annotated[
        Path | None, typer.Option("--input", help="Local UTF-8 hostname file.")
    ] = None,
    scope_db: Annotated[
        Path | None, typer.Option("--scope-db", help="Existing scope database.")
    ] = None,
    assessment_id: Annotated[
        UUID | None, typer.Option("--assessment-id", help="Existing approved assessment UUID.")
    ] = None,
    authorized: Annotated[
        bool,
        typer.Option("--authorized", help="Acknowledge authorization for this evidence import."),
    ] = False,
    dry_run: Annotated[
        bool, typer.Option(help="Check the assessment and options without writing.")
    ] = False,
    source: Annotated[str, typer.Option(help="Provenance label for the supplied file.")] = "file",
    max_accepted: Annotated[
        int | None,
        typer.Option(
            min=1, max=MAX_HOSTNAME_ROWS, help="Maximum new hostnames to save in this import."
        ),
    ] = None,
) -> None:
    """Import supplied hostname observations under an approved assessment."""
    with command_errors(ctx):
        try:
            parent = canonical_domain(target.strip())
        except ValueError:
            raise TargetValidationError("Invalid --target. Supply a valid domain name.") from None
        settings = command_settings(ctx, hostname_max_accepted=max_accepted)
        if (
            input_file is None
            and scope_db is None
            and assessment_id is None
            and not authorized
            and not dry_run
            and source == "file"
            and max_accepted is None
        ):
            unavailable(
                "Target syntax is valid. Subdomain enumeration is unavailable. "
                "Use --input to import supplied evidence."
            )
        if not authorized or assessment_id is None or scope_db is None:
            raise ConfigurationError(
                "Import requires --authorized, --assessment-id, and --scope-db."
            )
        if input_file is None and not dry_run:
            raise ConfigurationError("Choose a local hostname file with --input.")
        validate_source_label(source)
        database = require_local_file(scope_db)
        ScopeReview(database, read_only=True).validate_hostname_parent(assessment_id, parent)
        if dry_run:
            if input_file is not None:
                require_local_file(input_file)
            Console().print(
                "[green]Dry run passed.[/green] Assessment and import options are valid."
            )
            return

        assert input_file is not None
        records = read_hostname_file(input_file)
        summary = ScopeReview(database).import_hostnames(
            assessment_id,
            parent,
            records,
            source=source,
            max_accepted=settings.hostname_max_accepted,
        )
        table = Table(
            "Discovered", "Accepted", "Rejected", "Duplicates", title="Local hostname import"
        )
        table.add_row(
            *(
                str(value)
                for value in (
                    summary.discovered,
                    summary.accepted,
                    summary.rejected,
                    summary.duplicates,
                )
            )
        )
        Console().print(table)
