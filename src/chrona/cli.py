"""Command-line entry point.

Stage 0 ships the entry point so the installed script imports cleanly. The real
``chrona run audit.toml`` command lands in Stage 3.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

app = typer.Typer(add_completion=False, help="Chrona leakage auditor.")


@app.callback()
def _root() -> None:
    """Keep the CLI a command group so `chrona run ...` stays stable."""


@app.command()
def run(
    config: Annotated[Path, typer.Argument(help="Path to audit.toml")],
    output_format: Annotated[str, typer.Option("--format", help="text or json")] = "text",
    strict: Annotated[bool, typer.Option("--strict", help="Fail on UNDETERMINED")] = False,
) -> None:
    """Run an audit from a TOML configuration file (Stage 3)."""

    del config, output_format, strict
    typer.echo("The CLI arrives in Stage 3. Use chrona.audit() for now.", err=True)
    raise typer.Exit(code=3)


def main() -> None:
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
