"""TOML configuration loading and validation for the CLI.

The TOML surface mirrors :func:`chrona.api.audit`. Callables cannot be encoded
in TOML, so ``transform_fn`` and ``pipeline`` use ``module:attribute`` import
strings (ADR-029). Backend imports live in :mod:`chrona.backends.io`.
"""

from __future__ import annotations

import importlib
import math
import sys
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Literal, cast

from chrona.backends.io import BackendChoice, DataFormat, DataLoadError, load_data
from chrona.detectors.registry import all_detectors

Goal = Literal["future_time", "new_entities"]
RowSemantics = Literal["origin", "target"]

_ALLOWED_KEYS: Final[frozenset[str]] = frozenset(
    {
        "data",
        "data_format",
        "backend",
        "target",
        "time",
        "entity",
        "horizon",
        "goal",
        "split_scope",
        "row_semantics",
        "split",
        "transform_fn",
        "pipeline",
        "availability_lags",
        "seed",
        "time_budget_s",
        "budget",
        "detectors",
    }
)


class ConfigError(ValueError):
    """A CLI configuration or input file is invalid."""


@dataclass(frozen=True, slots=True)
class AuditConfig:
    """Validated audit configuration with the loaded native input frame."""

    data: Any
    target: str
    time: str
    entity: str | None
    horizon: int
    goal: Goal
    row_semantics: RowSemantics | None
    split: tuple[tuple[int, ...], tuple[int, ...]] | None
    transform_fn: Callable[[Any], Any] | None
    pipeline: Any
    availability_lags: dict[str, str | int | float] | None
    seed: int
    time_budget_s: float
    detectors: tuple[str, ...] | None
    split_scope: Literal["global", "entity"] | None = None


def _normalise_root(raw: object) -> Mapping[str, Any]:
    if not isinstance(raw, dict):
        raise ConfigError("configuration root must be a TOML table")
    root = cast(dict[str, Any], raw)
    if "audit" in root:
        if len(root) != 1 or not isinstance(root["audit"], dict):
            raise ConfigError("use either top-level keys or a single [audit] table, not both")
        return cast(dict[str, Any], root["audit"])
    return root


def _check_unknown(data: Mapping[str, Any]) -> None:
    unknown = sorted(set(data) - _ALLOWED_KEYS)
    if unknown:
        raise ConfigError(f"unknown configuration key(s): {', '.join(unknown)}")


def _required_string(data: Mapping[str, Any], key: str) -> str:
    if key not in data:
        raise ConfigError(f"missing required key {key!r}")
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key!r} must be a non-empty string")
    return value.strip()


def _optional_string(data: Mapping[str, Any], key: str) -> str | None:
    if key not in data:
        return None
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key!r} must be a non-empty string")
    return value.strip()


def _int_value(value: object, key: str, *, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{key!r} must be an integer")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{key!r} must be >= {minimum}")
    return value


