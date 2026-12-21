"""LK203 recipes: entity overlap under the unseen-entity prediction goal.

Both cases train on the first half of the entities at early timestamps.
The test split uses later timestamps with the same size and temporal gap.
The leaking split reuses the training entities; the control holds out the
other half entirely. A two-entity panel is the smallest possible holdout
and represents the single-series regime for this detector.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 64
SPLIT_ROWS = 16


def _build(*, control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        if regime is None:
            regime = Regime(1, "h", "pair")
        elif regime.panel == "single":
            regime = Regime(regime.horizon, regime.freq, "pair")
        n_entities = len(regime.entities)
        half = n_entities // 2
        train = tuple(
            row * n_entities + entity for row in range(SPLIT_ROWS) for entity in range(half)
        )
        test_entities = range(half, n_entities) if control else range(half)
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
                "goal": "new_entities",
                "horizon": regime.horizon,
                "split": SplitIndices.from_positions(train, test),
            },
        )

    return Case(
        id="lk203-entity-holdout-control" if control else "lk203-entity-overlap-leak",
        detector="LK203",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
ALL_CASES = (LEAK, CONTROL)
