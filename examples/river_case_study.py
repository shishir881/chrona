"""Audit gap interpolation on a 10-minute water-level series.

Run with --csv PATH for locally supplied station data or omit it for the
reproducible synthetic example. No raw data is written or uploaded.
"""

from __future__ import annotations

import argparse
import csv
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import narwhals as nw

import chrona

STEP = timedelta(minutes=10)
WINDOW_ROWS = 96
GAP_LIMIT = 6
TIME_HEADER = "dateTime (NPT)"
LEVEL_HEADER = "value (m)"


def _missing(value: float | None) -> bool:
    return value is None or math.isnan(value)


def clean_level(value: float) -> float | None:
    """Apply the notebook's 0.3-20 meter plausibility range after resampling."""
    return value if math.isfinite(value) and 0.3 <= value <= 20 else None


def raw_grid(path: Path) -> tuple[list[datetime], list[float | None]]:
    """Read the station CSV and average measurements in local NPT bins."""
    bins: dict[datetime, list[float]] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not {TIME_HEADER, LEVEL_HEADER}.issubset(reader.fieldnames):
            raise ValueError(f"CSV must contain {TIME_HEADER!r} and {LEVEL_HEADER!r}")
        for row in reader:
            try:
                stamp = datetime.fromisoformat(row[TIME_HEADER].strip())
            except (AttributeError, ValueError):
                continue
            if stamp.tzinfo is not None:
                raise ValueError("expected naive local NPT timestamps in the station CSV")
            bucket = stamp.replace(minute=stamp.minute // 10 * 10, second=0, microsecond=0)
            values = bins.setdefault(bucket, [])
            try:
                value = float(row[LEVEL_HEADER])
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                values.append(value)
    if not bins:
        raise ValueError("no valid timestamps in the CSV")
    start, end = min(bins), max(bins)
    times = [start + i * STEP for i in range((end - start) // STEP + 1)]
    levels = []
    for stamp in times:
        readings = bins.get(stamp, [])
        levels.append(clean_level(sum(readings) / len(readings)) if readings else None)
    return times, levels


def synthetic_grid() -> tuple[list[datetime], list[float | None]]:
    """Provide a water-level rise and a brief sensor outage."""
    start = datetime(2024, 7, 1)
    times = [start + i * STEP for i in range(WINDOW_ROWS)]
    levels: list[float | None] = [
        1.4 + 0.012 * i + 0.08 * math.sin(i / 9) for i in range(WINDOW_ROWS)
    ]
    levels[47:49] = [None, None]
    return times, levels


def gap_window(
    times: list[datetime], levels: list[float | None]
) -> tuple[list[datetime], list[float | None]]:
    """Select the first otherwise observed window with an isolated short gap."""
    midpoint = (WINDOW_ROWS - 1) // 2
    i = 0
    while i < len(levels):
        if not _missing(levels[i]):
            i += 1
            continue
        start = i
        while i < len(levels) and _missing(levels[i]):
            i += 1
        offset = start - midpoint
        if (
            start > 0
            and i < len(levels)
            and i - start <= GAP_LIMIT
            and offset >= 0
            and offset + WINDOW_ROWS <= len(levels)
            and sum(_missing(v) for v in levels[offset : offset + WINDOW_ROWS]) == i - start
        ):
            return times[offset : offset + WINDOW_ROWS], levels[offset : offset + WINDOW_ROWS]
    raise ValueError("no isolated short gap with an otherwise observed 96-row window was found")


def fill_levels(levels: list[float | None], *, causal: bool) -> list[float | None]:
    """Replicate linear interpolation limit=6 or use bounded forward fill."""
    result = list(levels)
    i = 0
    while i < len(levels):
        if not _missing(levels[i]):
            i += 1
            continue
        start = i
        while i < len(levels) and _missing(levels[i]):
            i += 1
        if start == 0:
            continue
        previous = levels[start - 1]
        assert previous is not None
        following = levels[i] if i < len(levels) else None
        for offset in range(min(GAP_LIMIT, i - start)):
            result[start + offset] = (
                previous
                if causal or following is None
                else previous + (following - previous) * (offset + 1) / (i - start + 1)
            )
    return result


def _features(data: Any, *, causal: bool) -> Any:
    levels = nw.from_native(data).get_column("level_m").to_list()
    filled = fill_levels(levels, causal=causal)
    if type(data).__module__.split(".")[0] == "pandas":
        return data.assign(feature=filled)[["t", "feature"]]
    import polars as pl

    return data.with_columns(pl.Series("feature", filled, dtype=pl.Float64)).select("t", "feature")


def linear_interpolation(data: Any) -> Any:
    return _features(data, causal=False)


def forward_fill(data: Any) -> Any:
    return _features(data, causal=True)


def build_frame(backend: str, times: list[datetime], levels: list[float | None]) -> Any:
    data = {"t": times, "level_m": levels, "y": [*levels[1:], None]}
    if backend == "pandas":
        import pandas as pd

        return pd.DataFrame(data)
    import polars as pl

    return pl.DataFrame(data)


def run(backend: str, csv_path: Path | None) -> None:
    times, levels = raw_grid(csv_path) if csv_path is not None else synthetic_grid()
    times, levels = gap_window(times, levels)
    data = build_frame(backend, times, levels)
    source = "local station CSV" if csv_path is not None else "synthetic water-level series"
    print(f"Source: {source}; {len(times)} ten-minute rows; {times[0]} to {times[-1]}")
    print(f"Missing observations in selected window: {sum(_missing(v) for v in levels)}")
    for name, transform, expected in (
        ("linear interpolation", linear_interpolation, chrona.Verdict.LEAK),
        ("bounded forward fill", forward_fill, chrona.Verdict.CLEAR),
    ):
        report = chrona.audit(
            data,
            target="y",
            time="t",
            horizon=1,
            row_semantics="origin",
            transform_fn=transform,
            detectors=["LK101"],
        )
        print(f"{name}: {report.overall.value}")
        print(report.to_text())
        if csv_path is None:
            assert report.overall is expected, report.to_text()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("pandas", "polars"), default="pandas")
    parser.add_argument("--csv", type=Path, help="Local station CSV with original notebook headers")
    args = parser.parse_args()
    run(args.backend, args.csv)
