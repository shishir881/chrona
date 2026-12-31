"""Staggered panel splits with declared pooled or independent training."""

from __future__ import annotations

from typing import Literal

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 80
PARTITION_ROWS = 8
Mode = Literal["pooled-leak", "pooled-control", "independent-control"]


def panel_scope_case(detector: str, mode: Mode) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        if regime is None:
            regime = Regime(3, "h", "pair")
        elif regime.panel == "single":
            regime = Regime(regime.horizon, regime.freq, "pair")
        n_entities = len(regime.entities)
        horizon = regime.horizon
        # LK201's pooled split overlaps in time. LK202's pooled split has
        # a positive but too-short gap for h>1 (a tie for h=1).
        late_offset = 32 if detector == "LK201" else max(1, horizon - 1)
        train: list[int] = []
        test: list[int] = []
        for entity in range(n_entities):
            offset = late_offset if mode != "pooled-control" and entity >= n_entities // 2 else 0
            first_test = offset + PARTITION_ROWS - 1 + horizon
            train.extend(
                row * n_entities + entity for row in range(offset, offset + PARTITION_ROWS)
            )
            test.extend(
                row * n_entities + entity for row in range(first_test, first_test + PARTITION_ROWS)
            )
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, regime=regime),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "horizon": horizon,
                "split": SplitIndices.from_positions(sorted(train), sorted(test)),
                "split_scope": "entity" if mode == "independent-control" else "global",
            },
        )

    leak = mode == "pooled-leak"
    return Case(
        id=f"{detector.lower()}-panel-{mode}",
        detector=detector,
        kind="leak" if leak else "control",
        expected=Verdict.LEAK if leak else Verdict.CLEAR,
        build=build,
        build_regime=build,
    )
