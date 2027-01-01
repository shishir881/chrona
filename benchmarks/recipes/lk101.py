"""LK101 recipes: playbook pairs 1-3, look-ahead in feature code.

Each pair runs the same input frame. The leak's feature reads rows after its
timestamps; the control computes the same kind of feature from the current and
past rows only.

- pair 1: ``shift(-1)`` lead vs ``shift(1)`` lag;
- pair 2: centered rolling mean vs trailing rolling mean;
- pair 3: whole-series mean vs causal expanding mean.
- conditional pairs: future leads vs causal lags active late in a series,
  at its final usable origin, or at an isolated large observation.
"""

from __future__ import annotations

from functools import partial
from typing import Any

import narwhals as nw

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from benchmarks.recipes._target_availability import target_availability_case
from chrona.report import Verdict

ROWS = 24
CONDITIONAL_ROWS = 100


def _select_feature(data: Any, feature: nw.Expr) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def lead_shift(data: Any) -> Any:
    """Leak: row t reads x from row t+1."""

    return _select_feature(data, nw.col("x").shift(-1).over("entity"))


def lag_shift(data: Any) -> Any:
    """Control: row t reads x from row t-1 only."""

    return _select_feature(data, nw.col("x").shift(1).over("entity"))


def _rolling(data: Any, *, center: bool) -> Any:
    # Grouped rolling requires contiguous, time-ordered entities on both
    # backends. Keep keys attached to their corresponding feature rows.
    frame = nw.from_native(data).sort(["entity", "t"])
    feature = nw.col("x").rolling_mean(window_size=5, min_samples=1, center=center).over("entity")
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def centered_rolling(data: Any) -> Any:
    """Leak: a centered window reads future x values."""

    return _rolling(data, center=True)


def trailing_rolling(data: Any) -> Any:
    """Control: a trailing window reads current and past x only."""

    return _rolling(data, center=False)


def global_mean(data: Any) -> Any:
    """Leak: the mean is computed over the whole series, including the future."""

    x = nw.col("x")
    return _select_feature(data, x - x.mean().over("entity"))


def causal_mean(data: Any) -> Any:
    """Control: the expanding mean uses only current and earlier rows."""

    x = nw.col("x")
    return _select_feature(data, x - (x.cum_sum() / x.cum_count()).over("entity"))


def _conditional_feature(data: Any, *, start: int | None, leak: bool) -> Any:
    """Use a lead or lag only at the selected prediction origins."""

    frame = nw.from_native(data).sort(["entity", "t"])
    x = nw.col("x")
    active = x > 500 if start is None else nw.col("t").cum_count().over("entity") > start
    shifted = x.shift(-1 if leak else 1).over("entity")
    feature = nw.when(active).then(shifted).otherwise(x)
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def _build(
    *, case_id: str, leak: bool, transform_fn: Any, rows: int = ROWS, rare_event: bool = False
) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        data = synth_frame(backend, rows=rows, entities=("A",), regime=regime)
        if rare_event:
            x = (nw.col("t").cum_count().over("entity") - 1).cast(nw.Float64)
            data = (
                nw.from_native(data)
                .with_columns(nw.when(x == 41).then(nw.lit(1000.0)).otherwise(x).alias("x"))
                .to_native()
            )
        return CaseInputs(
            data=data,
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "transform_fn": transform_fn,
                "horizon": 1 if regime is None else regime.horizon,
            },
        )

    return Case(
        id=case_id,
        detector="LK101",
        kind="leak" if leak else "control",
        expected=Verdict.LEAK if leak else Verdict.CLEAR,
        build=build,
        build_regime=build,
    )


SHIFT_LEAK = _build(
    case_id="lk101-shift-neg1-leak",
    leak=True,
    transform_fn=lead_shift,
)
SHIFT_CONTROL = _build(
    case_id="lk101-shift-pos1-control",
    leak=False,
    transform_fn=lag_shift,
)
ROLLING_LEAK = _build(
    case_id="lk101-centered-rolling-leak",
    leak=True,
    transform_fn=centered_rolling,
)
ROLLING_CONTROL = _build(
    case_id="lk101-trailing-rolling-control",
    leak=False,
    transform_fn=trailing_rolling,
)
GLOBAL_MEAN_LEAK = _build(
    case_id="lk101-global-mean-leak",
    leak=True,
    transform_fn=global_mean,
)
GLOBAL_MEAN_CONTROL = _build(
    case_id="lk101-causal-mean-control",
    leak=False,
    transform_fn=causal_mean,
)


def _conditional_pair(*, name: str, start: int | None) -> tuple[Case, Case]:
    return (
        _build(
            case_id=f"lk101-conditional-{name}-leak",
            leak=True,
            transform_fn=partial(_conditional_feature, start=start, leak=True),
            rows=CONDITIONAL_ROWS,
            rare_event=start is None,
        ),
        _build(
            case_id=f"lk101-conditional-{name}-control",
            leak=False,
            transform_fn=partial(_conditional_feature, start=start, leak=False),
            rows=CONDITIONAL_ROWS,
            rare_event=start is None,
        ),
    )


CONDITIONAL_CASES = (
    *_conditional_pair(name="late", start=80),
    *_conditional_pair(name="tail", start=98),
    *_conditional_pair(name="rare", start=None),
)
TARGET_CASES = (
    target_availability_case("alias"),
    target_availability_case("short-lag"),
    target_availability_case("just-early"),
    target_availability_case("on-time"),
    target_availability_case("passthrough"),
)
ALL_CASES = (
    SHIFT_LEAK,
    SHIFT_CONTROL,
    ROLLING_LEAK,
    ROLLING_CONTROL,
    GLOBAL_MEAN_LEAK,
    GLOBAL_MEAN_CONTROL,
    *CONDITIONAL_CASES,
    *TARGET_CASES,
)
