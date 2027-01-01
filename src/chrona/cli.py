"""Command-line entry point for TOML-driven audits."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated, Any

import click
import typer
from typer.core import TyperGroup

from chrona.api import audit
from chrona.config import ConfigError, load_config


class _ChronaGroup(TyperGroup):
    """Map Click usage errors to exit 3 while preserving audit exit codes."""

    def main(
        self,
        args: Sequence[str] | None = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        windows_expand_args: bool = True,
        **extra: Any,
    ) -> Any:
        del standalone_mode
        try:
            result = super().main(
                args=args,
                prog_name=prog_name,
                complete_var=complete_var,
                standalone_mode=False,
                windows_expand_args=windows_expand_args,
                **extra,
            )
        except click.exceptions.Exit as exc:
            if exc.exit_code:
                raise SystemExit(exc.exit_code) from None
            return None
        except click.ClickException as exc:
            exc.show()
            raise SystemExit(3) from None
        if isinstance(result, int) and result != 0:
            raise SystemExit(result)
        return result


app = typer.Typer(cls=_ChronaGroup, add_completion=False, help="Chrona leakage auditor.")


@app.callback()
def _root() -> None:
    """Keep the CLI a command group so `chrona run ...` stays stable."""


@app.command()
def run(
    config: Annotated[Path, typer.Argument(help="Path to audit.toml")],
    output_format: Annotated[str, typer.Option("--format", help="text or json")] = "text",
    strict: Annotated[
        bool,
        typer.Option(
            "--strict",
            help="Exit 2 for a non-CLEAR report or unmeasured look-ahead depth",
        ),
    ] = False,
    seed: Annotated[int | None, typer.Option("--seed", help="Override the config seed")] = None,
    budget: Annotated[
        float | None,
        typer.Option("--budget", help="Override the config time budget in seconds"),
    ] = None,
) -> None:
    """Run an audit from a TOML configuration file."""

    if output_format not in {"text", "json"}:
        typer.echo("Error: --format must be 'text' or 'json'", err=True)
        raise typer.Exit(code=3)
    try:
        cfg = load_config(config, seed_override=seed, budget_override=budget)
        report = audit(
            cfg.data,
            target=cfg.target,
            time=cfg.time,
            entity=cfg.entity,
            horizon=cfg.horizon,
            goal=cfg.goal,
            split_scope=cfg.split_scope,
            row_semantics=cfg.row_semantics,
            split=cfg.split,
            transform_fn=cfg.transform_fn,
            pipeline=cfg.pipeline,
            availability_lags=cfg.availability_lags,
            seed=cfg.seed,
            time_budget_s=cfg.time_budget_s,
            detectors=cfg.detectors,
        )
    except (ConfigError, ValueError) as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=3) from None

    typer.echo(report.to_json() if output_format == "json" else report.to_text())
    exit_code = report.exit_code(strict=strict)
    if exit_code:
        raise typer.Exit(code=exit_code)


def main(argv: Sequence[str] | None = None) -> None:
    """Console-script entry point; exits nonzero from the audit verdict."""

    if argv is None:
        app(prog_name="chrona")
    else:
        app(args=list(argv), prog_name="chrona")


if __name__ == "__main__":  # pragma: no cover
    main()
