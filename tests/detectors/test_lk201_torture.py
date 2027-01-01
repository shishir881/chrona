"""LK201 torture fixtures: awkward but in-scope timestamps and panel shapes.

Each fixture is a leak/control pair over the same data. The detector must keep
the verdict tied to temporal order, not to row order, timezone representation,
duplicates, panel size, or unrelated NaN values.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.context import SplitIndices
from chrona.report import Verdict

START = datetime(2024, 1, 1)
BACKENDS = ("pandas", "polars")
KATHMANDU = ZoneInfo("Asia/Kathmandu")


def _frame(
    backend: str,
    times: list[Any],
    entities: list[str],
    values: list[float] | None = None,
) -> Any:
    data: dict[str, list[Any]] = {
        "t": times,
        "y": values if values is not None else [float(index) for index in range(len(times))],
        "entity": entities,
    }
    if backend == "pandas":
        return pd.DataFrame(data)
    return pl.DataFrame(data)


def _audit(data: Any, split: SplitIndices, **kwargs: Any) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        split=split,
        **kwargs,
        detectors=["LK201"],
    )


def _hours(count: int, tz: ZoneInfo | None = None) -> list[datetime]:
    return [START.replace(tzinfo=tz) + timedelta(hours=index) for index in range(count)]


@pytest.mark.parametrize("backend", BACKENDS)
def test_tz_aware_timestamps(backend: str) -> None:
    times = _hours(8, KATHMANDU)
    frame = _frame(backend, times, ["A"] * 8)

    leak = _audit(frame, SplitIndices.from_positions(range(0, 8, 2), range(1, 8, 2)))
    assert leak.overall is Verdict.LEAK
    assert leak.findings[0].evidence is not None
    assert leak.findings[0].evidence.details["train_time"] == "2024-01-01T06:00:00+05:45"

    control = _audit(frame, SplitIndices.from_positions(range(4), range(4, 8)))
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_row_order_does_not_matter(backend: str) -> None:
    # Rows are stored in reverse time order; only the split membership decides.
    times = list(reversed(_hours(8)))
    frame = _frame(backend, times, ["A"] * 8)

    control = _audit(frame, SplitIndices.from_positions((4, 5, 6, 7), (0, 1, 2, 3)))
    assert control.overall is Verdict.CLEAR

    leak = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (4, 5, 6, 7)))
    assert leak.overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_ten_entities_with_different_ranges(backend: str) -> None:
    times: list[datetime] = []
    entities: list[str] = []
    for entity in range(10):
        for step in range(4):
            times.append(START + timedelta(hours=entity * 3 + step))
            entities.append(f"E{entity}")
    frame = _frame(backend, times, entities)

    control = _audit(
        frame,
        SplitIndices.from_positions(
            tuple(index for base in range(0, 40, 4) for index in (base, base + 1)),
            tuple(index for base in range(0, 40, 4) for index in (base + 2, base + 3)),
        ),
        split_scope="entity",
    )
    assert control.overall is Verdict.CLEAR
    assert control.findings[0].message is not None
    assert "checked 10 scope(s)" in control.findings[0].message

    leak = _audit(
        frame,
        SplitIndices.from_positions(
            tuple(index for base in range(0, 40, 4) for index in (base, base + 3)),
            tuple(index for base in range(0, 40, 4) for index in (base + 1, base + 2)),
        ),
        split_scope="entity",
    )
    assert leak.overall is Verdict.LEAK
    assert leak.findings[0].evidence is not None
    assert leak.findings[0].evidence.details["violations"] == 10


@pytest.mark.parametrize("backend", BACKENDS)
def test_duplicate_timestamps(backend: str) -> None:
    times = [
        START,
        START,
        START.replace(hour=1),
        START.replace(hour=1),
        START.replace(hour=2),
        START.replace(hour=2),
        START.replace(hour=3),
        START.replace(hour=3),
    ]
    frame = _frame(backend, times, ["A"] * 8)

    # Duplicates inside each split do not change the boundary: 01:00 < 02:00.
    control = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (4, 5, 6, 7)))
    assert control.overall is Verdict.CLEAR

    # A duplicate timestamp spans the split: earliest test 01:00 is not later
    # than the latest train 02:00.
    leak = _audit(frame, SplitIndices.from_positions((0, 1, 4, 5), (2, 3, 6, 7)))
    assert leak.overall is Verdict.LEAK
    assert leak.findings[0].evidence is not None
    assert leak.findings[0].evidence.details["train_time"] == "2024-01-01T02:00:00"
    assert leak.findings[0].evidence.details["test_time"] == "2024-01-01T01:00:00"


@pytest.mark.parametrize("backend", BACKENDS)
def test_one_row_test_set(backend: str) -> None:
    times = _hours(5)
    frame = _frame(backend, times, ["A"] * 5)

    control = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (4,)))
    assert control.overall is Verdict.CLEAR

    leak = _audit(frame, SplitIndices.from_positions((1, 2, 3, 4), (0,)))
    assert leak.overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_nan_in_non_time_columns_does_not_change_the_verdict(backend: str) -> None:
    times = _hours(6)
    values = [float("nan"), 1.0, 2.0, float("nan"), 4.0, 5.0]
    frame = _frame(backend, times, ["A"] * 6, values)

    control = _audit(frame, SplitIndices.from_positions((0, 1, 2), (3, 4, 5)))
    assert control.overall is Verdict.CLEAR

    reversed_times = list(reversed(times))
    leak_frame = _frame(backend, reversed_times, ["A"] * 6, values)
    leak = _audit(leak_frame, SplitIndices.from_positions((0, 1, 2), (3, 4, 5)))
    assert leak.overall is Verdict.LEAK
