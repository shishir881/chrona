"""Shared, framework-neutral primitives for the backend layer.

Only the backend layer may import pandas, polars, or torch; this module imports
none of them. It implements the canonical value encoding used for stable row
hashes (see ADR-005), the single float comparator used by every detector, and
the error types the engine maps to verdict reasons.
"""

from __future__ import annotations

import hashlib
import math
import struct
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

import numpy as np

_NULL: Final = b"\x00"
_TRUE: Final = b"\x01\x01"
_FALSE: Final = b"\x01\x00"
_INT: Final = b"\x02"
_FLOAT: Final = b"\x03"
_NAN: Final = b"\x04"
_STR: Final = b"\x05"
_DATETIME: Final = b"\x06"
_DATE: Final = b"\x07"
_TIMEDELTA: Final = b"\x08"
_BYTES: Final = b"\x09"
_OTHER: Final = b"\x0a"

_EPOCH: Final = datetime(1970, 1, 1, tzinfo=UTC)


class FrameError(Exception):
    """Base class for backend failures that become UNDETERMINED reasons."""


class AlignmentError(FrameError):
    """Rows cannot be aligned by the requested keys."""


class UnhashableError(FrameError):
    """A value cannot be canonically encoded."""


class UnsupportedBackendError(FrameError):
    """The input object is not a supported frame or array."""


@dataclass(frozen=True, slots=True)
class RowDiff:
    """Result of a row-by-row comparison."""

    equal: bool
    first_index: int | None = None
    first_column: str | None = None
    n_diff: int = 0

    @classmethod
    def same(cls) -> RowDiff:
        return cls(equal=True)


def is_missing(value: Any) -> bool:
    """Return True for None, NaN, and the common missing-datetime sentinels."""

    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return type(value).__name__ in {"NaTType", "NAType"}


def _as_python(value: Any) -> Any:
    """Unwrap numpy/pandas scalars without importing those frameworks."""

    if value is None or type(value) in (bool, int, float, str, bytes, datetime, date, timedelta):
        return value
    item = getattr(value, "item", None)
    if callable(item) and type(value).__module__.split(".")[0] in {"numpy", "pandas"}:
        try:
            return item()
        except (TypeError, ValueError):  # pragma: no cover - exotic scalar
            return value
    to_pydatetime = getattr(value, "to_pydatetime", None)
    if callable(to_pydatetime) and type(value).__module__.split(".")[0] == "pandas":
        return to_pydatetime()
    return value


def scalar_entity_key(value: Any) -> tuple[str, Any] | None:
    """Return a lossless typed ID for ordinary scalar entity values."""
    if isinstance(value, np.generic):
        if value.dtype.kind not in "biufSU":
            return None
        value = value.item()
    if type(value) in (str, bool, int, float, bytes) and not is_missing(value):
        return type(value).__name__, value
    return None


def freeze(value: Any) -> Any:
    """Return a hashable, equality-stable key for row alignment."""

    value = _as_python(value)
    if is_missing(value):
        return ("__chrona_missing__",)
    if isinstance(value, float):
        return 0.0 if value == 0.0 else value
    if isinstance(value, list | tuple):
        return tuple(freeze(item) for item in value)
    if isinstance(value, dict):
        return tuple(sorted((str(k), freeze(v)) for k, v in value.items()))
    try:
        hash(value)
    except TypeError as exc:
        raise AlignmentError(f"key value is not hashable: {type(value).__name__}") from exc
    return value


def values_equal(left: Any, right: Any, *, rtol: float, atol: float) -> bool:
    """The single comparison used by every detector.

    Missing equals missing; NaN equals NaN; -0.0 equals 0.0; floats use
    ``math.isclose`` with the supplied tolerances; everything else is exact.
    """

    left = _as_python(left)
    right = _as_python(right)
    left_missing = is_missing(left)
    right_missing = is_missing(right)
    if left_missing or right_missing:
        return left_missing and right_missing

    if isinstance(left, bool) or isinstance(right, bool):
        return bool(left) is bool(right)

    left_float = isinstance(left, float)
    right_float = isinstance(right, float)
    if left_float or right_float:
        try:
            lf = float(left)
            rf = float(right)
        except (TypeError, ValueError):
            return False
        if math.isnan(lf) or math.isnan(rf):
            return math.isnan(lf) and math.isnan(rf)
        if lf == rf:
            return True
        return math.isclose(lf, rf, rel_tol=rtol, abs_tol=atol)

    if isinstance(left, datetime) and isinstance(right, datetime):
        if (left.tzinfo is None) is not (right.tzinfo is None):
            return False
        return left == right
    return bool(left == right)


