"""Check the exact conditional feature dependencies in the LK101 recipes."""

from __future__ import annotations

from itertools import product

import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk101 import CONDITIONAL_CASES

from chrona.backends._common import is_missing
from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "regime",
    [None, *(Regime(h, f, p) for h, f, p in product((1, 7, 24), ("h", "D"), ("single", "ten")))],
)
def test_conditional_recipe_feature_values(backend: str, regime: Regime | None) -> None:
    for leak, control in zip(CONDITIONAL_CASES[::2], CONDITIONAL_CASES[1::2], strict=True):
        pair = []
        for case in (leak, control):
            assert case.build_regime is not None
            inputs = (
                case.build(0, backend) if regime is None else case.build_regime(0, backend, regime)
            )
            source = Frame(inputs.data)
            output = Frame(inputs.kwargs["transform_fn"](inputs.data))
            pair.append(source)
            assert inputs.kwargs["horizon"] == (1 if regime is None else regime.horizon)
            assert output.height() == source.height()
            source_keys = list(zip(source.column("entity"), source.column("t"), strict=True))
            actual = dict(
                zip(
                    zip(output.column("entity"), output.column("t"), strict=True),
                    output.column("feature"),
                    strict=True,
                )
            )
            assert set(actual) == set(source_keys)
            values = dict(zip(source_keys, source.column("x"), strict=True))
            for entity in set(source.column("entity")):
                keys = sorted(key for key in source_keys if key[0] == entity)
                assert len(keys) == 100
                for index, key in enumerate(keys):
                    if "-late-" in case.id:
                        active = index >= 80
                    elif "-tail-" in case.id:
                        active = index >= 98
                    else:
                        active = index == 41
                        assert values[key] == (1000.0 if active else float(index))
                    position = index + (1 if case.kind == "leak" else -1) if active else index
                    if 0 <= position < len(keys):
                        assert actual[key] == values[keys[position]]
                    else:
                        assert is_missing(actual[key])
        assert all(
            pair[0].column(name) == pair[1].column(name) for name in ("entity", "t", "x", "y")
        )
