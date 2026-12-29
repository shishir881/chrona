"""Export and audit the real station series using the notebook's tabular workflow."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import polars as pl
from river_case_study import (
    build_frame,
    fill_levels,
    forward_fill,
    gap_window,
    linear_interpolation,
    raw_grid,
)
from sklearn.preprocessing import MinMaxScaler

import chrona


def run(csv_path: Path, output: Path, budget: float) -> None:
    output.mkdir(parents=True, exist_ok=True)
    times, levels = raw_grid(csv_path)
    grid = pd.DataFrame({"t": times, "observed_m": levels})
    grid["linear_m"] = grid["observed_m"].interpolate(method="linear", limit=6)
    grid["forward_fill_m"] = grid["observed_m"].ffill(limit=6)
    np.testing.assert_allclose(
        grid["linear_m"], np.array(fill_levels(levels, causal=False), dtype=float)
    )
    np.testing.assert_allclose(
        grid["forward_fill_m"], np.array(fill_levels(levels, causal=True), dtype=float)
    )

    # Reproduce the notebook: keep continuous chunks strictly longer than 36,
    # split by chunk count (90/10), then fit the scaler on all training levels.
    observed = grid["linear_m"].notna()
    groups = observed.ne(observed.shift()).cumsum()
    chunks = [part.index.to_numpy() for _, part in grid[observed].groupby(groups) if len(part) > 36]
    boundary = int(len(chunks) * 0.9)
    train = np.concatenate(chunks[:boundary])
    test = np.concatenate(chunks[boundary:])
    values = grid[["linear_m"]].to_numpy()
    scaler = MinMaxScaler().fit(values[train])
    all_scaler = MinMaxScaler().fit(values[np.concatenate([train, test])])
    grid["chunk"] = pd.Series(pd.NA, index=grid.index, dtype="Int64")
    grid["partition"] = "discarded"
    grid["scaled_m"] = np.nan
    grid["forecast_origin"] = False
    grid["next_level_m"] = np.nan
    for i, chunk in enumerate(chunks):
        grid.loc[chunk, "chunk"] = i
        grid.loc[chunk, "partition"] = "train" if i < boundary else "test"
        grid.loc[chunk, "scaled_m"] = scaler.transform(values[chunk]).ravel()
        origins = chunk[35:-1]
        grid.loc[origins, "forecast_origin"] = True
        grid.loc[origins, "next_level_m"] = values[origins + 1].ravel()
    grid.to_csv(output / "processed-full.csv", index=False)
    train_origins = grid.index[grid["forecast_origin"] & grid["partition"].eq("train")].tolist()
    test_origins = grid.index[grid["forecast_origin"] & grid["partition"].eq("test")].tolist()
    summary = {
        "source": csv_path.name,
        "sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "chrona_version": chrona.__version__,
        "rows": len(grid),
        "start_npt": str(times[0]),
        "end_npt": str(times[-1]),
        "missing_observed": int(grid["observed_m"].isna().sum()),
        "missing_linear": int(grid["linear_m"].isna().sum()),
        "missing_forward_fill": int(grid["forward_fill_m"].isna().sum()),
        "chunks": len(chunks),
        "train_chunks": boundary,
        "test_chunks": len(chunks) - boundary,
        "train_levels": len(train),
        "test_levels": len(test),
        "train_origins": len(train_origins),
        "test_origins": len(test_origins),
        "train_min_max": [float(scaler.data_min_[0]), float(scaler.data_max_[0])],
        "all_min_max": [float(all_scaler.data_min_[0]), float(all_scaler.data_max_[0])],
        "last_train_origin": str(grid.loc[train_origins[-1], "t"]),
        "first_test_origin": str(grid.loc[test_origins[0], "t"]),
    }
    (output / "preprocessing-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)
    scenarios = []

    def audit(name, backend, data, **kwargs):
        report = chrona.audit(
            data,
            target="y",
            time="t",
            horizon=1,
            row_semantics="origin",
            time_budget_s=budget,
            **kwargs,
        )
        path = output / f"{backend}-{name}.json"
        path.write_text(report.to_json() + "\n")
        (output / f"{backend}-{name}.txt").write_text(report.to_text() + "\n")
        for finding in report.findings:
            scenarios.append(
                {
                    "scenario": name,
                    "backend": backend,
                    "rows": len(data),
                    "detector": finding.code,
                    "verdict": finding.verdict.value,
                    "reason": finding.reason.value if finding.reason else "",
                    "report": path.name,
                }
            )
        pd.DataFrame(scenarios).to_csv(output / "scenario-summary.csv", index=False)
        print(
            backend,
            name,
            [(f.code, f.verdict.value, f.reason) for f in report.findings],
            flush=True,
        )

    window_times, window_levels = gap_window(times, levels)
    for backend in ("pandas", "polars"):
        window = build_frame(backend, window_times, window_levels)
        audit("gap-linear", backend, window, transform_fn=linear_interpolation, detectors=["LK101"])
        audit("gap-forward-fill", backend, window, transform_fn=forward_fill, detectors=["LK101"])
        native = pd.DataFrame({"t": times, "level_m": grid["linear_m"], "y": grid["next_level_m"]})
        data = native if backend == "pandas" else pl.from_pandas(native)
        audit(
            "notebook-scaler",
            backend,
            data,
            pipeline=scaler,
            split=(train.tolist(), test.tolist()),
            detectors=["LK102"],
        )
        audit(
            "all-data-scaler-control",
            backend,
            data,
            pipeline=all_scaler,
            split=(train.tolist(), test.tolist()),
            detectors=["LK102"],
        )
        audit(
            "notebook-split",
            backend,
            data,
            split=(train_origins, test_origins),
            detectors=["LK201", "LK202", "LK204"],
        )
        audit(
            "reversed-split-control",
            backend,
            data,
            split=(test_origins, train_origins),
            detectors=["LK201", "LK202"],
        )
        full = build_frame(backend, times, levels)
        audit("full-linear", backend, full, transform_fn=linear_interpolation, detectors=["LK101"])
        audit("full-forward-fill", backend, full, transform_fn=forward_fill, detectors=["LK101"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget", type=float, default=60)
    args = parser.parse_args()
    run(args.csv, args.output, args.budget)
