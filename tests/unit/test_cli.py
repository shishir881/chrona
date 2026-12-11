"""CLI stub tests (the real command arrives in Stage 3)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from chrona.cli import app


def test_run_reports_stage_three_usage_error(tmp_path: Path) -> None:
    config = tmp_path / "audit.toml"
    config.write_text("target = 'y'\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["run", str(config)])
    assert result.exit_code == 3
    assert "Stage 3" in result.output


def test_help_lists_run() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "run" in result.output
