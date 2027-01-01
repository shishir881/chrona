"""End-to-end CLI tests for the TOML-driven audit command."""

from __future__ import annotations

import json
from pathlib import Path

import click
import pytest
from typer.testing import CliRunner

from chrona.cli import app, main


def _write_csv(path: Path) -> None:
    lines = ["t,entity,y,x"]
    for index in range(6):
        lines.append(f"2024-01-01T0{index}:00:00Z,A,{index},{index * 2}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_config(
    tmp_path: Path,
    *,
    detectors: str | None = '["LK201"]',
    train: str = "[0, 1]",
    test: str = "[2, 3]",
    backend: str | None = None,
    extra: str = "",
) -> Path:
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    config = tmp_path / "audit.toml"
    lines = [
        'data = "data.csv"',
        'target = "y"',
        'time = "t"',
        'entity = "entity"',
    ]
    if detectors is not None:
        lines.append(f"detectors = {detectors}")
    if backend is not None:
        lines.append(f'backend = "{backend}"')
    if extra:
        lines.append(extra)
    lines.extend(["[split]", f"train = {train}", f"test = {test}"])
    config.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return config


def test_clear_text_report_exits_zero(tmp_path: Path) -> None:
    config = _write_config(tmp_path)
    result = CliRunner().invoke(app, ["run", str(config)])
    assert result.exit_code == 0
    assert "overall: CLEAR" in result.output
    assert "LK201" in result.output
    assert "scope:" in result.output


def test_leak_json_report_exits_one(tmp_path: Path) -> None:
    config = _write_config(tmp_path, train="[0, 2]", test="[1, 3]", extra='split_scope = "global"')
    result = CliRunner().invoke(app, ["run", str(config), "--format", "json"])
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["scope"]["split_scope"] == "global"
    assert payload["findings"][0]["evidence"]["details"]["scope"] == "global"
    assert payload["overall"] == "LEAK"
    assert payload["findings"][0]["code"] == "LK201"
    assert "evidence" in payload["findings"][0]
    assert result.output.startswith("{")
    assert result.output.endswith("}\n")


def test_json_output_is_deterministic_and_cli_overrides_scope(tmp_path: Path) -> None:
    config = _write_config(tmp_path, extra="seed = 1\ntime_budget_s = 5.0")
    runner = CliRunner()
    argv = [
        "run",
        str(config),
        "--format",
        "json",
        "--seed",
        "42",
        "--budget",
        "12.5",
    ]
    first = runner.invoke(app, argv)
    second = runner.invoke(app, argv)
    assert first.exit_code == second.exit_code == 0
    assert first.output == second.output
    scope = json.loads(first.output)["scope"]
    assert scope["seed"] == 42
    assert scope["time_budget_s"] == 12.5


def test_undetermined_needs_strict_mode_for_exit_two(tmp_path: Path) -> None:
    config = _write_config(tmp_path, detectors='["LK101"]')
    runner = CliRunner()
    relaxed = runner.invoke(app, ["run", str(config)])
    strict = runner.invoke(app, ["run", str(config), "--strict"])
    assert relaxed.exit_code == 0
    assert "UNDETERMINED" in relaxed.output
    assert strict.exit_code == 2
    assert "UNDETERMINED" in strict.output


def test_strict_depth_unmeasured_exits_two(tmp_path: Path) -> None:
    # LK202 returns CLEAR here because depth 0 is assumed, but ADR-004 makes
    # strict mode demand the stronger measured check.
    config = _write_config(tmp_path, detectors='["LK202"]')
    runner = CliRunner()
    relaxed = runner.invoke(app, ["run", str(config)])
    strict = runner.invoke(app, ["run", str(config), "--strict"])
    assert relaxed.exit_code == 0
    assert "overall: CLEAR" in relaxed.output
    assert strict.exit_code == 2


def test_strict_out_of_scope_exits_two(tmp_path: Path) -> None:
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    config = tmp_path / "audit.toml"
    config.write_text(
        'data = "data.csv"\ntarget = "missing"\ntime = "t"\n'
        'detectors = ["LK201"]\nsplit = { train = [0, 1], test = [2, 3] }\n',
        encoding="utf-8",
    )
    runner = CliRunner()
    assert runner.invoke(app, ["run", str(config)]).exit_code == 0
    strict = runner.invoke(app, ["run", str(config), "--strict"])
    assert strict.exit_code == 2
    assert "OUT_OF_SCOPE" in strict.output


