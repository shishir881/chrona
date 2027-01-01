"""Independent one-label witnesses for the origin-row target recipes."""

from itertools import product

import narwhals as nw
import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk101 import TARGET_CASES

from chrona.backends.frames import Frame


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "regime", [None, *(Regime(*r) for r in product((1, 7, 24), ("h", "D"), ("single", "ten")))]
)
def test_label_availability_witness(backend, regime):
    for case in TARGET_CASES:
        inputs = case.build_regime(0, backend, regime) if regime else case.build(0, backend)
        h = inputs.kwargs["horizon"]
        assert h == (regime.horizon if regime else 7)
        assert inputs.kwargs["row_semantics"] == "origin"
        transform = inputs.kwargs["transform_fn"]
        source = Frame(inputs.data)
        baseline = Frame(transform(inputs.data))
        assert baseline.column("y") == source.column("y")
        assert baseline.column("t") == source.column("t")
        times = source.column("t")
        entities = source.column("entity")
        member = entities[-1]
        rows = [i for i, e in enumerate(entities) if e == member]
        origin = h + 4
        # Check both sides of publication, current label and previous label.
        for lag in sorted({0, 1, h - 1, h}):
            changed_row = rows[origin - lag]
            # x is a unique per-row fixture identifier.
            changed = (
                nw.from_native(inputs.data)
                .with_columns(
                    nw.when(nw.col("x") == source.column("x")[changed_row])
                    .then(nw.col("y") + 103)
                    .otherwise(nw.col("y"))
                    .alias("y")
                )
                .to_native()
            )
            output = Frame(transform(changed))
            assert output.column("y") == Frame(changed).column("y")
            a, b = baseline.column("feature"), output.column("feature")
            delta = b[rows[origin]] - a[rows[origin]]
            suffix = case.id.removeprefix("lk101-target-availability-")
            dependent = {
                "alias": 0,
                "short-lag": min(1, h - 1),
                "just-early": h - 1,
                "on-time": h,
                "passthrough": None,
            }[suffix]
            assert delta == (103 if lag == dependent else 0)
            if delta:
                assert (origin - lag + h > origin) == (case.kind == "leak")
            # The same timestamp in other entities must be unaffected.
            for i, e in enumerate(entities):
                if e != member and times[i] == times[rows[origin]]:
                    assert a[i] == b[i]
