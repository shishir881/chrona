"""LK201 recipes: pair 7 from the playbook, split order.

Both cases use the same frame and the same 12/12 split sizes. Only the split
membership changes: the leak interleaves train and test rows, so test rows are
earlier than the latest train row; the control is chronological.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
HALF = ROWS // 2


def _build(*, shuffled: bool) -> Case:
    def build(seed: int, backend: str) -> CaseInputs:
        del seed
        if shuffled:
            train = tuple(range(0, ROWS, 2))
            test = tuple(range(1, ROWS, 2))
        else:
            train = tuple(range(0, HALF))
            test = tuple(range(HALF, ROWS))
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, entities=("A",)),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "split": SplitIndices.from_positions(train, test),
            },
        )

    return Case(
        id="lk201-shuffled-split-leak" if shuffled else "lk201-chronological-control",
        detector="LK201",
        kind="leak" if shuffled else "control",
        expected=Verdict.LEAK if shuffled else Verdict.CLEAR,
        build=build,
    )


LEAK = _build(shuffled=True)
CONTROL = _build(shuffled=False)
ALL_CASES = (LEAK, CONTROL)