def _utc_nanoseconds(value: datetime) -> int:
    delta = value - datetime(1970, 1, 1) if value.tzinfo is None else value.astimezone(UTC) - _EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1_000


def encode_value(value: Any) -> bytes:
    """Canonically encode one value for stable row hashing (ADR-005)."""

    value = _as_python(value)
    if is_missing(value):
        return _NULL
    if isinstance(value, bool):
        return _TRUE if value else _FALSE
    if isinstance(value, int):
        try:
            return _INT + struct.pack("<q", value)
        except struct.error as exc:
            raise UnhashableError(f"integer out of range: {value!r}") from exc
    if isinstance(value, float):
        if math.isnan(value):
            return _NAN
        normalized = 0.0 if value == 0.0 else value
        return _FLOAT + struct.pack("<d", normalized)
    if isinstance(value, str):
        return _STR + value.encode("utf-8")
    if isinstance(value, datetime):
        return _DATETIME + struct.pack("<q", _utc_nanoseconds(value))
    if isinstance(value, date):
        return _DATE + struct.pack("<q", (value - date(1970, 1, 1)).days)
    if isinstance(value, timedelta):
        total_ns = (
            value.days * 86_400 + value.seconds
        ) * 1_000_000_000 + value.microseconds * 1_000
        return _TIMEDELTA + struct.pack("<q", total_ns)
    if isinstance(value, bytes | bytearray | memoryview):
        return _BYTES + bytes(value)
    try:
        encoded = repr(value).encode("utf-8")
    except Exception as exc:  # pragma: no cover - defensive
        raise UnhashableError(f"value is not encodable: {type(value).__name__}") from exc
    return _OTHER + encoded


def exact_temporal_key(
    value: int, unit: str, *, duration: bool = False, aware: bool = False
) -> bytes | None:
    """Encode native temporal ticks without narrowing to microseconds."""
    scales = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
    scale = scales.get(unit)
    if scale is None:
        return None
    prefix = _TIMEDELTA if duration else _DATETIME + (b"A" if aware else b"N")
    return prefix + str(value * scale).encode("ascii")


def temporal_order_key(value: bytes | None) -> int:
    """Read the exact nanosecond ordering of a canonical temporal cell."""
    if value is not None:
        if value.startswith((_DATETIME + b"A", _DATETIME + b"N")):
            return int(value[2:])
        if value.startswith(_TIMEDELTA):
            return int(value[1:])
    raise FrameError("time key has no exact temporal representation")


@dataclass(frozen=True, order=True, slots=True)
class TemporalPoint:
    """An exact native timestamp or duration used for sub-microsecond cutoffs."""

    nanoseconds: int
    duration: bool = False
    aware: bool = False

    @classmethod
    def from_key(cls, key: bytes | None) -> TemporalPoint:
        return cls(
            temporal_order_key(key),
            duration=key is not None and key.startswith(_TIMEDELTA),
            aware=key is not None and key.startswith(_DATETIME + b"A"),
        )

    def __str__(self) -> str:
        if self.duration:
            return f"{self.nanoseconds}ns"
        seconds, fraction = divmod(self.nanoseconds, 1_000_000_000)
        stamp = datetime(1970, 1, 1) + timedelta(seconds=seconds)
        label = stamp.isoformat(timespec="seconds")
        if fraction:
            label += f".{fraction:09d}"
        return label + ("+00:00" if self.aware else "")


def exact_value_key(value: Any) -> bytes | None:
    """Lossless typed row-comparison key; None means unsupported, not missing."""
    if isinstance(value, np.datetime64 | np.timedelta64):
        if np.isnat(value):
            return _NULL
        unit, multiplier = np.datetime_data(value.dtype)
        return exact_temporal_key(
            int(value.astype("int64")) * multiplier,
            unit,
            duration=isinstance(value, np.timedelta64),
        )
    if isinstance(value, np.generic):
        if value.dtype.kind not in "biufSU":
            return None
        value = value.item()
    if (
        value is None
        or (type(value) is float and math.isnan(value))
        or (
            type(value).__module__.startswith("pandas.")
            and type(value).__name__ in {"NAType", "NaTType"}
        )
    ):
        return _NULL
    if type(value) is int:
        return _INT + str(value).encode("ascii")
    if type(value) is datetime:
        aware = value.utcoffset() is not None
        timestamp = value if aware else value.replace(tzinfo=None)
        return exact_temporal_key(_utc_nanoseconds(timestamp), "ns", aware=aware)
    if type(value) is timedelta:
        micros = (value.days * 86_400 + value.seconds) * 1_000_000 + value.microseconds
        return exact_temporal_key(micros, "us", duration=True)
    if type(value) is str:
        return _STR + value.encode("utf-8", errors="surrogatepass")
    if type(value) in (bool, float, bytes, date):
        return encode_value(value)
    return None


