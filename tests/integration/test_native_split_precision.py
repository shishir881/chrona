"""Native temporal split regressions and LK101/LK202 integration."""

from __future__ import annotations

from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.context import SplitIndices
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")
BASE = pd.Timestamp("2024-01-01").value


def _frame(
    backend: str,
    offsets: list[int | None],
    *,
    axis: str = "datetime",
    entities: list[str] | None = None,
) -> Any:
    ticks = [
        None if value is None else value + (0 if axis == "duration" else BASE) for value in offsets
    ]
    columns: dict[str, Any] = {
        "x": [float(i) for i in range(len(ticks))],
        "y": [float(i) for i in range(len(ticks))],
    }
    if entities is not None:
        columns["entity"] = entities
    if backend == "pandas":
        values = pd.Series(ticks, dtype="Int64")
        times = (
            pd.to_timedelta(values, unit="ns")
            if axis == "duration"
            else pd.to_datetime(values, unit="ns", utc=axis == "aware")
        )
        return pd.DataFrame({"t": times, **columns})
    dtype = (
        pl.Duration("ns")
        if axis == "duration"
        else pl.Datetime("ns", "UTC" if axis == "aware" else None)
    )
    return pl.DataFrame({"t": pl.Series(ticks, dtype=pl.Int64).cast(dtype), **columns})


def _audit(
    data: Any, split: SplitIndices, *, horizon: int = 1, **kwargs: Any
) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        split=split,
        horizon=horizon,
        detectors=["LK201", "LK202"],
        **kwargs,
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("axis", ["datetime", "aware", "duration"])
def test_one_nanosecond_gap_and_order(backend: str, axis: str) -> None:
    data = _frame(backend, list(range(8)), axis=axis)
    split = SplitIndices.from_positions(range(4), range(4, 8))
    control = _audit(data, split)
    assert control.overall is Verdict.CLEAR, control.to_text()
    assert "smallest gap 1ns >= required gap 1ns" in (control.findings[1].message or "")

    report = _audit(data, split, horizon=2)
    findings = {item.code: item for item in report.findings}
    assert findings["LK201"].verdict is Verdict.CLEAR
    gap = findings["LK202"]
    assert gap.verdict is Verdict.LEAK, report.to_text()
    assert gap.evidence is not None
    details = gap.evidence.details
    assert (details["measured_gap"], details["required_gap"], details["step"]) == (
        "1ns",
        "2ns",
        "1ns",
    )
    assert details["train_time"] == (
        "3ns"
        if axis == "duration"
        else "2024-01-01T00:00:00.000000003" + ("+00:00" if axis == "aware" else "")
    )
    assert report.to_json() == _audit(data, split, horizon=2).to_json()


@pytest.mark.parametrize("backend", BACKENDS)
def test_reversed_and_equal_nanosecond_origins(backend: str) -> None:
    data = _frame(backend, [0, 1, 2, 2, 3, 4])
    for train, test, measured, train_time in [
        ((0, 2), (3, 4, 5), "0ns", "2024-01-01T00:00:00.000000002"),
        ((2, 4), (1, 3, 5), "-2ns", "2024-01-01T00:00:00.000000003"),
    ]:
        report = _audit(data, SplitIndices(train, test))
        findings = {item.code: item for item in report.findings}
        assert all(item.verdict is Verdict.LEAK for item in findings.values()), report.to_text()
        order, gap = findings["LK201"].evidence, findings["LK202"].evidence
        assert order is not None and gap is not None
        assert order.details["train_time"] == train_time
        assert gap.details["train_time"] == train_time
        assert gap.details["measured_gap"] == measured
        assert gap.details["step"] == "1ns"


@pytest.mark.parametrize("backend", BACKENDS)
def test_fractional_microsecond_cadence_cannot_hide_short_gap(backend: str) -> None:
    data = _frame(backend, [0, 1500, 3000, 5500, 7000, 8500])
    report = _audit(data, SplitIndices((0, 1, 2), (3, 4, 5)), horizon=2)
    gap = next(item for item in report.findings if item.code == "LK202")
    assert gap.verdict is Verdict.LEAK, report.to_text()
    assert gap.evidence is not None
    details = gap.evidence.details
    assert (details["step"], details["measured_gap"], details["required_gap"]) == (
        "1500ns",
        "2500ns",
        "3000ns",
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_native_panel_cadence_and_missing_time(backend: str) -> None:
    # The unassigned 2ns observation gives A its exact two-step control.
    data = _frame(backend, [0, 1, 3, 4, 0, 5, 10, 15, 2], entities=["A"] * 4 + ["B"] * 4 + ["A"])
    split = SplitIndices((0, 1, 4, 5), (2, 3, 6, 7))
    report = _audit(data, split, horizon=2, entity="entity")
    gap = next(item for item in report.findings if item.code == "LK202")
    assert gap.verdict is Verdict.LEAK, report.to_text()
    assert gap.evidence is not None
    assert gap.evidence.details["entity"] == "B"
    assert gap.evidence.details["step"] == "5ns"
    assert gap.evidence.details["measured_gap"] == "5ns"
    assert gap.evidence.details["required_gap"] == "10ns"

    missing = _frame(backend, [0, 1, 3, None])
    report = _audit(missing, SplitIndices((0, 1), (2, 3)))
    assert all(
        item.verdict is Verdict.UNDETERMINED and item.reason is Reason.TIES_UNORDERABLE
        for item in report.findings
    ), report.to_text()


def _lead(data: Any) -> Any:
    return nw.from_native(data).select("t", nw.col("x").shift(-1).alias("feature")).to_native()


@pytest.mark.parametrize("backend", BACKENDS)
def test_native_gap_consumes_measured_lookahead_depth(backend: str) -> None:
    data = _frame(backend, list(range(24)))
    split = SplitIndices.from_positions(range(12), range(12, 24))
    assert _audit(data, split).overall is Verdict.CLEAR
    report = chrona.audit(
        data,
        target="y",
        time="t",
        split=split,
        transform_fn=_lead,
        detectors=["LK101", "LK201", "LK202"],
    )
    findings = {item.code: item for item in report.findings}
    assert findings["LK101"].verdict is Verdict.LEAK
    assert findings["LK201"].verdict is Verdict.CLEAR
    gap = findings["LK202"]
    assert gap.verdict is Verdict.LEAK, report.to_text()
    assert gap.evidence is not None
    assert report.scope["lookahead_depth"] == 1
    assert gap.evidence.details["depth_measured"] is True
    assert gap.evidence.details["required_steps"] == 2
    assert gap.evidence.details["measured_gap"] == "1ns"
    assert gap.evidence.details["required_gap"] == "2ns"
