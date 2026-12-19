"""Shared test helpers. No network, no sleeps outside explicit timeout tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pandas as pd
import polars as pl
import pytest

from chrona.detectors.registry import _REGISTRY
from tests.fake_detector import FakeDetector

ROWS = 12
START = datetime(2024, 1, 1, tzinfo=UTC)


def _times(rows: int = ROWS) -> list[datetime]:
    return [START + timedelta(hours=index) for index in range(rows)]


def _values() -> dict[str, list[Any]]:
    return {
        "t": _times(),
        "entity": ["A" if index % 2 == 0 else "B" for index in range(ROWS)],
        "y": [None if index == 4 else float(index) for index in range(ROWS)],
        "x": [index * 2 for index in range(ROWS)],
        "cat": ["red" if index % 2 == 0 else "blue" for index in range(ROWS)],
    }


def pandas_frame() -> pd.DataFrame:
    values = _values()
    frame = pd.DataFrame(values)
    frame["cat"] = pd.Categorical(frame["cat"])
    frame["t"] = pd.to_datetime(frame["t"], utc=True)
    return frame


def polars_frame() -> pl.DataFrame:
    values = _values()
    return pl.DataFrame(
        {
            "t": pl.Series(values["t"], dtype=pl.Datetime("us", "UTC")),
            "entity": values["entity"],
            "y": values["y"],
            "x": values["x"],
            "cat": pl.Series(values["cat"], dtype=pl.Categorical),
        }
    )


def pandas_marker_frame(marker: bool = True) -> pd.DataFrame:
    frame = pandas_frame()
    frame["leak_marker"] = marker
    return frame


def polars_marker_frame(marker: bool = True) -> pl.DataFrame:
    frame = polars_frame()
    return frame.with_columns(pl.Series("leak_marker", [marker] * frame.height))


@pytest.fixture
def fake_detector(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(_REGISTRY, "LK000", FakeDetector)
