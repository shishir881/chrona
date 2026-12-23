"""Check each LK205 recipe's source values and causal/holdout boundaries."""

from __future__ import annotations

from datetime import timedelta
from itertools import pairwise
from statistics import mean
from typing import Any

import pytest
from benchmarks.base import Case, CaseInputs, Regime
from benchmarks.recipes.lk205 import (
    FUTURE_CONTROL,
    FUTURE_LEAK,
    HOLDOUT_CONTROL,
    HOLDOUT_LEAK,
    ROWS,
    SPLIT_ROWS,
)

from chrona.backends._common import is_missing
from chrona.backends.frames import Frame


def _build(case: Case, backend: str, regime: Regime | None) -> CaseInputs:
    if regime is None:
        return case.build(0, backend)
    assert case.build_regime is not None
    return case.build_regime(0, backend, regime)


def _features(inputs: CaseInputs, data: Any) -> dict[tuple[Any, Any], Any]:
    output = Frame(inputs.kwargs["transform_fn"](data))
    keys = list(zip(output.column("entity"), output.column("t"), strict=True))
    assert len(keys) == len(set(keys)) == Frame(data).height()
    return dict(zip(keys, output.column("feature"), strict=True))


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
@pytest.mark.parametrize("holdout", [False, True])
def test_recipe_dependencies(backend: str, regime: Regime | None, holdout: bool) -> None:
    pair = (HOLDOUT_LEAK, HOLDOUT_CONTROL) if holdout else (FUTURE_LEAK, FUTURE_CONTROL)
    leak, control = (_build(case, backend, regime) for case in pair)
    frame = Frame(leak.data)
    other = Frame(control.data)
    n_entities = 10 if regime is not None and regime.panel == "ten" else 2
    horizon = regime.horizon if regime is not None else 1
    cadence = timedelta(days=1) if regime is not None and regime.freq == "D" else timedelta(hours=1)

    assert frame.height() == other.height() == ROWS * n_entities
    assert frame.columns() == other.columns()
    for name in frame.columns():
        assert frame.column(name) == other.column(name)
        assert frame.column_dtype(name) == other.column_dtype(name)
    assert {k: v for k, v in leak.kwargs.items() if k != "transform_fn"} == {
        k: v for k, v in control.kwargs.items() if k != "transform_fn"
    }
    assert leak.kwargs["goal"] == ("new_entities" if holdout else "future_time")
    assert leak.kwargs["horizon"] == horizon

    entities, stamps, values = frame.column("entity"), frame.column("t"), frame.column("x")
    groups = tuple(dict.fromkeys(entities))
    source = dict(zip(zip(entities, stamps, strict=True), values, strict=True))
    assert len(groups) == n_entities
    assert len(source) == frame.height()
    for entity in groups:
        times = [stamp for group, stamp in zip(entities, stamps, strict=True) if group == entity]
        assert len(times) == ROWS
        assert all(b - a == cadence for a, b in pairwise(times))
    split = leak.kwargs["split"]
    expected_rows = SPLIT_ROWS * (n_entities // 2 if holdout else n_entities)
    assert len(split.train) == len(split.test) == expected_rows
    assert set(split.train).isdisjoint(split.test)
    assert min(stamps[i] for i in split.test) - max(stamps[i] for i in split.train) >= (
        horizon * cadence
    )
    train_entities = {entities[i] for i in split.train}
    test_entities = {entities[i] for i in split.test}
    if holdout:
        assert train_entities.isdisjoint(test_entities)
        assert train_entities | test_entities == set(groups)
    else:
        assert train_entities == test_entities == set(groups)

    first_time, last_time = min(stamps), max(stamps)
    for inputs, is_leak in ((leak, True), (control, False)):
        features = _features(inputs, inputs.data)
        assert set(features) == set(source)
        for (entity, stamp), actual in features.items():
            if holdout:
                source_entities = test_entities if is_leak else train_entities
                expected = mean(source[(group, first_time)] for group in source_entities)
            else:
                source_time = stamp + cadence if is_leak else stamp
                if source_time > last_time:
                    assert is_missing(actual)
                    continue
                expected = mean(source[(group, source_time)] for group in groups if group != entity)
            assert actual == pytest.approx(expected)

        # Independently intervene on one source cell and inspect an earlier
        # training output belonging to another entity.
        affected = (groups[0], first_time)
        selected_source = (
            (groups[-1], first_time) if holdout else (groups[-1], first_time + cadence)
        )
        position = next(
            i for i, key in enumerate(zip(entities, stamps, strict=True)) if key == selected_source
        )
        altered = frame.alter_rows([position], ["x"], "flip", 0).to_native()
        modified = _features(inputs, altered)
        assert (modified[affected] != features[affected]) is is_leak

        if holdout:
            # A late held-out test row must have no influence on the snapshot:
            # the leak is an entity-holdout dependency at the same timestamp.
            altered_late = frame.alter_rows([split.test[-1]], ["x"], "flip", 0).to_native()
            assert _features(inputs, altered_late)[affected] == features[affected]
        else:
            # A contemporaneous peer is permitted, while the output's own
            # future cell is excluded from the cross-entity feature.
            own_future = next(
                i
                for i, key in enumerate(zip(entities, stamps, strict=True))
                if key == (groups[0], first_time + cadence)
            )
            own_altered = frame.alter_rows([own_future], ["x"], "flip", 0).to_native()
            assert _features(inputs, own_altered)[affected] == features[affected]
            current_peer = next(
                i
                for i, key in enumerate(zip(entities, stamps, strict=True))
                if key == (groups[-1], first_time)
            )
            current_altered = frame.alter_rows([current_peer], ["x"], "flip", 0).to_native()
            assert (_features(inputs, current_altered)[affected] != features[affected]) is (
                not is_leak
            )