def test_leak_exit_code_wins_in_strict_mode(tmp_path: Path) -> None:
    config = _write_config(tmp_path, train="[0, 2]", test="[1, 3]")
    result = CliRunner().invoke(app, ["run", str(config), "--strict"])
    assert result.exit_code == 1


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_both_backends_read_csv_and_detect_leak(tmp_path: Path, backend: str) -> None:
    config = _write_config(tmp_path, train="[0, 2]", test="[1, 3]", backend=backend)
    result = CliRunner().invoke(app, ["run", str(config), "--format", "json"])
    assert result.exit_code == 1
    payload = json.loads(result.output)
    assert payload["scope"]["backend"] == backend
    assert payload["overall"] == "LEAK"


def test_config_relative_import_strings_are_resolved(tmp_path: Path) -> None:
    helper = tmp_path / "local_features.py"
    helper.write_text("def identity(frame):\n    return frame\n", encoding="utf-8")
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    config = tmp_path / "audit.toml"
    config.write_text(
        'data = "data.csv"\ntarget = "y"\ntime = "t"\nentity = "entity"\n'
        'transform_fn = "local_features:identity"\n'
        'pipeline = "tests.cli_helpers:make_pipeline"\n'
        'detectors = ["LK201"]\n'
        "split = { train = [0, 1], test = [2, 3] }\n",
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["run", str(config)])
    assert result.exit_code == 0
    assert "overall: CLEAR" in result.output


@pytest.mark.parametrize(
    ("argv_builder", "fragment"),
    [
        (lambda config: ["run", str(config), "--format", "xml"], "--format"),
        (lambda config: ["run", str(config), "--bogus"], "No such option"),
        (lambda config: ["run"], "Missing argument"),
        (lambda config: ["run", str(config), "--seed", "abc"], "Invalid value"),
        (lambda config: ["run", str(config), "--budget", "0"], "--budget"),
        (lambda config: ["run", str(config), "--budget", "nan"], "--budget"),
    ],
)
def test_usage_errors_exit_three(
    tmp_path: Path,
    argv_builder: object,
    fragment: str,
) -> None:
    config = _write_config(tmp_path)
    build = argv_builder
    assert callable(build)
    result = CliRunner().invoke(app, build(config))
    assert result.exit_code == 3
    assert fragment in result.output


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("not valid toml [", "invalid TOML"),
        ('data = "missing.csv"\ntarget = "y"\ntime = "t"\n', "data file not found"),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nbogus = 1\n',
            "unknown configuration key",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ndetectors = ["LK999"]\n',
            "unknown detector",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'transform_fn = "tests.cli_helpers:not_callable"\n',
            "did not resolve to a callable",
        ),
    ],
)
def test_config_errors_exit_three(tmp_path: Path, text: str, fragment: str) -> None:
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    config = tmp_path / "audit.toml"
    config.write_text(text, encoding="utf-8")
    result = CliRunner().invoke(app, ["run", str(config)])
    assert result.exit_code == 3
    assert "Error:" in result.output
    assert fragment in result.output


@pytest.mark.parametrize("github_actions", [False, True])
def test_help_lists_command_and_options(
    monkeypatch: pytest.MonkeyPatch, github_actions: bool
) -> None:
    if github_actions:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        monkeypatch.setenv("CI", "true")
    else:
        monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
        monkeypatch.delenv("CI", raising=False)
    runner = CliRunner()
    root = runner.invoke(app, ["--help"])
    assert root.exit_code == 0
    assert "run" in click.unstyle(root.output)
    command = runner.invoke(app, ["run", "--help"])
    assert command.exit_code == 0
    output = click.unstyle(command.output)
    for option in ("--format", "--strict", "--seed", "--budget", "audit.toml"):
        assert option in output


def test_main_entrypoint_returns_and_exits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--help"]) is None
    assert "Chrona leakage auditor" in capsys.readouterr().out
    config = _write_config(tmp_path, train="[0, 2]", test="[1, 3]")
    with pytest.raises(SystemExit) as exc_info:
        main(["run", str(config), "--format", "json"])
    assert exc_info.value.code == 1
    assert '"overall":"LEAK"' in capsys.readouterr().out
