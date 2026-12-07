"""Initialize AutoRecon and report its local environment."""

import platform
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from autorecon.config import load_settings
from autorecon.core.exceptions import AutoReconError
from autorecon.core.logger import configure_logging
from autorecon.integrations.tool_checker import check_tools
from autorecon.utils.file_manager import ensure_writable_directory

app = typer.Typer(add_completion=False, pretty_exceptions_show_locals=False)


@app.command()
def main(
    config: Annotated[Path | None, typer.Option(help="Path to a YAML settings file.")] = None,
    log_level: Annotated[
        str | None, typer.Option(help="Override the application log level.")
    ] = None,
    timeout: Annotated[
        float | None, typer.Option(help="Timeout in seconds for each version check.")
    ] = None,
) -> None:
    """Validate settings and show local tool availability."""
    overrides: dict[str, object] = {}
    if log_level is not None:
        overrides["log_level"] = log_level
    if timeout is not None:
        overrides["default_timeout"] = timeout

    try:
        settings = load_settings(config, overrides=overrides)
        logger = configure_logging(settings.logs_dir, settings.log_level)
        ensure_writable_directory(settings.results_dir)
    except AutoReconError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from None

    console = Console()
    console.print(f"{settings.app_name} {settings.app_version}", markup=False, highlight=False)
    console.print(f"Python {platform.python_version()} on {platform.system()}")
    table = Table("Tool", "Status", "Version", title="Local tool availability")
    for result in check_tools(settings.default_timeout):
        table.add_row(result.name, result.status, result.version or "-")
        if result.status != "Available":
            logger.debug("%s version check: %s", result.name, result.status)
    console.print(table)


if __name__ == "__main__":
    app()
