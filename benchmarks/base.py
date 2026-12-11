"""Benchmark case model and synthetic data helpers.

The recipe API is fixed by the playbook: every leak case has an honest control
that differs only in the leaking step.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from chrona.report import Verdict

CaseKind = Literal["leak", "control"]


@dataclass(frozen=True)
class CaseInputs:
    data: Any
    kwargs: dict[str, Any]


@dataclass(frozen=True)
class Case:
    id: str
    detector: str
    kind: CaseKind
    expected: Verdict
    build: Callable[[int, str], CaseInputs]


REGIMES: dict[str, tuple[Any, ...]] = {
    "horizon": (1, 7, 24),
    "freq": ("h", "D"),
    "panel": ("single", "ten"),
    "backend": ("pandas", "polars"),
}


def synth_frame(
    backend: str,
    *,
    rows: int = 24,
    entities: tuple[str, ...] = ("A",),
    leak_marker: bool = False,
) -> Any:
    """Build a small deterministic frame on the requested backend."""

    from datetime import datetime, timedelta

    start = datetime(2024, 1, 1)
    data: dict[str, list[Any]] = {
        "t": [start + timedelta(hours=index) for index in range(rows)],
        "y": [float((index * 7) % 11) for index in range(rows)],
        "x": [float(index) for index in range(rows)],
        "entity": [entities[index % len(entities)] for index in range(rows)],
    }
    if leak_marker:
        data["leak_marker"] = [True] * rows
    if backend == "pandas":
        import pandas as pd

        return pd.DataFrame(data)
    if backend == "polars":
        import polars as pl

        return pl.DataFrame(data)
    raise ValueError(f"unknown backend: {backend}")
