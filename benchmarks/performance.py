"""Dedicated LK101 runtime check, run with python -m benchmarks.performance."""

from __future__ import annotations

import time
from typing import Any

import narwhals as nw

import chrona
from chrona.report import Verdict


def _identity(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t", "x").to_native()


def check(backend: str) -> None:
    rows = 20_000
    values = {
        "entity": ["A"] * rows,
        "t": list(range(rows)),
        "x": list(range(rows)),
        "y": [0] * rows,
        **{f"v{i}": [float(i)] * rows for i in range(46)},
    }
    if backend == "pandas":
        import pandas as pd

        data = pd.DataFrame(values)
    else:
        import polars as pl

        data = pl.DataFrame(values)
    assert data.shape == (20_000, 50)
    started = time.perf_counter()
    report = chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        transform_fn=_identity,
        detectors=["LK101"],
        time_budget_s=30,
    )
    elapsed = time.perf_counter() - started
    print(f"LK101 {backend} 20000 x 50: {elapsed:.3f}s")
    if elapsed > 25:
        print(f"::warning::LK101 {backend} runtime {elapsed:.3f}s exceeds 25s review flag")
    assert report.overall is Verdict.CLEAR, report.to_text()
    coverage = report.scope["lookahead_coverage"]
    assert isinstance(coverage, dict)
    assert coverage["eligible_boundaries"] == rows - 1
    assert coverage["planned_boundaries"] == coverage["checked_boundaries"] == 6
    assert coverage["planned_trials"] == coverage["completed_trials"] == 15
    assert coverage["runnable_trials"] == 15
    assert coverage["sampled"] is True
    assert report.scope["target_availability_coverage"] == {
        "label_observations": rows,
        "checked_label_observations": 2,
    }
    assert elapsed < 30


if __name__ == "__main__":
    for backend in ("pandas", "polars"):
        check(backend)
