"""LK102 recipes: fit order of a stateful scaler.

Both cases use the same frame, chronological split and numeric feature x.
Only the rows used to fit the supplied pipeline differ.
"""

from __future__ import annotations

import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from benchmarks.base import Case, CaseInputs, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
TRAIN = tuple(range(12))
TEST = tuple(range(12, ROWS))


def _build(*, control: bool) -> Case:
    def build(seed: int, backend: str) -> CaseInputs:
        del seed
        data = synth_frame(backend, rows=ROWS, entities=("A",))
        features = np.asarray(data["x"], dtype=float).reshape(-1, 1)
        pipeline = Pipeline([("scaler", StandardScaler())])
        pipeline.fit(features[list(TRAIN)] if control else features)
        return CaseInputs(
            data=data,
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "split": SplitIndices.from_positions(TRAIN, TEST),
                "pipeline": pipeline,
            },
        )

    return Case(
        id="lk102-train-only-control" if control else "lk102-all-data-fit-leak",
        detector="LK102",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
ALL_CASES = (LEAK, CONTROL)
