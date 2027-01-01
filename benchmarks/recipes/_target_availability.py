"""Origin-row labels become available horizon observations after their row."""

from __future__ import annotations

from functools import partial
from typing import Any, Literal

import narwhals as nw

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.report import Verdict

Mode = Literal["alias", "short-lag", "just-early", "on-time", "passthrough"]


def _feature(data: Any, *, lag: int | None) -> Any:
    frame = nw.from_native(data)
    feature = nw.col("x") if lag is None else nw.col("y").shift(lag).over("entity")
    return frame.select("entity", "t", "y", feature.alias("feature")).to_native()


def target_availability_case(mode: Mode) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        regime = regime or Regime(7, "D", "single")
        horizon = regime.horizon
        lags = {
            "alias": 0,
            "short-lag": min(1, horizon - 1),
            "just-early": horizon - 1,
            "on-time": horizon,
            "passthrough": None,
        }
        return CaseInputs(
            data=synth_frame(backend, rows=2 * horizon + 12, regime=regime),
            kwargs={
                "entity": "entity",
                "time": "t",
                "target": "y",
                "horizon": horizon,
                "row_semantics": "origin",
                "transform_fn": partial(_feature, lag=lags[mode]),
            },
        )

    control = mode in {"on-time", "passthrough"}
    return Case(
        id=f"lk101-target-availability-{mode}",
        detector="LK101",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )
