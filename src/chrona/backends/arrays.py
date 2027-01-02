"""NumPy array adapter with the same operations as the frame adapter.

v0.1 does not accept tensors as audit input; the adapter exists so the
perturbation engine can be exercised on arrays and so v0.2 can add PyTorch
behind the same surface.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

import numpy as np

from chrona.backends._common import (
    AlignmentError,
    FrameError,
    RowDiff,
    effective_alteration,
    exact_value_key,
    freeze,
    hash_values,
    is_missing,
    quantile_index,
    unique_in_order,
    values_equal,
)

AlterMode = Literal["noise", "flip", "missing"]


def _kind_of_array(dtype: np.dtype[Any]) -> str:
    if np.issubdtype(dtype, np.bool_):
        return "bool"
    if np.issubdtype(dtype, np.datetime64):
        return "datetime"
    if np.issubdtype(dtype, np.timedelta64):
        return "duration"
    if np.issubdtype(dtype, np.integer) or np.issubdtype(dtype, np.floating):
        return "numeric"
    if np.issubdtype(dtype, np.str_) or dtype == np.dtype("O"):
        return "string"
    return "other"


def _rotate(value: Any, observed: Sequence[Any]) -> Any:
    if not observed:
        return value
    keys = [freeze(item) for item in observed]
    try:
        index = keys.index(freeze(value))
    except ValueError:
        return observed[0]
    return observed[(index + 1) % len(observed)]


class ArrayFrame:
    """A 2-D array with named columns, time/entity columns optional."""

    __slots__ = ("_columns", "_index", "_values")

    def __init__(self, values: Any, columns: Sequence[str] | None = None) -> None:
        array = np.asarray(values)
        if array.ndim == 1:
            array = array.reshape(-1, 1)
        if array.ndim != 2:
            raise FrameError("array input must be 1-D or 2-D")
        names = (
            tuple(columns)
            if columns is not None
            else tuple(f"c{index}" for index in range(array.shape[1]))
        )
        if len(names) != array.shape[1]:
            raise FrameError("column count does not match array width")
        if len(set(names)) != len(names):
            raise FrameError("duplicate column names")
        self._values = array
        self._columns = names
        self._index = {name: position for position, name in enumerate(names)}

    @classmethod
    def from_native(cls, native: Any) -> ArrayFrame:
        return cls(native)

    def backend(self) -> str:
        return "numpy"

    def columns(self) -> list[str]:
        return list(self._columns)

    def height(self) -> int:
        return int(self._values.shape[0])

    def is_empty(self) -> bool:
        return self.height() == 0

    def _position(self, name: str) -> int:
        try:
            return self._index[name]
        except KeyError as exc:
            raise FrameError(f"column not found: {name}") from exc

    def column(self, name: str) -> list[Any]:
        return list(self._values[:, self._position(name)].tolist())

    def column_dtype(self, name: str) -> str:
        return repr(self._values[:, self._position(name)].dtype)

    def target_probe(self, row: int, column: str, seed: int) -> tuple[ArrayFrame, str | None]:
        """Preserve the array dtype and all cells outside the sampled label."""
        position = self._position(column)
        values = self._values.copy()
        kind = _kind_of_array(values.dtype)
        value = values[row, position]
        if kind == "numeric":
            values[row, position] = 1 if is_missing(value) or value == 0 else 0
            mode = "numeric"
        elif kind == "bool":
            values[row, position] = not value
            mode = "flip"
        else:
            candidates = unique_in_order(self.column(column))
            values[row, position] = _rotate(value, candidates)
            mode = "flip"
        altered, changed = self.guard_alteration(ArrayFrame(values, self._columns), [row], [column])
        return altered, mode if changed else None

    def exact_column_keys(self, name: str) -> list[bytes | None]:
        return [exact_value_key(value) for value in self._values[:, self._position(name)]]

    def schema(self) -> dict[str, str]:
        return {
            name: _kind_of_array(self._values[:, position].dtype)
            for name, position in self._index.items()
        }

    def to_native(self) -> Any:
        return self._values

    def take(self, positions: Sequence[int]) -> ArrayFrame:
        indices = list(positions)
        if any(index < 0 or index >= self.height() for index in indices):
            raise FrameError("row position out of range")
        return ArrayFrame(self._values[indices, :], self._columns)

    def sort_by(self, keys: list[str]) -> ArrayFrame:
        positions = [self._position(key) for key in keys]
        order = sorted(
            range(self.height()),
            key=lambda row: tuple(self._values[row, position] for position in positions),
        )
        return ArrayFrame(self._values[order, :], self._columns)

    def slice_time(
        self,
        col: str,
        before: Any = None,
        after: Any = None,
    ) -> ArrayFrame:
        position = self._position(col)
        keep = []
        for row in range(self.height()):
            value = self._values[row, position]
            if is_missing(value):
                continue
            if before is not None and not bool(value <= before):
                continue
            if after is not None and not bool(value > after):
                continue
            keep.append(row)
        return ArrayFrame(self._values[keep, :], self._columns)

    def per_entity_cutoff(self, entity: str | None, time: str, q: float) -> Mapping[Any, Any]:
        times = self.column(time)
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

    def alter_after(
        self,
        time: str,
        cutoffs: Mapping[Any, Any],
        columns: Sequence[str],
        mode: AlterMode,
        seed: int,
        entity: str | None = None,
    ) -> ArrayFrame:
        if mode not in {"noise", "flip", "missing"}:
            raise FrameError(f"unknown alteration mode: {mode}")
        lookup = {freeze(key): value for key, value in cutoffs.items()}
        fallback = lookup.get(freeze(None))
        times = self.column(time)
        entities = self.column(entity) if entity is not None else [None] * len(times)
        altered = self._values.astype(object)
        rng = np.random.default_rng(seed)
        for row, (entity_value, time_value) in enumerate(zip(entities, times, strict=True)):
            if is_missing(time_value):
                continue
            cutoff = lookup.get(freeze(entity_value), fallback)
            if cutoff is None or not bool(time_value > cutoff):
                continue
            for name in columns:
                position = self._position(name)
                value = altered[row, position]
                if is_missing(value):
                    continue
                kind = _kind_of_array(self._values[:, position].dtype)
                if mode == "missing":
                    altered[row, position] = None
                elif mode == "flip":
                    if kind == "numeric":
                        altered[row, position] = -value
                    elif kind == "bool":
                        altered[row, position] = not value
                    elif kind in {"datetime", "duration"}:
                        altered[row, position] = value - np.timedelta64(365, "D")
                    else:
                        observed = unique_in_order(
                            [item for item in self.column(name) if not is_missing(item)]
                        )
                        altered[row, position] = _rotate(value, observed)
                elif kind == "numeric":
                    altered[row, position] = value + float(rng.normal())
                elif kind == "bool":
                    altered[row, position] = bool(rng.integers(0, 2))
                elif kind in {"datetime", "duration"}:
                    altered[row, position] = value + np.timedelta64(365, "D")
                else:
                    observed = unique_in_order(
                        [item for item in self.column(name) if not is_missing(item)]
                    )
                    altered[row, position] = _rotate(value, observed)
        return ArrayFrame(altered, self._columns)

    def guard_alteration(
        self, altered: ArrayFrame, positions: Sequence[int], columns: Sequence[str]
    ) -> tuple[ArrayFrame, tuple[str, ...]]:
        mask = np.zeros(self.height(), dtype=bool)
        mask[list(positions)] = True
        result = self._values.copy()
        changed: list[str] = []
        for name in columns:
            position = self._position(name)
            try:
                candidate = altered._values[:, position].astype(self._values.dtype)
            except (TypeError, ValueError, OverflowError):
                continue
            if effective_alteration(self._values[:, position], candidate, mask):
                result[:, position] = candidate
                changed.append(name)
        return ArrayFrame(result, self._columns), tuple(changed)

    def key_align(self, other: ArrayFrame, keys: list[str]) -> tuple[ArrayFrame, ArrayFrame]:
        if self.height() != other.height():
            raise AlignmentError(f"row counts differ: {self.height()} != {other.height()}")
        left = [
            tuple(freeze(self.column(key)[row]) for key in keys) for row in range(self.height())
        ]
        right = [
            tuple(freeze(other.column(key)[row]) for key in keys) for row in range(other.height())
        ]
        if len(set(left)) != len(left) or len(set(right)) != len(right):
            raise AlignmentError("duplicate keys are not alignable")
        positions = {key: index for index, key in enumerate(right)}
        if set(left) != set(right):
            raise AlignmentError("key sets differ")
        return self, other.take([positions[key] for key in left])

    def equal_rows(
        self,
        other: ArrayFrame,
        cols: Sequence[str] | None,
        rtol: float,
        atol: float,
    ) -> RowDiff:
        if self.height() != other.height():
            return RowDiff(
                False, min(self.height(), other.height()), None, abs(self.height() - other.height())
            )
        selected = (
            list(cols)
            if cols is not None
            else [name for name in self.columns() if name in other.columns()]
        )
        left = {name: self.column(name) for name in selected}
        right = {name: other.column(name) for name in selected}
        first_index: int | None = None
        first_column: str | None = None
        n_diff = 0
        for row in range(self.height()):
            differs = False
            for name in selected:
                if not values_equal(left[name][row], right[name][row], rtol=rtol, atol=atol):
                    differs = True
                    if first_index is None:
                        first_index = row
                        first_column = name
            if differs:
                n_diff += 1
        if first_index is None:
            return RowDiff.same()
        return RowDiff(False, first_index, first_column, n_diff)

    def row_hashes(self, cols: Sequence[str]) -> list[int]:
        columns = [self.column(name) for name in cols]
        return [hash_values([column[row] for column in columns]) for row in range(self.height())]


def is_array_like(value: Any) -> bool:
    return type(value).__module__.split(".")[0] == "numpy" and isinstance(value, np.ndarray)


__all__ = ["ArrayFrame", "is_array_like"]
