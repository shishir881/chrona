"""Command-line entry point.

Stage 0 ships the entry point so the installed script imports cleanly. The real
``chrona run audit.toml`` command lands in Stage 3.
"""

from __future__ import annotations

from pathlib import Path

import typer

app = typer.Typer(add_completion=False, help="Chrona leakage auditor.")


@app.command()
def run(
    config: Path = typer.Argument(..., help="Path to audit.toml"),
    output_format: str = typer.Option("text", "--format", help="text or json"),
    strict: bool = typer.Option(False, "--strict", help="Fail on UNDETERMINED"),
) -> None:
    """Run an audit from a TOML configuration file (Stage 3)."""

    del config, output_format, strict
    typer.echo("The CLI arrives in Stage 3. Use chrona.audit() for now.", err=True)
    raise typer.Exit(code=3)


def main() -> None:
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
