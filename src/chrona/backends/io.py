"""Data-file loading for the command-line interface.

Only the backend layer may import pandas or polars. This module imports them
lazily and selects whichever backend is installed when the caller asks for
``auto``. The other modules only see the returned native frame.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any, Final, Literal

BackendChoice = Literal["auto", "pandas", "polars"]
DataFormat = Literal["csv", "tsv", "parquet"]

_SUFFIX_FORMATS: Final[dict[str, DataFormat]] = {
    ".csv": "csv",
    ".tsv": "tsv",
    ".parquet": "parquet",
    ".pq": "parquet",
}


class DataLoadError(Exception):
    """A configured data file could not be read by the selected backend."""


def infer_format(path: Path, declared: DataFormat | None = None) -> DataFormat:
    """Resolve the data format from an explicit value or the file suffix."""

    if declared is not None:
        return declared
    suffix = path.suffix.lower()
    try:
        return _SUFFIX_FORMATS[suffix]
    except KeyError as exc:
        supported = ", ".join(sorted(_SUFFIX_FORMATS))
        raise DataLoadError(
            f"cannot infer data format from {path.name!r}; "
            f"use a supported suffix ({supported}) or set data_format"
        ) from exc


def _select_backend(choice: BackendChoice) -> Literal["pandas", "polars"]:
    if choice in {"pandas", "polars"}:
        try:
            importlib.import_module(choice)
        except ImportError as exc:
            raise DataLoadError(
                f"backend {choice!r} is not installed; install it or choose an installed backend"
            ) from exc
        return choice
    for candidate in ("pandas", "polars"):
        try:
            importlib.import_module(candidate)
        except ImportError:
            continue
        return candidate
    raise DataLoadError("neither pandas nor polars is installed")


def _parse_pandas_time(frame: Any, time_column: str | None) -> Any:
    import pandas as pd

    if time_column is None or time_column not in frame.columns:
        return frame
    series = frame[time_column]
    if not pd.api.types.is_string_dtype(series.dtype):
        return frame
    try:
        parsed = pd.to_datetime(series, utc=True, errors="raise", format="ISO8601")
    except (TypeError, ValueError, OverflowError):
        return frame
    result = frame.copy()
    result[time_column] = parsed
    return result


def _parse_polars_time(frame: Any, time_column: str | None) -> Any:
    import polars as pl

    if time_column is None or time_column not in frame.columns:
        return frame
    if not isinstance(frame.schema[time_column], pl.String):
        return frame
    try:
        return frame.with_columns(pl.col(time_column).str.to_datetime(time_zone="UTC"))
    except Exception:
        return frame


def _load_pandas(
    path: Path,
    data_format: DataFormat,
    time_column: str | None,
) -> Any:
    import pandas as pd

    if data_format == "csv":
        frame = pd.read_csv(path)
    elif data_format == "tsv":
        frame = pd.read_csv(path, sep="\t")
    else:
        frame = pd.read_parquet(path)
    return _parse_pandas_time(frame, time_column)


def _load_polars(
    path: Path,
    data_format: DataFormat,
    time_column: str | None,
) -> Any:
    import polars as pl

    if data_format == "csv":
        frame = pl.read_csv(path)
    elif data_format == "tsv":
        frame = pl.read_csv(path, separator="\t")
    else:
        frame = pl.read_parquet(path)
    return _parse_polars_time(frame, time_column)


def load_data(
    path: Path,
    *,
    backend: BackendChoice = "auto",
    data_format: DataFormat | None = None,
    time_column: str | None = None,
) -> Any:
    """Load a CSV, TSV, or Parquet file as a native pandas or polars frame.

    For text files, a string time column is parsed as UTC ISO-8601 datetimes
    when every value parses; otherwise the column is left unchanged so the
    audit can report the normal out-of-scope verdict. Loading errors raise
    :class:`DataLoadError` for the CLI to turn into a usage error.
    """

    if not path.is_file():
        raise DataLoadError(f"data file not found: {path}")
    resolved_format = infer_format(path, data_format)
    selected = _select_backend(backend)
    try:
        if selected == "pandas":
            return _load_pandas(path, resolved_format, time_column)
        return _load_polars(path, resolved_format, time_column)
    except DataLoadError:
        raise
    except ImportError as exc:
        raise DataLoadError(
            f"{selected} cannot read {resolved_format}: {exc}; install the required reader"
        ) from exc
    except Exception as exc:
        raise DataLoadError(
            f"could not read {path} as {resolved_format} with {selected}: "
            f"{type(exc).__name__}: {exc}"
        ) from exc


__all__ = ["BackendChoice", "DataFormat", "DataLoadError", "infer_format", "load_data"]
