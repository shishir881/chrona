"""Narwhals-backed frame adapter for pandas and polars.

Only this module (and ``arrays.py``) may import pandas or polars, and it imports
them lazily so Chrona works when exactly one of them is installed. Everything
else in Chrona talks to :class:`Frame`.
"""

from __future__ import annotations

import contextlib
import math
import zlib
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from typing import Any, Final, Literal

import narwhals as nw
import numpy as np

from chrona.backends._common import (
    AlignmentError,
    FrameError,
    RowDiff,
    TemporalPoint,
    UnsupportedBackendError,
    canonical_fingerprint,
    effective_alteration,
    exact_temporal_key,
    exact_value_key,
    freeze,
    hash_values,
    is_missing,
    quantile_index,
    temporal_order_key,
    unique_in_order,
    values_equal,
)

AlterMode = Literal["noise", "flip", "missing"]
_NULL_SENTINEL: Final = "__chrona_null__"


def _backend_of(native: Any) -> str:
    module = type(native).__module__.split(".")[0]
    if module in {"pandas", "polars"}:
        return module
    raise UnsupportedBackendError(f"unsupported frame type: {type(native).__name__}")


def _kind_of_dtype(dtype: Any) -> str:
    if dtype == nw.Boolean:
        return "bool"
    if dtype == nw.String:
        return "string"
    if dtype == nw.Categorical:
        return "categorical"
    if dtype == nw.Date:
        return "date"
    if isinstance(dtype, nw.Datetime) or dtype == nw.Datetime:
        return "datetime"
    if dtype == nw.Duration:
        return "duration"
    if dtype.is_numeric():
        return "numeric"
    return "other"


def _rotate(value: Any, observed: Sequence[Any], step: int = 1) -> Any:
    if not observed:
        return value
    keys = [freeze(item) for item in observed]
    try:
        index = keys.index(freeze(value))
    except ValueError:
        return observed[0]
    return observed[(index + step) % len(observed)]


def _alter_one(
    value: Any,
    kind: str,
    mode: AlterMode,
    rng: np.random.Generator,
    observed: Sequence[Any],
    scale: float,
) -> Any:
    if is_missing(value):
        return value
    if mode == "missing":
        return None
    if mode == "flip":
        if kind == "numeric":
            return -value
        if kind == "bool":
            return not bool(value)
        if kind in {"datetime", "date", "duration"}:
            return value - timedelta(days=365)
        return _rotate(value, observed, step=1)
    # noise
    if kind == "numeric":
        return value + float(rng.normal()) * scale
    if kind == "bool":
        return bool(rng.integers(0, 2))
    if kind == "datetime":
        return value + timedelta(days=365)
    if kind == "date":
        return value + timedelta(days=365)
    if kind == "duration":
        return value + timedelta(days=365)
    return _rotate(value, observed, step=1)


def _cutoff_lookup(cutoffs: Mapping[Any, Any]) -> dict[Any, Any]:
    return {freeze(key): value for key, value in cutoffs.items()}


