"""Check gap witnesses independently of LK202's verdict and inferred cadence."""

from datetime import timedelta
from itertools import product

import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk202 import OBSERVATION_CASES

from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "regime", [None, *(Regime(*r) for r in product((1, 7, 24), ("D", "h"), ("single", "ten")))]
)
def test_observation_gap_witnesses(backend, regime):
    for case in OBSERVATION_CASES:
        inputs = case.build_regime(0, backend, regime) if regime else case.build(0, backend)
        split = inputs.kwargs["split"]
        frame = Frame(inputs.data)
        times, entities = frame.column("t"), frame.column("entity")
        horizon = inputs.kwargs["horizon"]
        assert set(split.train).isdisjoint(split.test)
        for entity in set(entities):
            axis = sorted({t for t, e in zip(times, entities, strict=True) if e == entity})
            end = max(times[i] for i in split.train if entities[i] == entity)
            start = min(times[i] for i in split.test if entities[i] == entity)
            assert axis.index(start) - axis.index(end) == horizon - (case.kind == "leak")
            if horizon > 1:
                unit = timedelta(hours=1) if regime and regime.freq == "h" else timedelta(days=1)
                assert start - end >= horizon * unit
            if "business" in case.id:
                assert all(t.weekday() < 5 for t in axis)
                assert end.weekday() == 4
