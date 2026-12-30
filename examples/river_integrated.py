"""Replay LK101 and LK202 together on exported real notebook forecast origins."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import pandas as pd
import polars as pl
from river_case_study import forward_fill, linear_interpolation

import chrona


def run(processed: Path, output: Path, budget: float, repeats: int) -> None:
    output.mkdir(parents=True, exist_ok=True)
    grid = pd.read_csv(processed, parse_dates=["t"], float_precision="round_trip")
    split = tuple(
        grid.index[grid["forecast_origin"] & grid["partition"].eq(partition)].tolist()
        for partition in ("train", "test")
    )
    native = grid[["t", "observed_m", "next_level_m"]].rename(
        columns={"observed_m": "level_m", "next_level_m": "y"}
    )
    summary = []
    for backend in ("pandas", "polars"):
        frame = native if backend == "pandas" else pl.from_pandas(native)
        for name, transform in (("linear", linear_interpolation), ("forward-fill", forward_fill)):
            reference = None
            for index in range(repeats):
                start = time.perf_counter()
                report = chrona.audit(
                    frame,
                    target="y",
                    time="t",
                    horizon=1,
                    row_semantics="origin",
                    split=split,
                    transform_fn=transform,
                    detectors=["LK101", "LK202"],
                    time_budget_s=budget,
                )
                elapsed = time.perf_counter() - start
                payload = report.to_json()
                stem = f"{backend}-{name}-run{index + 1}"
                (output / f"{stem}.json").write_text(payload + "\n", encoding="utf-8")
                (output / f"{stem}.txt").write_text(report.to_text() + "\n", encoding="utf-8")
                if reference is None:
                    reference = payload
                row = {
                    "backend": backend,
                    "feature": name,
                    "run": index + 1,
                    "elapsed_s": round(elapsed, 3),
                    "overall": report.overall.value,
                    "byte_identical_to_first": payload == reference,
                    "depth": report.scope.get("lookahead_depth"),
                    "findings": {f.code: f.verdict.value for f in report.findings},
                    "reasons": {
                        f.code: f.reason.value if f.reason else None for f in report.findings
                    },
                    "report": f"{stem}.json",
                }
                summary.append(row)
                (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed", type=Path, required=True, help="Processed CSV from step 45")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget", type=float, default=300)
    parser.add_argument("--repeats", type=int, default=2)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    run(args.processed, args.output, args.budget, args.repeats)