def hash_encoded_values(values: Sequence[bytes]) -> int:
    """Hash a row of canonical keys, keeping cell boundaries unambiguous."""
    digest = hashlib.blake2b(digest_size=8)
    for value in values:
        digest.update(len(value).to_bytes(4, "little"))
        digest.update(value)
    return int.from_bytes(digest.digest(), "little")


def hash_values(values: Sequence[Any]) -> int:
    """Hash one row's canonically encoded values to a 64-bit integer."""
    return hash_encoded_values([encode_value(value) for value in values])


def quantile_index(n: int, q: float) -> int:
    """Nearest-rank position for quantile ``q`` on a sorted axis of length n."""

    if n <= 0:
        raise FrameError("cannot take a quantile of an empty axis")
    if not 0.0 <= q <= 1.0:
        raise FrameError(f"quantile out of range: {q}")
    return max(0, min(n - 1, int(q * (n - 1))))


def canonical_fingerprint(value: Any) -> str:
    """Stable fingerprint of a user function's output, for determinism checks.

    Frames and arrays are fingerprinted structurally; other objects fall back to
    ``repr``. Two identical runs must produce the same fingerprint.
    """

    if value is None:
        return "none"
    module = type(value).__module__.split(".")[0]
    if module == "numpy":
        import numpy as np

        if isinstance(value, np.ndarray):
            digest = hashlib.blake2b(digest_size=16)
            digest.update(str(value.dtype).encode())
            digest.update(str(value.shape).encode())
            digest.update(np.ascontiguousarray(value).tobytes())
            return digest.hexdigest()
    if module in {"pandas", "polars"}:
        try:
            import narwhals as nw

            wrapped = nw.from_native(value)
            if hasattr(wrapped, "collect"):
                wrapped = wrapped.collect()
            columns = list(wrapped.columns)
            digest = hashlib.blake2b(digest_size=16)
            for column in columns:
                digest.update(column.encode("utf-8"))
                for item in wrapped[column].to_list():
                    encoded = encode_value(item)
                    digest.update(len(encoded).to_bytes(4, "little"))
                    digest.update(encoded)
            return digest.hexdigest()
        except Exception:  # pragma: no cover - exotic frame-like object
            pass
    if isinstance(value, list | tuple):
        return "[" + ",".join(canonical_fingerprint(item) for item in value) + "]"
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(
                f"{key}:{canonical_fingerprint(item)}" for key, item in sorted(value.items())
            )
            + "}"
        )
    return f"{type(value).__module__}.{type(value).__qualname__}:{value!r}"


def unique_in_order(values: Iterable[Any]) -> list[Any]:
    """Deduplicate while preserving first-seen order; missing values sort last."""

    seen: set[Any] = set()
    result: list[Any] = []
    for value in values:
        key = freeze(value)
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result


def effective_alteration(
    left: np.ndarray[Any, Any], right: np.ndarray[Any, Any], mask: np.ndarray[Any, Any]
) -> bool:
    """Check exact untouched values and a real change within the selected rows."""
    if left.dtype == right.dtype and left.dtype.kind in "biufcMm":
        if left[~mask].tobytes() != right[~mask].tobytes():
            return False
        before, after = left[mask], right[mask]
        equal = before == after
        if left.dtype.kind in "fc":
            equal |= np.isnan(before) & np.isnan(after)
        elif left.dtype.kind in "Mm":
            equal |= np.isnat(before) & np.isnat(after)
        return bool(np.any(~equal))
    changed = False
    for selected, before_value, after_value in zip(
        mask, left.tolist(), right.tolist(), strict=True
    ):
        differs = freeze(before_value) != freeze(after_value)
        if selected:
            changed |= differs
        elif (
            differs
            or type(before_value) is not type(after_value)
            or repr(before_value) != repr(after_value)
        ):
            return False
    return changed