def _budget_value(value: object, key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{key!r} must be a number")
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ConfigError(f"{key!r} must be a positive finite number")
    return number


def _parse_split(data: Mapping[str, Any]) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    if "split" not in data:
        return None
    raw = data["split"]
    if not isinstance(raw, dict):
        raise ConfigError("'split' must be a table with 'train' and 'test' arrays")
    split_table = cast(dict[str, Any], raw)
    unknown = sorted(set(split_table) - {"train", "test"})
    if unknown:
        raise ConfigError(f"unknown split key(s): {', '.join(unknown)}")
    parsed: dict[str, tuple[int, ...]] = {}
    for name in ("train", "test"):
        if name not in split_table:
            raise ConfigError(f"split is missing {name!r}")
        values = split_table[name]
        if not isinstance(values, list):
            raise ConfigError(f"split.{name} must be an array of integers")
        parsed[name] = tuple(
            _int_value(value, f"split.{name}[]") for value in cast(list[object], values)
        )
    return parsed["train"], parsed["test"]


def _parse_lags(data: Mapping[str, Any]) -> dict[str, str | int | float] | None:
    if "availability_lags" not in data:
        return None
    raw = data["availability_lags"]
    if not isinstance(raw, dict):
        raise ConfigError("'availability_lags' must be a table of column to lag")
    lags: dict[str, str | int | float] = {}
    for column, value in raw.items():
        if not isinstance(column, str) or not column:
            raise ConfigError("availability_lags keys must be non-empty strings")
        if isinstance(value, bool) or not isinstance(value, str | int | float):
            raise ConfigError(
                f"availability_lags.{column} must be a duration string or number of seconds"
            )
        lags[column] = value
    return lags


def _parse_choice(
    data: Mapping[str, Any],
    key: str,
    allowed: tuple[str, ...],
    default: str,
) -> str:
    value = data.get(key, default)
    if not isinstance(value, str) or value not in allowed:
        raise ConfigError(f"{key!r} must be one of: {', '.join(allowed)}")
    return value


def _parse_detectors(data: Mapping[str, Any]) -> tuple[str, ...] | None:
    if "detectors" not in data:
        return None
    raw = data["detectors"]
    if not isinstance(raw, list) or not raw:
        raise ConfigError("'detectors' must be a non-empty array of detector codes")
    codes: list[str] = []
    for value in cast(list[object], raw):
        if not isinstance(value, str) or not value:
            raise ConfigError("each detector must be a non-empty string")
        codes.append(value)
    available = {cls.code for cls in all_detectors()}
    unknown = sorted(set(codes) - available)
    if unknown:
        raise ConfigError(f"unknown detector code(s): {', '.join(unknown)}")
    return tuple(codes)


def _resolve_import(spec: str, field: str, *, base_dir: Path) -> Any:
    module_name, separator, attribute = spec.partition(":")
    if not separator or not module_name or not attribute or ":" in attribute:
        raise ConfigError(f"{field!r} must be an import string 'module:attribute'")
    text_path = str(base_dir)
    if text_path not in sys.path:
        sys.path.insert(0, text_path)
    try:
        module = importlib.import_module(module_name)
    except (ImportError, ValueError) as exc:
        raise ConfigError(f"{field}: cannot import module {module_name!r}: {exc}") from exc
    value: Any = module
    try:
        for part in attribute.split("."):
            if not part:
                raise AttributeError(attribute)
            value = getattr(value, part)
    except AttributeError as exc:
        raise ConfigError(f"{field}: {spec!r} cannot be resolved") from exc
    return value


def _resolve_transform(
    data: Mapping[str, Any],
    *,
    base_dir: Path,
) -> Callable[[Any], Any] | None:
    spec = _optional_string(data, "transform_fn")
    if spec is None:
        return None
    value = _resolve_import(spec, "transform_fn", base_dir=base_dir)
    if not callable(value):
        raise ConfigError(f"transform_fn: {spec!r} did not resolve to a callable")
    return cast(Callable[[Any], Any], value)


def _is_fitted_pipeline_candidate(value: Any) -> bool:
    return all(callable(getattr(value, name, None)) for name in ("fit", "transform", "get_params"))


def _resolve_pipeline(data: Mapping[str, Any], *, base_dir: Path) -> Any:
    spec = _optional_string(data, "pipeline")
    if spec is None:
        return None
    value: Any = _resolve_import(spec, "pipeline", base_dir=base_dir)
    if callable(value) and not _is_fitted_pipeline_candidate(value):
        try:
            value = value()
        except Exception as exc:
            raise ConfigError(
                f"pipeline factory {spec!r} failed: {type(exc).__name__}: {exc}"
            ) from exc
        if value is None:
            raise ConfigError(f"pipeline factory {spec!r} returned None")
    return value


def _read_toml(path: Path) -> Mapping[str, Any]:
    if not path.exists():
        raise ConfigError(f"config file not found: {path}")
    if not path.is_file():
        raise ConfigError(f"config path is not a file: {path}")
    try:
        with path.open("rb") as handle:
            return _normalise_root(tomllib.load(handle))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc


def _backend_choice(data: Mapping[str, Any]) -> BackendChoice:
    value = _parse_choice(data, "backend", ("auto", "pandas", "polars"), "auto")
    return cast(BackendChoice, value)


def _data_format(data: Mapping[str, Any]) -> DataFormat | None:
    if "data_format" not in data:
        return None
    value = data["data_format"]
    if not isinstance(value, str) or value not in {"csv", "tsv", "parquet"}:
        raise ConfigError("'data_format' must be one of: csv, tsv, parquet")
    return cast(DataFormat, value)


def load_config(
    path: str | Path,
    *,
    seed_override: int | None = None,
    budget_override: float | None = None,
) -> AuditConfig:
    """Read and validate an ``audit.toml`` file and load its input data.

    CLI overrides take precedence over ``seed`` and ``time_budget_s`` (or its
    ``budget`` alias). All failures raise :class:`ConfigError`.
    """

    config_path = Path(path).expanduser()
    raw = _read_toml(config_path)
    _check_unknown(raw)
    base_dir = config_path.resolve().parent

    data_value = _required_string(raw, "data")
    target = _required_string(raw, "target")
    time = _required_string(raw, "time")
    entity = _optional_string(raw, "entity")
    horizon = _int_value(raw.get("horizon", 1), "horizon", minimum=1)
    split_scope = (
        cast(
            Literal["global", "entity"],
            _parse_choice(raw, "split_scope", ("global", "entity"), "global"),
        )
        if "split_scope" in raw
        else None
    )
    goal = cast(Goal, _parse_choice(raw, "goal", ("future_time", "new_entities"), "future_time"))
    row_semantics: RowSemantics | None = None
    if "row_semantics" in raw:
        row_semantics = cast(
            RowSemantics, _parse_choice(raw, "row_semantics", ("origin", "target"), "origin")
        )
    split = _parse_split(raw)
    lags = _parse_lags(raw)
    detectors = _parse_detectors(raw)
    backend = _backend_choice(raw)
    data_format = _data_format(raw)

    seed = _int_value(raw["seed"], "seed") if "seed" in raw else 0
    if seed_override is not None:
        seed = _int_value(seed_override, "--seed")

    if "budget" in raw and "time_budget_s" in raw:
        raise ConfigError("set only one of 'time_budget_s' or 'budget'")
    if "time_budget_s" in raw:
        budget = _budget_value(raw["time_budget_s"], "time_budget_s")
    elif "budget" in raw:
        budget = _budget_value(raw["budget"], "budget")
    else:
        budget = 60.0
    if budget_override is not None:
        budget = _budget_value(budget_override, "--budget")

    transform_fn = _resolve_transform(raw, base_dir=base_dir)
    pipeline = _resolve_pipeline(raw, base_dir=base_dir)

    data_path = Path(data_value).expanduser()
    if not data_path.is_absolute():
        data_path = base_dir / data_path
    try:
        data = load_data(
            data_path,
            backend=backend,
            data_format=data_format,
            time_column=time,
        )
    except DataLoadError as exc:
        raise ConfigError(str(exc)) from exc

    return AuditConfig(
        data=data,
        target=target,
        time=time,
        entity=entity,
        horizon=horizon,
        goal=goal,
        split_scope=split_scope,
        row_semantics=row_semantics,
        split=split,
        transform_fn=transform_fn,
        pipeline=pipeline,
        availability_lags=lags,
        seed=seed,
        time_budget_s=budget,
        detectors=detectors,
    )


__all__ = ["AuditConfig", "ConfigError", "load_config"]
