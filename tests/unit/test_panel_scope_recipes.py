"""Verify pooled and independent split geometry across the benchmark grid."""

from __future__ import annotations

from datetime import timedelta
from itertools import product

import pytest
from benchmarks.base import Regime
from benchmarks.recipes import lk201, lk202
from benchmarks.recipes._panel_scope import PARTITION_ROWS, ROWS

from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "regime",
    [None, *(Regime(h, f, p) for h, f, p in product((1, 7, 24), ("h", "D"), ("single", "ten")))],
)
def test_panel_scope_recipe_geometry(backend: str, regime: Regime | None) -> None:
    n_entities = 10 if regime is not None and regime.panel == "ten" else 2
    horizon = 3 if regime is None else regime.horizon
    cadence = timedelta(days=1) if regime is not None and regime.freq == "D" else timedelta(hours=1)
    for cases in (lk201.PANEL_CASES, lk202.PANEL_CASES):
        inputs = []
        for case in cases:
            assert case.build_regime is not None
            inputs.append(
                case.build(0, backend) if regime is None else case.build_regime(0, backend, regime)
            )
        pooled, chronological, independent = inputs
        assert pooled.kwargs["split_scope"] == chronological.kwargs["split_scope"] == "global"
        assert independent.kwargs["split_scope"] == "entity"
        assert independent.kwargs["split"] == pooled.kwargs["split"]
        frame = Frame(pooled.data)
        assert frame.height() == ROWS * n_entities
        times = frame.column("t")
        entities = frame.column("entity")
        assert len(set(entities)) == n_entities
        assert len(set(zip(entities, times, strict=True))) == frame.height()
        for item in inputs:
            other = Frame(item.data)
            assert frame.columns() == other.columns()
            assert all(frame.column(name) == other.column(name) for name in frame.columns())
            assert item.kwargs["horizon"] == horizon
            split = item.kwargs["split"]
            assert len(split.train) == len(split.test) == PARTITION_ROWS * n_entities
            assert set(split.train).isdisjoint(split.test)
            for entity in set(entities):
                train = [times[i] for i in split.train if entities[i] == entity]
                test = [times[i] for i in split.test if entities[i] == entity]
                assert len(train) == len(test) == PARTITION_ROWS
                assert min(test) - max(train) == horizon * cadence
        split = pooled.kwargs["split"]
        measured = min(times[i] for i in split.test) - max(times[i] for i in split.train)
        if cases[0].detector == "LK201":
            assert measured < timedelta(0)
        else:
            assert timedelta(0) <= measured < horizon * cadence
        split = chronological.kwargs["split"]
        assert (
            min(times[i] for i in split.test) - max(times[i] for i in split.train)
            == horizon * cadence
        )
