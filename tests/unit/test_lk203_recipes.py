"""Verify entity overlap and split isolation across the benchmark grid."""

from __future__ import annotations

from datetime import timedelta
from itertools import pairwise

import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk203 import CONTROL, LEAK, ROWS, SPLIT_ROWS

from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "regime",
    [None]
    + [
        Regime(horizon, frequency, panel)
        for horizon in (1, 7, 24)
        for frequency in ("h", "D")
        for panel in ("single", "ten")
    ],
)
def test_recipe_entity_holdout(backend: str, regime: Regime | None) -> None:
    if regime is None:
        leak = LEAK.build(0, backend)
        control = CONTROL.build(0, backend)
    else:
        assert LEAK.build_regime is not None and CONTROL.build_regime is not None
        leak = LEAK.build_regime(0, backend, regime)
        control = CONTROL.build_regime(0, backend, regime)
    n_entities = 10 if regime is not None and regime.panel == "ten" else 2
    horizon = regime.horizon if regime is not None else 1
    cadence = timedelta(days=1) if regime is not None and regime.freq == "D" else timedelta(hours=1)

    frame = Frame(leak.data)
    other = Frame(control.data)
    assert frame.height() == other.height() == ROWS * n_entities
    assert frame.columns() == other.columns()
    for name in frame.columns():
        assert frame.column(name) == other.column(name)

    kwargs = {name: value for name, value in leak.kwargs.items() if name != "split"}
    assert kwargs == {name: value for name, value in control.kwargs.items() if name != "split"}
    assert kwargs["goal"] == "new_entities"
    assert kwargs["horizon"] == horizon
    leak_split = leak.kwargs["split"]
    control_split = control.kwargs["split"]
    assert leak_split.train == control_split.train
    entities = frame.column("entity")
    times = frame.column("t")
    assert len(set(entities)) == n_entities
    assert len(set(zip(entities, times, strict=True))) == frame.height()
    for entity in set(entities):
        stamps = [stamp for value, stamp in zip(entities, times, strict=True) if value == entity]
        assert len(stamps) == ROWS
        assert all(b - a == cadence for a, b in pairwise(stamps))
    train_entities = {entities[i] for i in leak_split.train}
    assert len(train_entities) == n_entities // 2
    for split in (leak_split, control_split):
        assert len(split.train) == len(split.test) == SPLIT_ROWS * n_entities // 2
        assert set(split.train).isdisjoint(split.test)
        assert all(0 <= i < frame.height() for i in (*split.train, *split.test))
        assert min(times[i] for i in split.test) - max(times[i] for i in split.train) >= (
            horizon * cadence
        )
    assert {entities[i] for i in leak_split.test} == train_entities
    assert {entities[i] for i in control_split.test} == set(entities) - train_entities
    assert [times[i] for i in leak_split.test] == [times[i] for i in control_split.test]
