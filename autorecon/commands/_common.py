"""Shared CLI options, settings, and error presentation."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from traceback import walk_tb
from typing import Annotated

import typer
from rich.console import Console
from rich.text import Text

from autorecon.config import Settings, load_settings
from autorecon.core.exceptions import (
    AuthorizationError,
    AutoReconError,
    ConfigurationError,
    ExternalToolError,
    ScopeViolationError,
    StorageError,
    TargetValidationError,
)
from autorecon.utils.file_manager import validate_directory

ConfigOption = Annotated[str | None, typer.Option("--config", help="Use a local YAML file.")]
TimeoutOption = Annotated[
    float | None, typer.Option("--timeout", help="Override the timeout in seconds.")
]
WorkerOption = Annotated[
    int | None, typer.Option("--workers", min=1, help="Override the maximum worker count.")
]
OutputOption = Annotated[
    str | None, typer.Option("--output", "--output-dir", help="Override the results directory.")
]
UNAVAILABLE = 3


@dataclass(frozen=True)
class CLIOptions:
    """Options selected before the command name."""

    config: str | None = None
    timeout: float | None = None
    log_level: str | None = None
    debug: bool = False


def command_settings(
    ctx: typer.Context,
    *,
    config: str | None = None,
    timeout: float | None = None,
    workers: int | None = None,
    output: str | None = None,
    hostname_max_accepted: int | None = None,
) -> Settings:
    """Load settings once, giving command options precedence over root options."""
    options = ctx.ensure_object(CLIOptions)
    selected_config = options.config if config is None else config
    if selected_config is not None and not selected_config.strip():
        raise ConfigurationError("--config requires a local YAML file path.")
    candidates = {
        "log_level": options.log_level,
        "default_timeout": options.timeout if timeout is None else timeout,
        "max_workers": workers,
        "results_dir": output,
        "hostname_max_accepted": hostname_max_accepted,
    }
    return load_settings(
        Path(selected_config) if selected_config is not None else None,
        overrides={key: value for key, value in candidates.items() if value is not None},
    )


def validate_output_directory(path: Path) -> None:
    """Validate an output path without creating directories or files."""
    try:
        validate_directory(path)
    except StorageError as exc:
        raise ConfigurationError(f"Invalid results directory. {exc}") from None


def unavailable(message: str) -> None:
    """Report an operation reserved for a later phase."""
    Console(stderr=True).print(Text(message, style="yellow"))
    raise typer.Exit(UNAVAILABLE)


@contextmanager
def command_errors(ctx: typer.Context) -> Iterator[None]:
    """Render safe errors and optional diagnostic locations."""
    try:
        yield
    except typer.Exit:
        raise
    except Exception as exc:
        if isinstance(exc, (ConfigurationError, TargetValidationError)):
            message, code = str(exc), 2
        elif isinstance(exc, ScopeViolationError):
            message, code = "The target is outside the approved assessment scope.", 1
        elif isinstance(exc, AuthorizationError):
            message, code = "Authorization or scope validation failed.", 1
        elif isinstance(exc, ExternalToolError):
            message, code = "A local tool check failed.", 1
        elif isinstance(exc, AutoReconError):
            message, code = str(exc), 1
        else:
            message, code = "An unexpected error occurred. Use --debug for diagnostic locations.", 1
        console = Console(stderr=True)
        console.print(Text(f"Error: {message}", style="bold red"))
        if ctx.ensure_object(CLIOptions).debug:
            console.print(Text(f"Diagnostic: {type(exc).__name__}", style="dim"))
            for frame, line in walk_tb(exc.__traceback__):
                name = Path(frame.f_code.co_filename).name
                console.print(Text(f"  {name}:{line} in {frame.f_code.co_name}", style="dim"))
        raise typer.Exit(code) from None
