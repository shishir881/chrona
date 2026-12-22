"""Verify exact full-row copies and unchanged control rows across the grid."""

from __future__ import annotations

from datetime import timedelta
from itertools import pairwise
from typing import Any

import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk204 import CONTROL, LEAK, ROWS, SPLIT_ROWS

from chrona.backends.frames import Frame


def _rows(frame: Frame) -> list[tuple[Any, ...]]:
    return list(zip(*(frame.column(name) for name in frame.columns()), strict=True))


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
def test_recipe_exact_duplicate(backend: str, regime: Regime | None) -> None:
    if regime is None:
        leak = LEAK.build(0, backend)
        control = CONTROL.build(0, backend)
    else:
        assert LEAK.build_regime is not None and CONTROL.build_regime is not None
        leak = LEAK.build_regime(0, backend, regime)
        control = CONTROL.build_regime(0, backend, regime)
    n_entities = 1 if regime is None else len(regime.entities)
    horizon = 1 if regime is None else regime.horizon
    cadence = timedelta(days=1) if regime is not None and regime.freq == "D" else timedelta(hours=1)
    assert leak.kwargs == control.kwargs
    assert leak.kwargs["goal"] == "future_time"
    assert leak.kwargs["horizon"] == horizon
    split = leak.kwargs["split"]
    assert len(split.train) == len(split.test) == SPLIT_ROWS * n_entities
    assert set(split.train).isdisjoint(split.test)

    original = Frame(control.data)
    copied = Frame(leak.data)
    assert original.height() == copied.height() == ROWS * n_entities
    assert original.columns() == copied.columns()
    for name in original.columns():
        assert original.column_dtype(name) == copied.column_dtype(name)
    if backend == "pandas":
        assert control.data.index.equals(leak.data.index)

    original_rows = _rows(original)
    copied_rows = _rows(copied)
    assert len(set(original_rows)) == len(original_rows)
    assert set(original_rows[i] for i in split.train).isdisjoint(
        original_rows[i] for i in split.test
    )
    duplicates = set(copied_rows[i] for i in split.train) & {copied_rows[i] for i in split.test}
    assert duplicates == {original_rows[split.train[0]]}
    assert copied_rows[split.test[0]] == original_rows[split.train[0]]
    changed = [
        i
        for i, (before, after) in enumerate(zip(original_rows, copied_rows, strict=True))
        if before != after
    ]
    assert changed == [split.test[0]]

    entities = original.column("entity")
    stamps = original.column("t")
    assert len(set(entities)) == n_entities
    for entity in set(entities):
        times = [stamp for group, stamp in zip(entities, stamps, strict=True) if group == entity]
        assert len(times) == ROWS
        assert all(b - a == cadence for a, b in pairwise(times))
    assert min(stamps[i] for i in split.test) - max(stamps[i] for i in split.train) >= (
        horizon * cadence
    )