class Frame:
    """Backend-neutral wrapper around a pandas or polars eager frame."""

    __slots__ = ("_df", "_native")

    def __init__(self, native: Any) -> None:
        backend = _backend_of(native)
        del backend
        wrapped = nw.from_native(native)
        if hasattr(wrapped, "collect"):
            wrapped = wrapped.collect()
        self._df: Any = wrapped
        self._native: Any = wrapped.to_native()

    @classmethod
    def _from_wrapped(cls, wrapped: Any) -> Frame:
        obj = cls.__new__(cls)
        obj._df = wrapped
        obj._native = wrapped.to_native()
        return obj

    @classmethod
    def from_native(cls, native: Any) -> Frame:
        return cls(native)

    # -- introspection -------------------------------------------------
    def backend(self) -> str:
        return _backend_of(self._native)

    def columns(self) -> list[str]:
        return [str(name) for name in self._df.columns]

    def height(self) -> int:
        return int(self._df.shape[0])

    def is_empty(self) -> bool:
        return self.height() == 0

    def column(self, name: str) -> list[Any]:
        if name not in self.columns():
            raise FrameError(f"column not found: {name}")
        return list(self._df[name].to_list())

    def exact_column_keys(self, name: str) -> list[bytes | None]:
        """Use native temporal precision and strict scalar encodings for duplicate checks."""
        series = self._native[name]
        if self.backend() == "pandas":
            import pandas as pd

            keys: list[bytes | None] = []
            for value in series.tolist():
                if isinstance(value, pd.Timestamp | pd.Timedelta):
                    raw = value.asm8
                    unit, multiplier = np.datetime_data(raw.dtype)
                    keys.append(
                        exact_temporal_key(
                            int(raw.astype("int64")) * multiplier,
                            unit,
                            duration=isinstance(value, pd.Timedelta),
                            aware=isinstance(value, pd.Timestamp) and value.tzinfo is not None,
                        )
                    )
                else:
                    keys.append(exact_value_key(value))
            return keys
        import polars as pl

        dtype = series.dtype
        if isinstance(dtype, pl.Datetime | pl.Duration):
            return [
                exact_value_key(None)
                if value is None
                else exact_temporal_key(
                    value,
                    dtype.time_unit,
                    duration=isinstance(dtype, pl.Duration),
                    aware=isinstance(dtype, pl.Datetime) and dtype.time_zone is not None,
                )
                for value in series.to_physical().to_list()
            ]
        return [exact_value_key(value) for value in series.to_list()]

    def has_submicrosecond_time(self, name: str) -> bool:
        dtype = self._df.schema.get(name)
        if not isinstance(dtype, nw.Datetime | nw.Duration) or dtype.time_unit != "ns":
            return False
        series = self._native[name]
        if self.backend() == "polars":
            ticks = np.asarray(series.to_physical().drop_nulls().to_numpy())
        else:
            native_ticks = getattr(series.array, "asi8", None)
            if native_ticks is None:
                return any(
                    temporal_order_key(key) % 1000
                    for key in self.exact_column_keys(name)
                    if key != exact_value_key(None)
                )
            ticks = np.asarray(native_ticks)
            ticks = ticks[ticks != np.iinfo(np.int64).min]
        return bool(np.any(ticks % 1000 != 0))

    def time_values(self, name: str, *, exact: bool = False) -> list[Any]:
        """Preserve native temporal ticks when Python scalar precision is insufficient."""
        if not exact and not self.has_submicrosecond_time(name):
            return self.column(name)
        missing = exact_value_key(None)
        return [
            None if key == missing else TemporalPoint.from_key(key)
            for key in self.exact_column_keys(name)
        ]

    def time_cutoff(self, name: str, cutoff: Any) -> Any:
        """Normalize a cutoff to the same precision as its native time axis."""
        if (
            is_missing(cutoff)
            or isinstance(cutoff, TemporalPoint)
            or not self.has_submicrosecond_time(name)
        ):
            return cutoff
        if type(cutoff).__module__.split(".")[0] == "pandas" and hasattr(cutoff, "asm8"):
            raw = cutoff.asm8
            unit, multiplier = np.datetime_data(raw.dtype)
            key = exact_temporal_key(
                int(raw.astype("int64")) * multiplier,
                unit,
                duration=isinstance(cutoff, timedelta),
                aware=isinstance(cutoff, datetime) and cutoff.tzinfo is not None,
            )
        else:
            key = exact_value_key(cutoff)
        return TemporalPoint.from_key(key)

    def column_dtype(self, name: str) -> str:
        """Native dtype signature, for checking schema preservation within a backend."""
        if name not in self.columns():
            raise FrameError(f"column not found: {name}")
        return repr(self._native[name].dtype)

    def schema(self) -> dict[str, str]:
        return {str(name): _kind_of_dtype(dtype) for name, dtype in self._df.schema.items()}

    def to_native(self) -> Any:
        return self._native

    def feature_input(self, columns: Sequence[str], *, named: bool) -> Any:
        """Select estimator features in fitted order, keeping native names if needed."""
        selected = self._df.select(list(columns))
        return selected.to_native() if named else selected.to_numpy()

    def take(self, positions: Sequence[int]) -> Frame:
        positions = list(positions)
        if not positions:
            return Frame._from_wrapped(self._df.head(0))
        height = self.height()
        if any(position < 0 or position >= height for position in positions):
            raise FrameError("row position out of range")
        if self.backend() == "pandas":
            return Frame._from_wrapped(nw.from_native(self._native.iloc[positions]))
        return Frame._from_wrapped(nw.from_native(self._native[positions]))

    def _comparison_array(self, name: str) -> np.ndarray[Any, Any] | None:
        """Native values whose scalar comparison and encoding are lossless here."""
        dtype = self._df.schema.get(name)
        if dtype == nw.Float64:
            values = np.asarray(self._native[name].to_numpy())
            return values if values.dtype == np.dtype("float64") else None
        if not isinstance(dtype, nw.Datetime) or getattr(dtype, "time_zone", "unknown") is not None:
            return None
        values = np.asarray(self._native[name].to_numpy())
        if values.dtype.kind != "M":
            return None
        unit, multiplier = np.datetime_data(values.dtype)
        if unit not in {"s", "ms", "us", "ns"} or multiplier != 1:
            return None
        present = values[~np.isnat(values)]
        # Keep the fast path inside the canonical encoding's datetime range.
        # Finer timestamps use exact native temporal keys in the fallback.
        if (
            (unit == "ns" and np.any(present.view("int64") % 1000 != 0))
            or np.any(present < np.datetime64("1678-01-01", "us").astype(values.dtype))
            or np.any(present >= np.datetime64("2262-01-01", "us").astype(values.dtype))
        ):
            return None
        return values

    def time_positions(
        self, name: str, cutoff: Any, relation: Literal["before", "after", "equal"]
    ) -> list[int] | None:
        """Select time positions at native precision when the axis supports it."""
        cutoff = self.time_cutoff(name, cutoff)
        if isinstance(cutoff, TemporalPoint):
            positions = []
            for index, value in enumerate(self.time_values(name, exact=True)):
                if value is None:
                    continue
                if (value.duration, value.aware) != (cutoff.duration, cutoff.aware):
                    raise FrameError("time cutoff has incompatible temporal semantics")
                if (
                    (relation == "before" and value <= cutoff)
                    or (relation == "after" and value > cutoff)
                    or (relation == "equal" and value == cutoff)
                ):
                    positions.append(index)
            return positions
        if not isinstance(cutoff, datetime) or cutoff.tzinfo is not None:
            return None
        if type(cutoff) is not datetime and not (
            type(cutoff).__name__ == "Timestamp"
            and type(cutoff).__module__.split(".")[0] == "pandas"
        ):
            return None
        if getattr(cutoff, "nanosecond", 0):
            return None
        values = self._comparison_array(name)
        if values is None or values.dtype.kind != "M":
            return None
        point = np.datetime64(cutoff, "us")
        if not np.datetime64("1678-01-01", "us") <= point < np.datetime64("2262-01-01", "us"):
            return None
        if relation == "before":
            mask = values <= point
        elif relation == "after":
            mask = values > point
        else:
            mask = values == point
        return np.flatnonzero(mask).tolist()

    def _identical_comparison_columns(self, other: Frame) -> bool:
        names = self._df.columns
        if (
            self.height() != other.height()
            or names != other._df.columns
            or not all(type(name) is str for name in names)
        ):
            return False
        for name in names:
            left, right = self._comparison_array(name), other._comparison_array(name)
            if (
                left is None
                or right is None
                or left.dtype != right.dtype
                or left.tobytes() != right.tobytes()
            ):
                return False
        return True

    # -- selection -----------------------------------------------------
    def sort_by(self, keys: list[str]) -> Frame:
        return Frame._from_wrapped(self._df.sort(keys))

    def slice_time(
        self,
        col: str,
        before: Any = None,
        after: Any = None,
    ) -> Frame:
        expr = ~nw.col(col).is_null()
        if before is not None:
            expr = expr & (nw.col(col) <= before)
        if after is not None:
            expr = expr & (nw.col(col) > after)
        return Frame._from_wrapped(self._df.filter(expr))

    def per_entity_cutoff(self, entity: str | None, time: str, q: float) -> Mapping[Any, Any]:
        if time not in self.columns():
            raise FrameError(f"time column not found: {time}")
        if entity is not None and entity not in self.columns():
            raise FrameError(f"entity column not found: {entity}")
        times = self.time_values(time)
        entities = self.column(entity) if entity is not None else [None] * len(times)
        groups: dict[Any, tuple[Any, list[Any]]] = {}
        for entity_value, time_value in zip(entities, times, strict=True):
            if is_missing(time_value):
                continue
            key = freeze(entity_value)
            if key not in groups:
                groups[key] = (entity_value, [])
            groups[key][1].append(time_value)
        result: dict[Any, Any] = {}
        for entity_value, group_times in groups.values():
            group_times.sort()
            result[entity_value] = group_times[quantile_index(len(group_times), q)]
        return result

    # -- alteration ----------------------------------------------------
    # The playbook's signature omits the time column, but per-entity cutoffs are
    # meaningless without it. ``time`` and ``entity`` are additive parameters
    # (ADR-010). Callers always know both.
    def alter_after(
        self,
        time: str,
        cutoffs: Mapping[Any, Any],
        columns: Sequence[str],
        mode: AlterMode,
        seed: int,
        entity: str | None = None,
    ) -> Frame:
        if time not in self.columns():
            raise FrameError(f"time column not found: {time}")
        if mode not in {"noise", "flip", "missing"}:
            raise FrameError(f"unknown alteration mode: {mode}")
        lookup = _cutoff_lookup(
            {key: self.time_cutoff(time, cutoff) for key, cutoff in cutoffs.items()}
        )
        fallback = lookup.get(freeze(None))
        if entity is None and fallback is not None:
            positions = self.time_positions(time, fallback, "after")
            if positions is not None:
                return self.alter_rows(positions, columns, mode, seed)
        times = self.time_values(
            time, exact=any(isinstance(value, TemporalPoint) for value in lookup.values())
        )
        entities = self.column(entity) if entity is not None else [None] * len(times)
        mask = np.zeros(len(times), dtype=bool)
        for index, (entity_value, time_value) in enumerate(zip(entities, times, strict=True)):
            if is_missing(time_value):
                continue
            cutoff = lookup.get(freeze(entity_value), fallback)
            if cutoff is None:
                continue
            try:
                mask[index] = bool(time_value > cutoff)
            except TypeError as exc:
                raise FrameError(f"time values are not orderable: {exc}") from exc
        return self.alter_rows(np.nonzero(mask)[0].tolist(), columns, mode, seed)

    def target_probe(self, row: int, column: str, seed: int) -> tuple[Frame, str | None]:
        """Return one effective, schema-preserving single-label alteration."""
        if self.schema()[column] == "numeric":
            values = self.column(column)
            values[row] = 1 if is_missing(values[row]) or values[row] == 0 else 0
            altered, changed = self.guard_alteration(
                self._rebuild({column: values}), [row], [column]
            )
            if changed:
                return altered, "numeric"
        for mode in ("flip", "noise", "missing"):
            altered = self.alter_rows([row], [column], mode, seed)
            altered, changed = self.guard_alteration(altered, [row], [column])
            if changed:
                return altered, mode
        return self, None

    def alter_rows(
        self, positions: Sequence[int], columns: Sequence[str], mode: AlterMode, seed: int
    ) -> Frame:
        """Alter only the specified row positions, preserving the source frame."""
        if mode not in {"noise", "flip", "missing"}:
            raise FrameError(f"unknown alteration mode: {mode}")
        ordered = sorted(set(positions))
        height = self.height()
        if any(position < 0 or position >= height for position in ordered):
            raise FrameError("row position out of range")
        if not ordered:
            return Frame._from_wrapped(self._df)
        altered: dict[str, list[Any]] = {}
        schema = self.schema()
        for column in columns:
            if column not in schema:
                continue
            offset = zlib.crc32(column.encode("utf-8"))
            native = self._finite_float_alteration(column, ordered, mode, seed + offset)
            if native is not None:
                altered[column] = native
                continue
            values = self.column(column)
            kind = schema[column]
            observed = (
                unique_in_order([value for value in values if not is_missing(value)])
                if mode != "missing"
                and kind not in {"numeric", "bool", "datetime", "date", "duration"}
                else []
            )
            scale = 1.0
            if kind == "numeric" and mode == "noise":
                numeric = [float(value) for value in values if not is_missing(value)]
                if numeric:
                    scale = float(np.std(numeric)) or 1.0
            rng = np.random.default_rng(seed + offset)
            new_values = list(values)
            for row_index in ordered:
                new_values[row_index] = _alter_one(
                    values[row_index], kind, mode, rng, observed, scale
                )
            altered[column] = new_values
        return self._rebuild(altered)

    def _finite_float_alteration(
        self, column: str, positions: list[int], mode: AlterMode, seed: int
    ) -> list[Any] | None:
        """Batch the existing scalar operations for finite native Float64 columns."""

        if self._df.schema.get(column) != nw.Float64:
            return None
        values = np.asarray(self._native[column].to_numpy())
        if values.dtype != np.dtype("float64") or not np.isfinite(values).all():
            return None
        if mode == "missing":
            result: list[Any] = values.tolist()
            for position in positions:
                result[position] = None
            return result
        changed = values.copy()
        if mode == "flip":
            changed[positions] = -values[positions]
        else:
            scale = float(np.std(changed)) or 1.0
            rng = np.random.default_rng(seed)
            with np.errstate(over="ignore", invalid="ignore"):
                changed[positions] = values[positions] + rng.normal(size=len(positions)) * scale
        return list(changed.tolist())

    def guard_alteration(
        self, altered: Frame, positions: Sequence[int], columns: Sequence[str]
    ) -> tuple[Frame, tuple[str, ...]]:
        """Keep only effective columns whose schema and untouched rows survive."""
        mask = np.zeros(self.height(), dtype=bool)
        mask[list(positions)] = True
        changed: list[str] = []
        restored: list[str] = []
        schema = self.schema()
        backend = self.backend()
        for name in columns:
            before, after = self._native[name], altered._native[name]
            if before.dtype != after.dtype or self.column_dtype(name) != altered.column_dtype(name):
                restored.append(name)
                continue
            left, right = before.to_numpy(), after.to_numpy()
            if (
                backend == "pandas"
                and schema[name] == "categorical"
                and not before.cat.categories.equals(after.cat.categories)
            ):
                restored.append(name)
                continue
            if backend == "pandas" and not isinstance(before.dtype, np.dtype):
                left = np.asarray(before.tolist(), dtype=object)
                right = np.asarray(after.tolist(), dtype=object)
            if backend == "polars":
                if schema[name] == "categorical" and not np.array_equal(
                    before.to_physical().to_numpy()[~mask],
                    after.to_physical().to_numpy()[~mask],
                    equal_nan=True,
                ):
                    restored.append(name)
                    continue
                nulls_before = before.is_null().to_numpy()
                nulls_after = after.is_null().to_numpy()
                if not np.array_equal(nulls_before[~mask], nulls_after[~mask]):
                    restored.append(name)
                    continue
                if left.dtype != right.dtype or (
                    (nulls_before.any() or nulls_after.any()) and before.dtype.is_integer()
                ):
                    left = np.asarray(before.to_list(), dtype=object)
                    right = np.asarray(after.to_list(), dtype=object)
            if effective_alteration(left, right, mask):
                changed.append(name)
            else:
                restored.append(name)
        if not restored:
            return altered, tuple(changed)
        if not changed:
            return self, ()
        if self.backend() == "pandas":
            native = altered._native.copy()
            for name in restored:
                native[name] = self._native[name]
        else:
            native = altered._native.with_columns([self._native[name] for name in restored])
        return Frame(native), tuple(changed)

    def _rebuild(self, columns: Mapping[str, list[Any]]) -> Frame:
        backend = self.backend()
        if backend == "pandas":
            import pandas as pd

            frame = self._native.copy()
            for name, values in columns.items():
                original_dtype = frame[name].dtype
                pandas_series = pd.Series(values, index=frame.index)
                try:
                    pandas_series = pandas_series.astype(original_dtype)
                except (TypeError, ValueError):
                    if str(original_dtype) == "category":
                        pandas_series = pd.Series(
                            pd.Categorical(values, categories=frame[name].cat.categories),
                            index=frame.index,
                        )
                frame[name] = pandas_series
            return Frame._from_wrapped(nw.from_native(frame))
        import polars as pl

        frame = self._native.clone()
        for name, values in columns.items():
            original_dtype = frame.schema[name]
            polars_series = pl.Series(name, values, strict=False)
            with contextlib.suppress(TypeError, ValueError, pl.exceptions.SchemaError):
                polars_series = polars_series.cast(original_dtype)
            frame = frame.with_columns(polars_series)
        return Frame._from_wrapped(nw.from_native(frame))

    # -- comparison ----------------------------------------------------
    def key_align(self, other: Frame, keys: list[str]) -> tuple[Frame, Frame]:
        if self.height() != other.height():
            raise AlignmentError(f"row counts differ: {self.height()} != {other.height()}")
        # Most time-series transforms preserve the original time order. Check
        # the entire native key column and uniqueness before skipping a join.
        if len(keys) == 1:
            left = self._comparison_array(keys[0])
            right = other._comparison_array(keys[0])
            if (
                left is not None
                and right is not None
                and left.dtype == right.dtype
                and np.array_equal(left, right)
            ):
                if len(np.unique(left)) != len(left):
                    raise AlignmentError("duplicate keys in the original frame")
                return self, other
        left_columns: list[list[Any]] = []
        right_columns: list[list[Any]] = []
        left_schema, right_schema = self.schema(), other.schema()
        for key in keys:
            left_kind, right_kind = left_schema.get(key), right_schema.get(key)
            if left_kind in {"datetime", "duration"} or right_kind in {"datetime", "duration"}:
                if left_kind != right_kind:
                    raise AlignmentError("temporal key types differ")
                left_encoded = self.exact_column_keys(key)
                right_encoded = other.exact_column_keys(key)
                if None in left_encoded or None in right_encoded:
                    raise AlignmentError("unsupported native temporal key")
                left_columns.append(left_encoded)
                right_columns.append(right_encoded)
            else:
                left_columns.append([freeze(value) for value in self.column(key)])
                right_columns.append([freeze(value) for value in other.column(key)])
        left_keys = list(zip(*left_columns, strict=True)) if keys else [()] * self.height()
        right_keys = list(zip(*right_columns, strict=True)) if keys else [()] * other.height()
        if len(set(left_keys)) != len(left_keys):
            raise AlignmentError("duplicate keys in the original frame")
        if len(set(right_keys)) != len(right_keys):
            raise AlignmentError("duplicate keys in the comparison frame")
        positions = {key: index for index, key in enumerate(right_keys)}
        if set(left_keys) != set(right_keys):
            missing = len(set(left_keys) - set(right_keys))
            extra = len(set(right_keys) - set(left_keys))
            raise AlignmentError(f"key sets differ (missing={missing}, extra={extra})")
        order = [positions[key] for key in left_keys]
        return self, other.take(order)

    def _compare_native_columns(
        self, other: Frame, selected: Sequence[str], rtol: float, atol: float
    ) -> RowDiff | None:
        if not (math.isfinite(rtol) and math.isfinite(atol) and rtol >= 0 and atol >= 0):
            return None
        differences = np.zeros(self.height(), dtype=bool)
        first_index = None
        first_column = None
        for name in selected:
            left, right = self._comparison_array(name), other._comparison_array(name)
            if left is None or right is None or left.dtype.kind != right.dtype.kind:
                return None
            equal = left == right
            if left.dtype.kind == "M":
                equal |= np.isnat(left) & np.isnat(right)
            else:
                # math.isclose is symmetric and admits equality on either
                # relative bound or the absolute bound. np.isclose is asymmetric.
                with np.errstate(over="ignore", invalid="ignore"):
                    finite = np.isfinite(left) & np.isfinite(right)
                    limit = np.maximum(atol, rtol * np.maximum(np.abs(left), np.abs(right)))
                    equal |= finite & (np.abs(left - right) <= limit)
                equal |= np.isnan(left) & np.isnan(right)
            changed = ~equal
            if np.any(changed):
                index = int(np.argmax(changed))
                if first_index is None or index < first_index:
                    first_index, first_column = index, name
                differences |= changed
        if first_index is None:
            return RowDiff.same()
        return RowDiff(False, first_index, first_column, int(np.count_nonzero(differences)))

    def equal_rows(
        self,
        other: Frame,
        cols: Sequence[str] | None,
        rtol: float,
        atol: float,
    ) -> RowDiff:
        if self.height() != other.height():
            return RowDiff(
                equal=False,
                first_index=min(self.height(), other.height()),
                n_diff=abs(self.height() - other.height()),
            )
        selected = (
            list(cols)
            if cols is not None
            else [column for column in self.columns() if column in other.columns()]
        )
        if not selected:
            return RowDiff.same()
        native = self._compare_native_columns(other, selected, rtol, atol)
        if native is not None:
            return native
        left_schema, right_schema = self.schema(), other.schema()
        temporal = {
            name
            for name in selected
            if left_schema.get(name) in {"datetime", "duration"}
            or right_schema.get(name) in {"datetime", "duration"}
        }
        left_columns = {}
        right_columns = {}
        for name in selected:
            if name in temporal:
                left_encoded = self.exact_column_keys(name)
                right_encoded = other.exact_column_keys(name)
                if None in left_encoded or None in right_encoded:
                    raise FrameError("unsupported native temporal output value")
                left_columns[name] = left_encoded
                right_columns[name] = right_encoded
            else:
                left_columns[name] = self.column(name)
                right_columns[name] = other.column(name)
        first_index: int | None = None
        first_column: str | None = None
        n_diff = 0
        for index in range(self.height()):
            row_differs = False
            for name in selected:
                if not values_equal(
                    left_columns[name][index],
                    right_columns[name][index],
                    rtol=rtol,
                    atol=atol,
                ):
                    row_differs = True
                    if first_index is None:
                        first_index = index
                        first_column = name
            if row_differs:
                n_diff += 1
        if first_index is None:
            return RowDiff.same()
        return RowDiff(
            equal=False,
            first_index=first_index,
            first_column=first_column,
            n_diff=n_diff,
        )

    def row_hashes(self, cols: Sequence[str]) -> list[int]:
        columns = [self.column(name) for name in cols]
        return [
            hash_values([column[index] for column in columns]) for index in range(self.height())
        ]


