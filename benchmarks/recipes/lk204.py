"""LK204 recipes: exact full-row copies across the train/test split.

The control uses chronological, embargoed train and test rows. The leak
replaces one test row with an exact copy of a training row, including the
timestamp, entity, target and feature values. Both use identical split
positions, frame sizes and schema.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from chrona.backends.frames import Frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 64
SPLIT_ROWS = 16


def _build(*, control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        if regime is None:
            regime = Regime(1, "h", "single")
        n_entities = len(regime.entities)
        train = tuple(range(SPLIT_ROWS * n_entities))
        test = tuple(range((ROWS - SPLIT_ROWS) * n_entities, ROWS * n_entities))
        data = synth_frame(backend, rows=ROWS, regime=regime)
        if not control:
            # Reuse the original row values without changing backend dtypes.
            positions = list(range(ROWS * n_entities))
            positions[test[0]] = train[0]
            data = Frame(data).take(positions).to_native()
            if backend == "pandas":
                data = data.reset_index(drop=True)
        return CaseInputs(
            data=data,
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "goal": "future_time",
                "horizon": regime.horizon,
                "split": SplitIndices.from_positions(train, test),
            },
        )

    return Case(
        id="lk204-unique-rows-control" if control else "lk204-exact-duplicate-leak",
        detector="LK204",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
        build_regime=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
ALL_CASES = (LEAK, CONTROL)
