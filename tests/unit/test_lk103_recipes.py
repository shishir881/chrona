"""Verify the publication timestamp of every nonmissing recipe feature."""

from __future__ import annotations

from datetime import timedelta
from math import ceil

import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk103 import ALL_CASES

from chrona.backends._common import is_missing
from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("frequency", ["h", "D"])
@pytest.mark.parametrize("panel", ["single", "ten"])
@pytest.mark.parametrize("horizon", [1, 7, 24])
def test_recipe_publication_times(backend: str, frequency: str, panel: str, horizon: int) -> None:
    regime = Regime(horizon, frequency, panel)
    cadence = timedelta(hours=1) if frequency == "h" else timedelta(days=1)
    declared = timedelta(hours=6)
    lag_steps = ceil(declared / cadence)
    for case in ALL_CASES:
        assert case.build_regime is not None
        inputs = case.build_regime(0, backend, regime)
        supplied = inputs.kwargs
        assert supplied["horizon"] == horizon
        assert supplied["availability_lags"] == {"x": "6h"}
        frame = Frame(inputs.data)
        source = dict(
            zip(
                zip(frame.column("entity"), frame.column("t"), strict=True),
                frame.column("x"),
                strict=True,
            )
        )
        output = Frame(supplied["transform_fn"](inputs.data))
        assert output.height() == frame.height()
        assert set(zip(output.column("entity"), output.column("t"), strict=True)) == set(source)
        target = supplied["row_semantics"] == "target"
        if case.kind == "control":
            shift = lag_steps + (horizon if target else 0)
        else:
            shift = lag_steps if target else 0
        checked = 0
        for entity, timestamp, actual in zip(
            output.column("entity"), output.column("t"), output.column("feature"), strict=True
        ):
            source_time = timestamp - shift * cadence
            expected = source.get((entity, source_time))
            if expected is None:
                assert is_missing(actual)
                continue
            assert actual == expected
            prediction_time = timestamp - (horizon * cadence if target else timedelta(0))
            assert (source_time + declared <= prediction_time) is (case.kind == "control")
            checked += 1
        assert checked > 0
