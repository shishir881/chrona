"""LK202 recipes: pair 8 from the playbook, train/test gap.

Both cases use the same 24 hourly rows for one entity and horizon 3 hours.
Only the first test time changes:

- leak:    last train 11:00, first test 12:00 -> measured gap 1h < 3h;
- control: last train 11:00, first test 14:00 -> measured gap 3h == 3h.

LK101 has not run in Stage 1 yet, so the required gap is ``horizon + 0``. The
depth-3 integration case arrives in micro-step 16.
"""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, Regime, synth_frame
from benchmarks.recipes._observation_gap import observation_gap_case
from benchmarks.recipes._panel_scope import panel_scope_case
from chrona.context import SplitIndices
from chrona.report import Verdict

ROWS = 24
HORIZON = 3
TRAIN = tuple(range(0, 12))  # 00:00 .. 11:00
LEAK_TEST = tuple(range(12, 24))  # starts 12:00, gap 1h
CONTROL_TEST = tuple(range(14, 24))  # starts 14:00, gap 3h


def _build(*, control: bool) -> Case:
    def build(seed: int, backend: str, regime: Regime | None = None) -> CaseInputs:
        del seed
        if regime is not None:
            n_entities = len(regime.entities)
            horizon = regime.horizon
            # A one-step horizon needs equal boundary timestamps to create a
            # too-short gap. Both cases retain the duplicate in the input.
            duplicate = horizon == 1
            rows = 48
            start_test = (13 if duplicate else 11 + horizon) if control else 12
            data = synth_frame(backend, rows=rows, regime=regime, duplicate_boundary=duplicate)
            return CaseInputs(
                data=data,
                kwargs={
                    "target": "y",
                    "time": "t",
                    "entity": "entity",
                    "horizon": horizon,
                    "split": SplitIndices.from_positions(
                        range(12 * n_entities),
                        range(start_test * n_entities, rows * n_entities),
                    ),
                },
            )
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
        build_regime=build,
    )


LEAK = _build(control=False)
CONTROL = _build(control=True)
PANEL_CASES = (
    panel_scope_case("LK202", "pooled-leak"),
    panel_scope_case("LK202", "pooled-control"),
    panel_scope_case("LK202", "independent-control"),
)
OBSERVATION_CASES = (
    observation_gap_case("business", control=False),
    observation_gap_case("business", control=True),
    observation_gap_case("irregular", control=False),
    observation_gap_case("irregular", control=True),
)
ALL_CASES = (LEAK, CONTROL, *PANEL_CASES, *OBSERVATION_CASES)
