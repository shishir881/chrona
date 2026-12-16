"""LK202 recipes: pair 8 from the playbook, train/test gap.

Both cases use the same 24 hourly rows for one entity and horizon 3 hours.
Only the first test time changes:

- leak:    last train 11:00, first test 12:00 -> measured gap 1h < 3h;
- control: last train 11:00, first test 14:00 -> measured gap 3h == 3h.

LK101 has not run in Stage 1 yet, so the required gap is ``horizon + 0``. The
depth-3 integration case arrives in micro-step 16.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, synth_frame
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
HORIZON = 3
TRAIN = tuple(range(0, 12))  # 00:00 .. 11:00
LEAK_TEST = tuple(range(12, 24))  # starts 12:00, gap 1h
CONTROL_TEST = tuple(range(14, 24))  # starts 14:00, gap 3h


def _build(*, control: bool) -> Case:
    def build(seed: int, backend: str) -> CaseInputs:
        del seed
        return CaseInputs(
            data=synth_frame(backend, rows=ROWS, entities=("A",)),
            kwargs={
                "target": "y",
                "time": "t",
                "entity": "entity",
                "horizon": HORIZON,
                "split": SplitIndices.from_positions(
                    TRAIN,
                    CONTROL_TEST if control else LEAK_TEST,
                ),
            },
        )

    id_suffix = "gap-h-control" if control else "no-gap-leak"
    return Case(
        id=f"lk202-{id_suffix}",
        detector="LK202",
        kind="control" if control else "leak",
        expected=Verdict.CLEAR if control else Verdict.LEAK,
        build=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
ALL_CASES = (LEAK, CONTROL)
