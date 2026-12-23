"""LK205 recipes for future-time cross-entity and unseen-entity holdout leakage.

Future-time features aggregate other entities at the next timestamp (leak)
or the current timestamp (control). Holdout features use a first-timestamp
snapshot of held-out entities (leak) or training entities (control). Both
holdout transforms are time-causal, isolating the entity-holdout violation.
"""

from __future__ import annotations

from functools import partial
from typing import Any

import narwhals as nw

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 64
SPLIT_ROWS = 16


def _peer_mean(data: Any, *, future: bool) -> Any:
    frame = nw.from_native(data).select("entity", "t", "x").sort(["entity", "t"])
    source = nw.col("x").shift(-1).over("entity") if future else nw.col("x")
    peers = frame.select("t", nw.col("entity").alias("source_entity"), source.alias("peer_x"))
    return (
        frame.select("entity", "t")
        .join(peers, on="t", how="inner")
        .filter(nw.col("entity") != nw.col("source_entity"))
        .group_by("entity", "t")
        .agg(nw.col("peer_x").mean().alias("feature"))
        .sort(["entity", "t"])
        .to_native()
    )


def _snapshot_mean(data: Any, *, source_entities: tuple[str, ...]) -> Any:
    frame = nw.from_native(data)
    first_time = frame.get_column("t").min()
    snapshot = frame.filter(
        (nw.col("t") == first_time) & nw.col("entity").is_in(list(source_entities))
    )
    mean = snapshot.get_column("x").mean()
    return frame.select("entity", "t", nw.lit(mean).alias("feature")).to_native()


def _build(*, holdout: bool, control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        if regime is None:
            regime = Regime(1, "h", "pair")
        elif regime.panel == "single":
            regime = Regime(regime.horizon, regime.freq, "pair")
        entities = regime.entities
        n_entities = len(entities)
        half = n_entities // 2
        if holdout:
            train_entities = range(half)
            test_entities = range(half, n_entities)
            sources = entities[:half] if control else entities[half:]
            transform_fn = partial(_snapshot_mean, source_entities=sources)
        else:
            train_entities = test_entities = range(n_entities)
            transform_fn = partial(_peer_mean, future=not control)
        train = tuple(
            row * n_entities + entity for row in range(SPLIT_ROWS) for entity in train_entities
        )
        test = tuple(
            row * n_entities + entity
            for row in range(ROWS - SPLIT_ROWS, ROWS)
            for entity in test_entities
        )
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, regime=regime),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "goal": "new_entities" if holdout else "future_time",
                "horizon": regime.horizon,
                "split": SplitIndices.from_positions(train, test),
                "transform_fn": transform_fn,
            },
        )

    mode = "holdout" if holdout else "future-time"
    suffix = "control" if control else "leak"
    return Case(
        id=f"lk205-{mode}-{suffix}",
        detector="LK205",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )


FUTURE_LEAK = _build(holdout=False, control=False)
FUTURE_CONTROL = _build(holdout=False, control=True)
HOLDOUT_LEAK = _build(holdout=True, control=False)
HOLDOUT_CONTROL = _build(holdout=True, control=True)
ALL_CASES = (FUTURE_LEAK, FUTURE_CONTROL, HOLDOUT_LEAK, HOLDOUT_CONTROL)
