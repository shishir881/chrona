"""LK202 torture fixtures: awkward timestamps, panels, duplicates, and dtypes.

Each fixture is a leak/control pair over the same frame. The verdict must stay
tied to the measured gap, not to row order, timezone representation, duplicate
timestamps, panel size, or unrelated NaN/categorical columns.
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


def _hours(count: int, tz: ZoneInfo | None = None) -> list[datetime]:
    return [START.replace(tzinfo=tz) + timedelta(hours=index) for index in range(count)]


def _frame(
    backend: str,
    times: list[Any],
    entities: list[str],
    values: list[float] | None = None,
    *,
    categorical: bool = False,
) -> Any:
    data: dict[str, list[Any]] = {
        "t": times,
        "y": values if values is not None else [float(index) for index in range(len(times))],
        "entity": entities,
    }
    if categorical:
        data["cat"] = ["red" if index % 2 == 0 else "blue" for index in range(len(times))]
    if backend == "pandas":
        frame = pd.DataFrame(data)
        if categorical:
            frame["cat"] = pd.Categorical(frame["cat"])
        return frame
    frame = pl.DataFrame(data)
    if categorical:
        frame = frame.with_columns(pl.Series("cat", data["cat"], dtype=pl.Categorical))
    return frame


def _audit(data: Any, split: SplitIndices, *, horizon: int, **kwargs: Any) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        horizon=horizon,
        split=split,
        **kwargs,
        detectors=["LK202"],
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_tz_aware_timestamps(backend: str) -> None:
    times = _hours(8, KATHMANDU)
    frame = _frame(backend, times, ["A"] * 8)

    leak = _audit(frame, SplitIndices.from_positions(range(4), range(4, 8)), horizon=2)
    assert leak.overall is Verdict.LEAK
    finding = leak.findings[0]
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["train_time"] == "2024-01-01T03:00:00+05:45"
    assert details["test_time"] == "2024-01-01T04:00:00+05:45"
    assert details["measured_gap"] == "1:00:00"
    assert details["required_gap"] == "2:00:00"

    control = _audit(frame, SplitIndices.from_positions(range(4), (6, 7)), horizon=2)
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsorted_timestamps_within_the_entity(backend: str) -> None:
    # Rows are stored newest-first; only the split membership decides.
    times = list(reversed(_hours(8)))
    frame = _frame(backend, times, ["A"] * 8)

    leak = _audit(frame, SplitIndices.from_positions((7, 6, 5, 4), (3, 2, 1, 0)), horizon=2)
    assert leak.overall is Verdict.LEAK

    control = _audit(frame, SplitIndices.from_positions((7, 6, 5, 4), (1, 0)), horizon=2)
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_ten_entities_with_different_ranges(backend: str) -> None:
    times: list[datetime] = []
    entities: list[str] = []
    for entity in range(10):
        for step in range(4):
            times.append(START + timedelta(hours=entity * 3 + step))
            entities.append(f"E{entity}")
    frame = _frame(backend, times, entities)

    train = tuple(index for base in range(0, 40, 4) for index in (base, base + 1))
    leak_test = tuple(index for base in range(0, 40, 4) for index in (base + 2, base + 3))
    control_test = tuple(base + 3 for base in range(0, 40, 4))

    leak = _audit(
        frame, SplitIndices.from_positions(train, leak_test), horizon=2, split_scope="entity"
    )
    assert leak.overall is Verdict.LEAK
    finding = leak.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["violations"] == 10

    control = _audit(
        frame, SplitIndices.from_positions(train, control_test), horizon=2, split_scope="entity"
    )
    assert control.overall is Verdict.CLEAR
    assert control.findings[0].message is not None
    assert "checked 10 scope(s)" in control.findings[0].message


@pytest.mark.parametrize("backend", BACKENDS)
def test_nan_and_categorical_columns_do_not_change_the_verdict(backend: str) -> None:
    times = _hours(8)
    values = [float("nan"), 1.0, 2.0, float("nan"), 4.0, 5.0, 6.0, float("nan")]
    frame = _frame(backend, times, ["A"] * 8, values, categorical=True)

    leak = _audit(frame, SplitIndices.from_positions(range(4), range(4, 8)), horizon=2)
    assert leak.overall is Verdict.LEAK

    control = _audit(frame, SplitIndices.from_positions(range(4), (6, 7)), horizon=2)
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_duplicate_timestamps(backend: str) -> None:
    times = [
        START,
        START,
        START + timedelta(hours=1),
        START + timedelta(hours=1),
        START + timedelta(hours=2),
        START + timedelta(hours=2),
        START + timedelta(hours=3),
        START + timedelta(hours=3),
    ]
    frame = _frame(backend, times, ["A"] * 8)

    # Duplicates inside each split do not change the boundary: 01:00 < 02:00
    # and the gap is exactly one step.
    control = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (4, 5, 6, 7)), horizon=1)
    assert control.overall is Verdict.CLEAR

    # A duplicate timestamp spans the split: earliest test 01:00 is before the
    # latest train 02:00.
    leak = _audit(frame, SplitIndices.from_positions((0, 1, 4, 5), (2, 3, 6, 7)), horizon=1)
    assert leak.overall is Verdict.LEAK
    finding = leak.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["train_time"] == "2024-01-01T02:00:00"
    assert finding.evidence.details["test_time"] == "2024-01-01T01:00:00"
    assert finding.evidence.details["required_gap"] == "1:00:00"


@pytest.mark.parametrize("backend", BACKENDS)
def test_one_row_test_set(backend: str) -> None:
    times = _hours(6)
    frame = _frame(backend, times, ["A"] * 6)

    control = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (5,)), horizon=2)
    assert control.overall is Verdict.CLEAR

    leak = _audit(frame, SplitIndices.from_positions((0, 1, 2, 3), (4,)), horizon=2)
    assert leak.overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_repeated_local_hour_counts_as_two_instants(backend: str) -> None:
    from datetime import UTC

    zone = ZoneInfo("America/New_York")
    times = [
        (datetime(2024, 11, 3, 4, tzinfo=UTC) + timedelta(hours=i)).astimezone(zone)
        for i in range(5)
    ]
    frame = _frame(backend, times, ["A"] * len(times))
    for start, expected in [(2, Verdict.LEAK), (3, Verdict.CLEAR)]:
        report = _audit(frame, SplitIndices.from_positions([1], [start]), horizon=2)
        assert report.overall is expected
        if expected is Verdict.LEAK:
            assert report.findings[0].evidence.details["observed_steps"] == 1
