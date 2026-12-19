"""LK103 recipes: publication lag on origin and target indexed rows.

The feature x is published six hours after its observation. Origin rows need
that delay alone; target rows need the delay plus the forecast horizon. Within
each pair only the feature shift changes. Daily regimes round the six-hour
publication delay up to one observation step.
"""

from __future__ import annotations

from functools import partial
from math import ceil
from typing import Any, Literal

import narwhals as nw

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.report import Verdict

ROWS = 64
PUBLICATION_HOURS = 6
DEFAULT_HORIZON = 3


def _shift_feature(data: Any, *, steps: int) -> Any:
    frame = nw.from_native(data)
    feature = nw.col("x").shift(steps).over("entity")
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def _build(*, row_semantics: Literal["origin", "target"], control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        horizon = DEFAULT_HORIZON if regime is None else regime.horizon
        step_hours = 24 if regime is not None and regime.freq == "D" else 1
        lag_steps = ceil(PUBLICATION_HOURS / step_hours)
        if row_semantics == "target":
            # The leaking feature accounts for publication delay but omits the
            # difference between prediction origin and target timestamp.
            shift = lag_steps + horizon if control else lag_steps
        else:
            shift = lag_steps if control else 0
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, entities=("A",), regime=regime),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "horizon": horizon,
                "row_semantics": row_semantics,
                "availability_lags": {"x": f"{PUBLICATION_HOURS}h"},
                "transform_fn": partial(_shift_feature, steps=shift),
            },
        )

    suffix = "lagged-control" if control else "short-lag-leak"
    return Case(
        id=f"lk103-{row_semantics}-{suffix}",
        detector="LK103",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )


ORIGIN_LEAK = _build(row_semantics="origin", control=False)
ORIGIN_CONTROL = _build(row_semantics="origin", control=True)
TARGET_LEAK = _build(row_semantics="target", control=False)
TARGET_CONTROL = _build(row_semantics="target", control=True)
ALL_CASES = (ORIGIN_LEAK, ORIGIN_CONTROL, TARGET_LEAK, TARGET_CONTROL)
