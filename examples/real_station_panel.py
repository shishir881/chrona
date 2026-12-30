"""Audit explicit panel and availability scenarios using two local real station CSVs."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

import narwhals as nw
import numpy as np
import pandas as pd
import polars as pl
from river_case_study import (
    LEVEL_HEADER,
    TIME_HEADER,
    build_frame,
    fill_levels,
    forward_fill,
    gap_window,
    linear_interpolation,
)

import chrona

ORIGINS = 7 * 24 * 6
STATIONS = ("594", "665")


def station_grid(path: Path, station: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    raw = pd.read_csv(path)
    timestamps = pd.to_datetime(raw[TIME_HEADER], errors="coerce", format="mixed")
    levels = pd.to_numeric(raw[LEVEL_HEADER], errors="coerce")
    samples = pd.DataFrame({"t": timestamps, "level": levels.where(np.isfinite(levels))})
    samples = samples.dropna(subset=["t"])
    valid = samples.dropna(subset=["level"]).copy()
    valid["measured_at"] = valid["t"]
    grid = (
        valid.set_index("t")
        .resample("10min")
        .agg(
            level=("level", "mean"),
            readings=("level", "size"),
            last_observation=("measured_at", "max"),
        )
    )
    axis = pd.date_range(
        samples.t.min().floor("10min"), samples.t.max().floor("10min"), freq="10min"
    )
    grid = grid.reindex(axis)
    grid.index.name = "t"
    grid["readings"] = grid["readings"].fillna(0).astype(int)
    if station == "594":
        # The original univariate notebook supplies this range for station 594.
        grid["level"] = grid["level"].where(grid["level"].between(0.3, 20))
    # No station-specific range was supplied for station 665.
    metadata = {
        "station": station,
        "source": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "raw_rows": len(raw),
        "finite_timestamped_readings": len(valid),
        "grid_rows": len(grid),
        "missing_or_masked": int(grid.level.isna().sum()),
        "start_npt": str(grid.index[0]),
        "end_npt": str(grid.index[-1]),
        "range_mask_m": [0.3, 20] if station == "594" else None,
    }
    return grid, metadata


def peer_feature(data: Any, *, shift: int) -> Any:
    frame = nw.from_native(data).sort(["station", "t"])
    peers = frame.select(
        "t",
        nw.col("station").alias("source"),
        nw.col("level").shift(shift).over("station").alias("feature"),
    )
    return (
        frame.select("station", "t")
        .join(peers, on="t", how="inner")
        .filter(nw.col("station") != nw.col("source"))
        .select("station", "t", "feature")
        .sort(["station", "t"])
        .to_native()
    )


def calibration_reference(data: Any, *, source: str) -> Any:
    frame = nw.from_native(data)
    first = frame.get_column("t").min()
    baseline = frame.filter((nw.col("t") == first) & (nw.col("station") == source))
    return frame.select(
        "station", "t", nw.lit(baseline.get_column("level").mean()).alias("feature")
    ).to_native()


def lagged_level(data: Any, *, steps: int) -> Any:
    frame = nw.from_native(data).sort(["station", "t"])
    return frame.select(
        "station", "t", nw.col("level").shift(steps).over("station").alias("feature")
    ).to_native()


@dataclass(frozen=True)
class Scenario:
    name: str
    expected: dict[str, str]
    kwargs: dict[str, Any]
    target_rows: bool = False


def scenarios(data: pd.DataFrame) -> list[Scenario]:
    midpoint = data.t.sort_values().drop_duplicates().iloc[ORIGINS // 2]
    train = data.index[data.t < midpoint].tolist()
    test = data.index[data.t >= midpoint].tolist()
    chronological = (train, test)
    held_out = (
        data.index[(data.t < midpoint) & data.station.eq("594")].tolist(),
        data.index[(data.t >= midpoint) & data.station.eq("665")].tolist(),
    )
    lag = {"level": "10m"}
    return [
        Scenario(
            "future-peer",
            {"LK205": "LEAK"},
            dict(split=chronological, transform_fn=partial(peer_feature, shift=-1)),
        ),
        Scenario(
            "current-peer",
            {"LK103": "LEAK", "LK205": "CLEAR"},
            dict(
                split=chronological,
                availability_lags=lag,
                transform_fn=partial(peer_feature, shift=0),
            ),
        ),
        Scenario(
            "completed-peer",
            {"LK103": "CLEAR", "LK205": "CLEAR"},
            dict(
                split=chronological,
                availability_lags=lag,
                transform_fn=partial(peer_feature, shift=1),
            ),
        ),
        Scenario(
            "shared-stations-holdout",
            {"LK203": "LEAK"},
            dict(split=chronological, goal="new_entities"),
        ),
        Scenario(
            "shared-stations-forecast",
            {"LK203": "CLEAR"},
            dict(split=chronological, goal="future_time"),
        ),
        Scenario(
            "held-out-calibration",
            {"LK203": "CLEAR", "LK205": "LEAK"},
            dict(
                split=held_out,
                goal="new_entities",
                transform_fn=partial(calibration_reference, source="665"),
            ),
        ),
        Scenario(
            "train-only-calibration",
            {"LK203": "CLEAR", "LK205": "CLEAR"},
            dict(
                split=held_out,
                goal="new_entities",
                transform_fn=partial(calibration_reference, source="594"),
            ),
        ),
        Scenario(
            "target-short-lag",
            {"LK103": "LEAK"},
            dict(
                horizon=3,
                row_semantics="target",
                availability_lags=lag,
                transform_fn=partial(lagged_level, steps=1),
            ),
            target_rows=True,
        ),
        Scenario(
            "target-correct-lag",
            {"LK103": "CLEAR"},
            dict(
                horizon=3,
                row_semantics="target",
                availability_lags=lag,
                transform_fn=partial(lagged_level, steps=4),
            ),
            target_rows=True,
        ),
        Scenario(
            "schedule-unknown",
            {"LK103": "UNDETERMINED"},
            dict(transform_fn=partial(peer_feature, shift=0)),
        ),
    ]


def panel_window(grids: dict[str, pd.DataFrame], index: pd.DatetimeIndex) -> pd.DataFrame:
    records = []
    for station, grid in grids.items():
        part = grid.loc[index].copy()
        part["y"] = part.level.shift(-1)
        part["station"] = station
        records.append(part.iloc[:-1].reset_index())
    panel = (
        pd.concat(records, ignore_index=True).sort_values(["t", "station"]).reset_index(drop=True)
    )
    assert len(panel) == 2 * ORIGINS and panel[["level", "y"]].notna().all().all()
    return panel


def native_frame(frame: pd.DataFrame, backend: str) -> Any:
    if backend == "pandas":
        return frame
    # Explicit lists keep this example runnable without the optional pyarrow package.
    return pl.DataFrame(
        {
            "station": frame.station.tolist(),
            "t": frame.t.tolist(),
            "level": frame.level.tolist(),
            "y": frame.y.tolist(),
        }
    )


def late_bin_window(grid: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Choose a natural late reading at the first sampled LK103 quantile."""
    rows = 96
    offset = int(0.3 * (rows - 1))
    late_positions = np.flatnonzero(grid.level.notna() & (grid.last_observation > grid.index))
    for position in late_positions:
        start = int(position) - offset
        stop = start + rows + 1
        if start < 0 or stop > len(grid):
            continue
        candidate = grid.iloc[start:stop].copy()
        if candidate.level.isna().any():
            continue
        candidate["y"] = candidate.level.shift(-1)
        candidate["station"] = "665"
        return candidate.iloc[:-1].reset_index(), grid.index[position]
    raise ValueError("no complete late-observation window found for station 665")


