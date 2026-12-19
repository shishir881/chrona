"""LK102 recipes: fit order of stateful scalers and imputers.

Both cases use the same frame, chronological split and numeric feature x.
Only the rows used to fit the supplied pipeline differ.
"""

from __future__ import annotations

import narwhals as nw
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
TRAIN = tuple(range(12))
TEST = tuple(range(12, ROWS))


def _build(*, control: bool, imputer: bool = False) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        data = synth_frame(backend, rows=ROWS, entities=("A",), regime=regime)
        entities = 1 if regime is None else len(regime.entities)
        train = tuple(range(len(TRAIN) * entities))
        test = tuple(range(len(train), ROWS * entities))
        if imputer:
            frame = nw.from_native(data)
            data = frame.with_columns(
                nw.when(nw.col("x") % 5 == 0).then(nw.lit(None)).otherwise(nw.col("x")).alias("x")
            ).to_native()
            pipeline = Pipeline([("imputer", SimpleImputer(strategy="mean"))])
        else:
            pipeline = Pipeline([("scaler", StandardScaler())])
        features = np.asarray(data["x"], dtype=float).reshape(-1, 1)
        pipeline.fit(features[list(train)] if control else features)
        return CaseInputs(
            data=data,
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "split": SplitIndices.from_positions(train, test),
                "pipeline": pipeline,
                "horizon": 1 if regime is None else regime.horizon,
            },
        )

    suffix = "train-only-control" if control else "all-data-fit-leak"
    prefix = "lk102-imputer" if imputer else "lk102"
    return Case(
        id=f"{prefix}-{suffix}",
        detector="LK102",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
IMPUTER_LEAK = _build(control=False, imputer=True)
IMPUTER_CONTROL = _build(control=True, imputer=True)
ALL_CASES = (LEAK, CONTROL, IMPUTER_LEAK, IMPUTER_CONTROL)
