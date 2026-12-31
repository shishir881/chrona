"""LK201 recipes: pair 7 from the playbook, split order.

Both cases use the same frame and the same 12/12 split sizes. Only the split
membership changes: the leak interleaves train and test rows, so test rows are
earlier than the latest train row; the control is chronological.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from benchmarks.recipes._panel_scope import panel_scope_case
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
HALF = ROWS // 2


def _build(*, shuffled: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        n_entities = 1 if regime is None else len(regime.entities)
        if shuffled:
            train = tuple(i for i in range(ROWS * n_entities) if (i // n_entities) % 2 == 0)
            test = tuple(i for i in range(ROWS * n_entities) if (i // n_entities) % 2 == 1)
        else:
            train = tuple(range(0, HALF * n_entities))
            test = tuple(range(HALF * n_entities, ROWS * n_entities))
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, entities=("A",), regime=regime),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "split": SplitIndices.from_positions(train, test),
                "horizon": 1 if regime is None else regime.horizon,
            },
        )

    return Case(
        id="lk201-shuffled-split-leak" if shuffled else "lk201-chronological-control",
        detector="LK201",
        kind="leak" if shuffled else "control",
        expected=Verdict.LEAK if shuffled else Verdict.CLEAR,
        build=build,
        build_regime=build,
    )


LEAK = _build(shuffled=True)
CONTROL = _build(shuffled=False)
PANEL_CASES = (
    panel_scope_case("LK201", "pooled-leak"),
    panel_scope_case("LK201", "pooled-control"),
    panel_scope_case("LK201", "independent-control"),
)
ALL_CASES = (LEAK, CONTROL, *PANEL_CASES)