def run(path_594: Path, path_665: Path, output: Path, repeats: int) -> None:
    output.mkdir(parents=True, exist_ok=True)
    grids = {}
    sources = []
    for station, path in zip(STATIONS, (path_594, path_665), strict=True):
        grids[station], metadata = station_grid(path, station)
        sources.append(metadata)
    overlap = pd.concat(grids, axis=1, join="inner")
    overlap.columns = [f"{station}_{column}" for station, column in overlap.columns]
    overlap.to_csv(output / "paired-grid.csv", index_label="t")
    complete = overlap[["594_level", "665_level"]].notna().all(axis=1)
    groups = complete.ne(complete.shift()).cumsum()
    runs = [part.index for _, part in overlap[complete].groupby(groups) if len(part) >= ORIGINS + 1]
    if not runs:
        raise ValueError("no complete seven-day two-station window plus a next observation")
    windows = {"early": runs[0][: ORIGINS + 1], "late": runs[-1][-ORIGINS - 1 :]}
    if windows["early"][-1] >= windows["late"][0]:
        raise ValueError("two non-overlapping complete seven-day windows are required")
    metadata = {
        "sources": sources,
        "overlap_bins": len(overlap),
        "complete_paired_bins": int(complete.sum()),
        "availability_assumption": (
            "complete left-labelled ten-minute bin is available at bin end; "
            "actual delivery time unknown"
        ),
        "windows": {
            name: {
                "first_origin": str(idx[0]),
                "last_origin": str(idx[-2]),
                "last_target": str(idx[-1]),
                "origins_per_station": ORIGINS,
            }
            for name, idx in windows.items()
        },
    }
    (output / "data-summary.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2), flush=True)
    results = []

    def record(
        window: str, backend: str, frame: Any, scenario: Scenario, common: dict[str, Any]
    ) -> None:
        first = None
        for repeat in range(repeats):
            started = time.perf_counter()
            report = chrona.audit(
                frame, **(common | scenario.kwargs), detectors=list(scenario.expected)
            )
            payload = report.to_json()
            if first is None:
                first = payload
            stem = f"{window}-{backend}-{scenario.name}-run{repeat + 1}"
            (output / f"{stem}.json").write_text(payload + "\n")
            (output / f"{stem}.txt").write_text(report.to_text() + "\n")
            actual = {finding.code: finding.verdict.value for finding in report.findings}
            row = {
                "window": window,
                "backend": backend,
                "scenario": scenario.name,
                "run": repeat + 1,
                "rows": len(frame),
                "elapsed_s": round(time.perf_counter() - started, 3),
                "expected": scenario.expected,
                "actual": actual,
                "reasons": {f.code: f.reason.value if f.reason else None for f in report.findings},
                "matches_expected": actual == scenario.expected,
                "byte_identical_to_first": payload == first,
                "report": f"{stem}.json",
            }
            results.append(row)
            (output / "scenario-summary.json").write_text(json.dumps(results, indent=2) + "\n")
            print(json.dumps(row), flush=True)

    for window, index in windows.items():
        panel = panel_window(grids, index)
        frame = panel[["station", "t", "level", "y"]]
        for label, shift in (("future_peer", -1), ("current_peer", 0), ("completed_peer", 1)):
            feature = peer_feature(frame, shift=shift).rename(columns={"feature": label})
            panel = panel.merge(feature, on=["station", "t"], validate="one_to_one", sort=False)
        panel.to_csv(output / f"{window}-panel.csv", index=False)
        for backend in ("pandas", "polars"):
            for scenario in scenarios(frame):
                scenario_frame = frame.assign(y=frame.level) if scenario.target_rows else frame
                native = native_frame(scenario_frame, backend)
                record(
                    window,
                    backend,
                    native,
                    scenario,
                    {
                        "target": "y",
                        "time": "t",
                        "entity": "station",
                        "horizon": 1,
                        "row_semantics": "origin",
                    },
                )

    other = grids["665"]
    times, levels = gap_window(
        other.index.to_pydatetime().tolist(),
        [None if pd.isna(v) else float(v) for v in other.level],
    )
    pd.DataFrame(
        {
            "t": times,
            "observed_m": levels,
            "linear_m": fill_levels(levels, causal=False),
            "forward_fill_m": fill_levels(levels, causal=True),
        }
    ).to_csv(output / "station-665-gap.csv", index=False)
    for backend in ("pandas", "polars"):
        native = build_frame(backend, times, levels)
        for name, transform, expected in (
            ("linear", linear_interpolation, "LEAK"),
            ("forward-fill", forward_fill, "CLEAR"),
        ):
            record(
                "station-665-gap",
                backend,
                native,
                Scenario(name, {"LK101": expected}, {"transform_fn": transform}),
                {"target": "y", "time": "t", "horizon": 1, "row_semantics": "origin"},
            )
    late_panel, witness = late_bin_window(other.loc[overlap.index])
    late_panel.to_csv(output / "station-665-bin-timing.csv", index=False)
    raw = pd.read_csv(path_665)
    observed_at = pd.to_datetime(raw[TIME_HEADER], errors="coerce", format="mixed")
    values = pd.to_numeric(raw[LEVEL_HEADER], errors="coerce")
    within = (observed_at >= witness) & (observed_at < witness + pd.Timedelta(minutes=10))
    finite = within & np.isfinite(values)
    sample_rows = [
        {"observed_at": str(stamp), "level_m": float(value)}
        for stamp, value in zip(observed_at[finite], values[finite], strict=True)
    ]
    actual = late_panel.loc[late_panel.t.eq(witness)].iloc[0]
    (output / "station-665-bin-timing-witness.json").write_text(
        json.dumps(
            {
                "bin_start": str(witness),
                "last_observation": str(actual.last_observation),
                "completed_mean_m": float(actual.level),
                "observations": sample_rows,
                "minimum_elapsed_observation_delay_s": (
                    actual.last_observation - witness
                ).total_seconds(),
            },
            indent=2,
        )
        + "\n"
    )
    for backend in ("pandas", "polars"):
        native = native_frame(late_panel[["station", "t", "level", "y"]], backend)
        for name, steps, expected in (
            ("left-labelled-current", 0, "LEAK"),
            ("previous-completed-bin", 1, "CLEAR"),
        ):
            record(
                "station-665-bin-timing",
                backend,
                native,
                Scenario(
                    name,
                    {"LK103": expected},
                    {
                        "transform_fn": partial(lagged_level, steps=steps),
                        "availability_lags": {"level": "10m"},
                    },
                ),
                {
                    "target": "y",
                    "time": "t",
                    "entity": "station",
                    "horizon": 1,
                    "row_semantics": "origin",
                },
            )
    if not all(row["matches_expected"] and row["byte_identical_to_first"] for row in results):
        raise RuntimeError(
            "unexpected verdict or non-identical repeated report; inspect scenario-summary.json"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--station-594", type=Path, required=True)
    parser.add_argument("--station-665", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least one")
    run(args.station_594, args.station_665, args.output, args.repeats)