def fingerprints_equal(left: Any, right: Any) -> bool:
    """Compare repeat outputs, retaining native precision for temporal columns."""
    modules = {type(value).__module__.split(".")[0] for value in (left, right)}
    if modules <= {"pandas", "polars"}:
        try:
            a, b = Frame.from_native(left), Frame.from_native(right)
        except Exception:
            return canonical_fingerprint(left) == canonical_fingerprint(right)
        try:
            if a._identical_comparison_columns(b):
                return True
        except Exception:
            pass  # A failed optimization must still check native precision.
        try:
            temporal = {
                name
                for frame in (a, b)
                for name, kind in frame.schema().items()
                if kind in {"datetime", "duration"}
            }
            if temporal:
                if a.columns() != b.columns() or a.height() != b.height():
                    return False
                for name in temporal:
                    before, after = a.exact_column_keys(name), b.exact_column_keys(name)
                    if None in before or None in after or before != after:
                        return False
                remaining = [name for name in a.columns() if name not in temporal]
                return not remaining or canonical_fingerprint(
                    a.feature_input(remaining, named=True)
                ) == canonical_fingerprint(b.feature_input(remaining, named=True))
        except Exception:
            # An unresolvable precise output cannot establish repeatability.
            return False
    return canonical_fingerprint(left) == canonical_fingerprint(right)
