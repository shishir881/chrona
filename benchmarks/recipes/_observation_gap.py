"""Observed-step boundaries crossing a weekend or an irregular sampling interval."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from benchmarks.base import Case, CaseInputs, Regime
from chrona.context import SplitIndices
from chrona.report import Verdict

Axis = Literal["business", "irregular"]
LAST_TRAIN = 99


def _axis(axis: Axis, step: timedelta, horizon: int) -> list[datetime]:
    # January 1, 2024 is a Monday. Daily business row 99 is Friday May 17.
    boundary = datetime(2024, 5, 17, 23 if step < timedelta(days=1) else 0)

    def advance(value: datetime, delta: timedelta) -> datetime:
        value += delta
        while axis == "business" and value.weekday() >= 5:
            value += delta
        return value

    times = [boundary]
    for _ in range(LAST_TRAIN):
        times.append(advance(times[-1], -step))
    times.reverse()
    if horizon == 1:
        times.append(boundary)  # Separate row positions at the same timestamp.
    for index in range(horizon + 4):
        delta = 4 * step if axis == "irregular" and index == 0 else step
        times.append(advance(times[-1], delta))
    return times


def observation_gap_case(axis: Axis, *, control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        regime = regime or Regime(5, "D", "single")
        step = timedelta(days=1) if regime.freq == "D" else timedelta(hours=1)
        times = _axis(axis, step, regime.horizon)
        entities = regime.entities
        count = len(entities)
        columns = {
            "t": [time for time in times for _ in entities],
            "entity": list(entities) * len(times),
            "y": list(range(len(times) * count)),
        }
        if backend == "pandas":
            import pandas as pd

            frame = pd.DataFrame(columns)
        elif backend == "polars":
            import polars as pl

            frame = pl.DataFrame(columns)
        else:
            raise ValueError(f"unknown backend: {backend}")
        first_test = LAST_TRAIN + regime.horizon - int(not control) + int(regime.horizon == 1)
        return CaseInputs(
            frame,
            {
                "target": "y",
                "time": "t",
                "entity": "entity",
                "horizon": regime.horizon,
                "split_scope": "entity",
                "split": SplitIndices.from_positions(
                    range((LAST_TRAIN + 1) * count), range(first_test * count, len(frame))
                ),
            },
        )

    return Case(
        id=f"lk202-observed-{axis}-{'boundary-control' if control else 'short-leak'}",
        detector="LK202",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )
