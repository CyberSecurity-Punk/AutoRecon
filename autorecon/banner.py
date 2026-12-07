"""Terminal presentation for the AutoRecon startup screen."""

import platform
from collections.abc import Iterable

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from autorecon import __version__

_ART = r"""     _         _        ____
    / \  _   _| |_ ___ |  _ \ ___  ___ ___  _ __
   / _ \| | | | __/ _ \| |_) / _ \/ __/ _ \| '_ \
  / ___ \ |_| | || (_) |  _ <  __/ (_| (_) | | | |
 /_/   \_\__,_|\__\___/|_| \_\___|\___\___/|_| |_|"""


def show_startup(console: Console, commands: Iterable[tuple[str, str]]) -> None:
    """Render the banner and summaries of registered commands."""
    heading = Text()
    if console.width >= 55:
        heading.append(_ART + "\n\n", style="bold cyan")
    heading.append(f"AutoRecon {__version__}\n", style="bold")
    heading.append(f"Automated Reconnaissance Framework\nPython {platform.python_version()}")
    console.print(Panel(heading, border_style="cyan", expand=False))
    console.print("[green]Configuration loaded successfully.[/green] Environment initialized.")

    table = Table.grid(padding=(0, 2))
    table.add_column(style="cyan", no_wrap=True)
    table.add_column()
    for name, description in commands:
        table.add_row(name, description)
    console.print("\n[bold]Commands[/bold]")
    console.print(table)
    console.print("\nUse [cyan]--help[/cyan] to see available options.")
