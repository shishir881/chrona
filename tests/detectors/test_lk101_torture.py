"""Awkward time axes, value types, and the published LK101 performance cap."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _native(data: dict[str, Any], backend: str) -> Any:
    if backend == "pandas":
        return pd.DataFrame(data)
    return pl.DataFrame(data)


def _shift(data: Any, periods: int) -> Any:
    return (
        nw.from_native(data)
        .sort(["entity", "t"])
        .select("entity", "t", nw.col("x").shift(periods).over("entity").alias("feature"))
        .to_native()
    )


def _lead(data: Any) -> Any:
    return _shift(data, -1)


def _lag(data: Any) -> Any:
    return _shift(data, 1)


def _identity(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t", "x").to_native()


def _audit(data: Any, transform: Any) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        transform_fn=transform,
        detectors=["LK101"],
        time_budget_s=30,
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("transform,expected", [(_lead, Verdict.LEAK), (_lag, Verdict.CLEAR)])
def test_unsorted_timezone_panel(backend: str, transform: Any, expected: Verdict) -> None:
    start = datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=5, minutes=45)))
    data = _native(
        {
            "entity": ["A"] * 8 + ["B"] * 6,
            "t": [start + timedelta(hours=i) for i in reversed(range(8))]
            + [start + timedelta(days=2, hours=i) for i in reversed(range(6))],
            "x": list(map(float, range(14))),
            "y": [float("nan")] + [1.0] * 13,
            "category": ["a", "b"] * 7,
        },
        backend,
    )
    if backend == "pandas":
        data["category"] = data["category"].astype("category")
    else:
        data = data.with_columns(pl.col("category").cast(pl.Categorical))
    report = _audit(data, transform)
    assert report.overall is expected
    if expected is Verdict.LEAK:
        assert report.findings[0].evidence is not None
        assert report.findings[0].evidence.details["depth_k"] == 1


@pytest.mark.parametrize("backend", BACKENDS)
def test_duplicate_keys_are_inconclusive(backend: str) -> None:
    data = _native(
        {"entity": ["A"] * 4, "t": [0, 0, 1, 2], "x": [1, 2, 3, 4], "y": [0] * 4}, backend
    )
    finding = _audit(data, _identity).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("invalid_time", [None, ["a", "b"]])
def test_invalid_time_contract(backend: str, invalid_time: Any) -> None:
    values = {"entity": ["A", "A"], "x": [1, 2], "y": [0, 0]}
    if invalid_time is not None:
        values["t"] = invalid_time
    finding = _audit(_native(values, backend), _identity).findings[0]
    assert finding.verdict is Verdict.OUT_OF_SCOPE
    assert finding.reason is (
        Reason.NO_TIME_COLUMN if invalid_time is None else Reason.TIME_NOT_ORDERABLE
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_singleton_entities(backend: str) -> None:
    data = _native({"entity": ["A", "B"], "t": [0, 0], "x": [1, 2], "y": [0, 0]}, backend)
    report = _audit(data, _identity)
    assert report.overall is Verdict.CLEAR
    assert "2 cutoff(s)" in (report.findings[0].message or "")
