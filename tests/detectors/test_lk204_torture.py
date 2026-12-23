"""LK204 fixtures for exact identity, native precision and bounded witnesses."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.detectors import lk204_duplicates
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, values: list[Any], *, dtype: Any = None) -> Any:
    base = {"t": [0] * len(values), "entity": ["A"] * len(values), "y": [0] * len(values)}
    if backend == "pandas":
        return pd.DataFrame({**base, "x": pd.Series(values, dtype=dtype)})
    return pl.DataFrame({**base, "x": pl.Series(values, dtype=dtype)})


def _audit(
    frame: Any, train: tuple[int, ...], test: tuple[int, ...], **kwargs: Any
) -> chrona.AuditReport:
    return chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        split=(train, test),
        detectors=["LK204"],
        seed=17,
        **kwargs,
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_categorical_labels_and_nulls(backend: str) -> None:
    dtype = (
        pd.CategoricalDtype(["B", "unused", "A"], ordered=True)
        if backend == "pandas"
        else pl.Categorical
    )
    frame = _frame(backend, ["A", "B", "A", None, None], dtype=dtype)
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK
    assert _audit(frame, (3,), (4,)).overall is Verdict.LEAK


def test_enum_labels_match_categorical_evidence() -> None:
    pandas = _frame("pandas", ["A", "A"], dtype=pd.CategoricalDtype(["B", "A"]))
    polars = _frame("polars", ["A", "A"], dtype=pl.Enum(["A", "B"]))
    first = _audit(pandas, (0,), (1,)).findings[0]
    second = _audit(polars, (0,), (1,)).findings[0]
    assert first.verdict is second.verdict is Verdict.LEAK
    assert first.evidence == second.evidence


@pytest.mark.parametrize("backend", BACKENDS)
def test_uint64_limits_preserve_distinct_values(backend: str) -> None:
    dtype = "uint64" if backend == "pandas" else pl.UInt64
    values = [2**64 - 2, 2**64 - 1, 2**64 - 2]
    frame = _frame(backend, values, dtype=dtype)
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_nullable_integer_and_boolean_values(backend: str) -> None:
    integer = "Int64" if backend == "pandas" else pl.Int64
    boolean = "boolean" if backend == "pandas" else pl.Boolean
    frame = _frame(backend, [None, None, 1, 1], dtype=integer)
    if backend == "pandas":
        frame["flag"] = pd.Series([None, None, True, False], dtype=boolean)
    else:
        frame = frame.with_columns(pl.Series("flag", [None, None, True, False], dtype=boolean))
    assert _audit(frame, (0,), (1,)).overall is Verdict.LEAK
    assert _audit(frame, (2,), (3,)).overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_float_nulls_zero_and_infinity(backend: str) -> None:
    frame = _frame(backend, [0.0, -0.0, float("inf"), float("-inf"), float("nan"), None])
    assert _audit(frame, (0,), (1,)).overall is Verdict.LEAK
    assert _audit(frame, (2,), (3,)).overall is Verdict.CLEAR
    assert _audit(frame, (4,), (5,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_float32_adjacent_values_remain_distinct(backend: str) -> None:
    dtype = "float32" if backend == "pandas" else pl.Float32
    left = np.float32(1)
    right = np.nextafter(left, np.float32(2))
    frame = _frame(backend, [float(left), float(right), float(left)], dtype=dtype)
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_strings_binary_and_cell_boundaries(backend: str) -> None:
    frame = _frame(backend, ["ab", "a", "ab", "", "", "missing", "__chrona_missing__"])
    if backend == "pandas":
        frame["binary"] = [b"c", b"bc", b"c", b"", b"", b"", b""]
    else:
        frame = frame.with_columns(pl.Series("binary", [b"c", b"bc", b"c", b"", b"", b"", b""]))
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK
    assert _audit(frame, (3,), (4,)).overall is Verdict.LEAK
    assert _audit(frame, (5,), (6,)).overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_dates_and_native_duration_nulls(backend: str) -> None:
    frame = _frame(backend, [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 1)])
    if backend == "pandas":
        frame["duration"] = pd.to_timedelta([None, 1, None], unit="ns")
    else:
        frame = frame.with_columns(pl.Series("duration", [None, 1, None]).cast(pl.Duration("ns")))
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_dst_fold_instants_are_distinct(backend: str) -> None:
    zone = ZoneInfo("America/New_York")
    early = datetime(2024, 11, 3, 1, 30, tzinfo=zone, fold=0)
    late = early.replace(fold=1)
    assert early.timestamp() != late.timestamp()
    if backend == "pandas":
        frame = _frame(backend, [early, late, early])
    else:
        ticks = [int(value.timestamp()) * 1_000_000_000 for value in (early, late, early)]
        frame = _frame(backend, ticks).with_columns(
            pl.col("x").cast(pl.Datetime("ns", "America/New_York"))
        )
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_native_timestamp_units_share_canonical_hash(backend: str) -> None:
    stamp = datetime(2024, 1, 1, tzinfo=UTC)
    hashes = []
    for unit in ("ms", "us", "ns"):
        if backend == "pandas":
            frame = _frame(backend, [stamp, stamp])
            frame["x"] = frame["x"].astype(f"datetime64[{unit}, UTC]")
        else:
            frame = _frame(backend, [stamp, stamp]).with_columns(
                pl.col("x").cast(pl.Datetime(unit, "UTC"))
            )
        finding = _audit(frame, (0,), (1,)).findings[0]
        assert finding.verdict is Verdict.LEAK
        assert finding.evidence is not None
        hashes.append(finding.evidence.details["witnesses"])
    assert hashes[0] == hashes[1] == hashes[2]


@pytest.mark.parametrize("backend", BACKENDS)
def test_object_mixed_scalar_types_and_awareness(backend: str) -> None:
    dtype = object if backend == "pandas" else pl.Object
    naive = datetime(2024, 1, 1)
    aware = naive.replace(tzinfo=UTC)
    frame = _frame(backend, [True, 1, 1.0, "1", naive, aware, aware], dtype=dtype)
    assert _audit(frame, (0, 1), (2, 3)).overall is Verdict.CLEAR
    assert _audit(frame, (4,), (5,)).overall is Verdict.CLEAR
    assert _audit(frame, (5,), (6,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_decimal_and_array_cells_are_unsupported(backend: str) -> None:
    dtype = object if backend == "pandas" else pl.Object
    frame = _frame(
        backend, [Decimal("1.00"), Decimal("1.00"), np.array([1]), np.array([1])], dtype=dtype
    )
    finding = _audit(frame, (0, 2), (1, 3)).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.UNHASHABLE_COLUMN
    assert finding.columns == ("x",)


@pytest.mark.parametrize("backend", BACKENDS)
def test_one_unknown_column_does_not_hide_valid_witness(backend: str) -> None:
    dtype = object if backend == "pandas" else pl.Object
    frame = _frame(backend, [1, 1, [2], [2]], dtype=dtype)
    finding = _audit(frame, (2, 0), (3, 1)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["invalid_rows"] == 2
    assert finding.evidence.details["invalid_columns"] == ["x"]
    assert finding.evidence.details["duplicate_count"] == 1
    assert finding.evidence.details["count_is_lower_bound"] is True


@pytest.mark.parametrize("backend", BACKENDS)
def test_collision_and_unsorted_positions_keep_first_matching_pair(
    backend: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lk204_duplicates, "hash_encoded_values", lambda keys: 7)
    ids = list(range(15))
    frame = _frame(backend, ids + ids + ids + [99])
    if backend == "pandas":
        frame.index = list(range(100, 146))[::-1]
    train = tuple(range(14, -1, -1)) + tuple(range(15, 30))
    test = (*range(44, 29, -1), 45)
    snapshot = Frame(frame).exact_column_keys("x")
    report = _audit(frame, train, test)
    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["duplicate_count"] == 15
    assert finding.evidence.details["matched_test_rows"] == 15
    assert finding.evidence.details["witnesses"] == [
        {"train_row": a, "test_row": b, "row_hash": "0000000000000007"}
        for a, b in zip(train[:10], test[:10], strict=True)
    ]
    assert report.to_json() == _audit(frame, train, test).to_json()
    assert Frame(frame).exact_column_keys("x") == snapshot


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("train,test", [((0, 0), (1,)), ((0,), (0,)), ((0,), (3,))])
def test_invalid_split_is_refused(
    backend: str, train: tuple[int, ...], test: tuple[int, ...]
) -> None:
    report = _audit(_frame(backend, [1, 1]), train, test)
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert all(finding.reason is Reason.SPLIT_INVALID for finding in report.findings)
    assert report.scope["detectors_run"] == []
