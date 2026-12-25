"""Configuration parsing, validation, and backend file-loading tests."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
from tests.cli_helpers import identity

from chrona.backends.frames import Frame
from chrona.backends.io import DataLoadError, infer_format, load_data
from chrona.config import AuditConfig, ConfigError, load_config


def _write_csv(path: Path) -> None:
    lines = ["t,entity,y,x"]
    for index in range(6):
        lines.append(f"2024-01-01T0{index}:00:00Z,A,{index},{index * 2}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _config(tmp_path: Path, body: str) -> Path:
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    path = tmp_path / "audit.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_full_flat_config_and_relative_data_path(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        'data = "data.csv"\n'
        'data_format = "csv"\n'
        'backend = "pandas"\n'
        'target = "y"\n'
        'time = "t"\n'
        'entity = "entity"\n'
        "horizon = 2\n"
        'goal = "new_entities"\n'
        'row_semantics = "target"\n'
        "split = { train = [0, 1], test = [2, 3] }\n"
        'transform_fn = "tests.cli_helpers:identity"\n'
        'pipeline = "tests.cli_helpers:make_pipeline"\n'
        "seed = 7\n"
        "time_budget_s = 12.5\n"
        'detectors = ["LK201"]\n'
        '[availability_lags]\nprice = "6h"\nvolume = 30\n',
    )
    loaded = load_config(config)
    assert isinstance(loaded, AuditConfig)
    assert loaded.target == "y"
    assert loaded.time == "t"
    assert loaded.entity == "entity"
    assert loaded.horizon == 2
    assert loaded.goal == "new_entities"
    assert loaded.row_semantics == "target"
    assert loaded.split == ((0, 1), (2, 3))
    assert loaded.availability_lags == {"price": "6h", "volume": 30}
    assert loaded.seed == 7
    assert loaded.time_budget_s == 12.5
    assert loaded.detectors == ("LK201",)
    assert loaded.transform_fn is identity
    assert loaded.pipeline is not None
    frame = Frame(loaded.data)
    assert frame.columns() == ["t", "entity", "y", "x"]
    assert frame.schema()["t"] == "datetime"


def test_audit_table_wrapper_and_cli_overrides(tmp_path: Path) -> None:
    config = _config(
        tmp_path,
        "[audit]\n"
        'data = "data.csv"\n'
        'target = "y"\n'
        'time = "t"\n'
        "seed = 1\n"
        "budget = 5\n",
    )
    loaded = load_config(config, seed_override=99, budget_override=2.5)
    assert loaded.seed == 99
    assert loaded.time_budget_s == 2.5
    assert loaded.horizon == 1
    assert loaded.goal == "future_time"
    assert loaded.row_semantics is None
    assert loaded.split is None
    assert loaded.detectors is None


def test_minimal_config_defaults(tmp_path: Path) -> None:
    config = _config(tmp_path, 'data = "data.csv"\ntarget = "y"\ntime = "t"\n')
    loaded = load_config(config)
    assert loaded.entity is None
    assert loaded.horizon == 1
    assert loaded.goal == "future_time"
    assert loaded.row_semantics is None
    assert loaded.split is None
    assert loaded.transform_fn is None
    assert loaded.pipeline is None
    assert loaded.availability_lags is None
    assert loaded.seed == 0
    assert loaded.time_budget_s == 60.0
    assert loaded.detectors is None


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_text_loading_parses_time_for_both_backends(tmp_path: Path, backend: str) -> None:
    path = tmp_path / "data.csv"
    _write_csv(path)
    frame = Frame(load_data(path, backend=backend, time_column="t"))
    assert frame.schema()["t"] == "datetime"
    assert frame.column("t")[0].isoformat().startswith("2024-01-01T00:00:00")


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_tsv_loading_both_backends(tmp_path: Path, backend: str) -> None:
    path = tmp_path / "data.tsv"
    path.write_text("t\tx\n0\t1\n1\t2\n", encoding="utf-8")
    frame = Frame(load_data(path, backend=backend))
    assert frame.columns() == ["t", "x"]
    assert frame.column("x") == [1, 2]


def test_explicit_data_format_and_suffix_inference(tmp_path: Path) -> None:
    path = tmp_path / "data.txt"
    _write_csv(path)
    frame = Frame(load_data(path, backend="polars", data_format="csv", time_column="t"))
    assert frame.schema()["t"] == "datetime"
    assert infer_format(Path("x.csv")) == "csv"
    assert infer_format(Path("x.tsv")) == "tsv"
    assert infer_format(Path("x.parquet")) == "parquet"
    assert infer_format(Path("x.pq")) == "parquet"
    assert infer_format(Path("x.any"), "csv") == "csv"


def test_unknown_suffix_is_a_load_error(tmp_path: Path) -> None:
    path = tmp_path / "data.txt"
    path.write_text("x\n1\n", encoding="utf-8")
    with pytest.raises(DataLoadError, match="cannot infer data format"):
        load_data(path)


def test_empty_csv_is_a_load_error(tmp_path: Path) -> None:
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(DataLoadError, match="could not read"):
        load_data(path, backend="pandas")


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_unparsable_time_column_is_left_unchanged(tmp_path: Path, backend: str) -> None:
    path = tmp_path / "data.csv"
    path.write_text("t,x\nnot-a-date,1\nstill-bad,2\n", encoding="utf-8")
    frame = Frame(load_data(path, backend=backend, time_column="t"))
    assert frame.schema()["t"] == "string"


def test_missing_backends_are_load_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "data.csv"
    _write_csv(path)
    real_import = importlib.import_module

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name in {"pandas", "polars"}:
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("chrona.backends.io.importlib.import_module", fake_import)
    with pytest.raises(DataLoadError, match="neither pandas nor polars"):
        load_data(path)
    with pytest.raises(DataLoadError, match="not installed"):
        load_data(path, backend="pandas")


def test_missing_and_directory_config_paths(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="config file not found"):
        load_config(tmp_path / "missing.toml")
    with pytest.raises(ConfigError, match="not a file"):
        load_config(tmp_path)


@pytest.mark.parametrize(
    ("body", "fragment"),
    [
        ("not toml [", "invalid TOML"),
        ('data = "data.csv"\ntarget = "y"\n', "missing required key 'time'"),
        ('data = "data.csv"\ntime = "t"\n', "missing required key 'target'"),
        ('target = "y"\ntime = "t"\n', "missing required key 'data'"),
        ('data = ""\ntarget = "y"\ntime = "t"\n', "non-empty string"),
        ('data = "data.csv"\ntarget = 1\ntime = "t"\n', "non-empty string"),
        ('data = "data.csv"\ntarget = "y"\ntime = "t"\nentity = 1\n', "non-empty string"),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nunknown = 1\n',
            "unknown configuration key",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n[audit]\nseed = 1\n',
            "either top-level keys",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nhorizon = 0\n',
            "horizon",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nhorizon = true\n',
            "integer",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ngoal = "later"\n',
            "goal",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' 'row_semantics = "future"\n',
            "row_semantics",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nbackend = "numpy"\n',
            "backend",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ndata_format = "xml"\n',
            "data_format",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nseed = true\n',
            "seed",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' "time_budget_s = 5\nbudget = 5\n",
            "only one of",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ntime_budget_s = "5"\n',
            "number",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nbudget = -1\n',
            "positive finite",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\nsplit = "bad"\n',
            "must be a table",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' "[split]\ntrain = [0, 1]\n",
            "missing 'test'",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            "[split]\ntrain = [0]\ntest = [1]\nextra = 1\n",
            "unknown split key",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' '[split]\ntrain = "0"\ntest = [1]\n',
            "array of integers",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            "split = { train = [true], test = [1] }\n",
            "split.train",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' 'availability_lags = "6h"\n',
            "must be a table",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' "[availability_lags]\nprice = true\n",
            "availability_lags.price",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ndetectors = []\n',
            "non-empty array",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ndetectors = "LK201"\n',
            "non-empty array",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ndetectors = [1]\n',
            "non-empty string",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n' 'detectors = ["LK999"]\n',
            "unknown detector",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\ntransform_fn = "abc"\n',
            "import string",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'transform_fn = "no_such_chrona_module:fn"\n',
            "cannot import module",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'transform_fn = "tests.cli_helpers:missing"\n',
            "cannot be resolved",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'transform_fn = "tests.cli_helpers:not_callable"\n',
            "did not resolve to a callable",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'pipeline = "tests.cli_helpers:broken_pipeline"\n',
            "factory failed",
        ),
        (
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'pipeline = "tests.cli_helpers:none_pipeline"\n',
            "returned None",
        ),
        (
            'data = "data.txt"\ntarget = "y"\ntime = "t"\n',
            "cannot infer data format",
        ),
        (
            'data = "missing.csv"\ntarget = "y"\ntime = "t"\n',
            "data file not found",
        ),
    ],
)
def test_invalid_configs_raise_config_error(tmp_path: Path, body: str, fragment: str) -> None:
    if not (tmp_path / "data.csv").exists():
        _write_csv(tmp_path / "data.csv")
    if not (tmp_path / "data.txt").exists():
        (tmp_path / "data.txt").write_text("x\n1\n", encoding="utf-8")
    path = tmp_path / "audit.toml"
    path.write_text(body, encoding="utf-8")
    with pytest.raises(ConfigError, match=fragment):
        load_config(path)


def test_invalid_cli_override_values(tmp_path: Path) -> None:
    config = _config(tmp_path, 'data = "data.csv"\ntarget = "y"\ntime = "t"\n')
    with pytest.raises(ConfigError, match="--seed"):
        load_config(config, seed_override=True)  # type: ignore[arg-type]
    with pytest.raises(ConfigError, match="--budget"):
        load_config(config, budget_override=0.0)
