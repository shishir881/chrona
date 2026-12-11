"""Stage 0 fake recipes: one leak and one honest control, differing only in the
``leak_marker`` column."""

from __future__ import annotations

from benchmarks.base import Case, CaseInputs, synth_frame
from chrona.report import Verdict


def _build(leak_marker: bool) -> Case:
    def build(seed: int, backend: str) -> CaseInputs:
        del seed
        return CaseInputs(
            data=synth_frame(backend, leak_marker=leak_marker),
            kwargs={"target": "y", "time": "t", "entity": "entity"},
        )

    return Case(
        id="lk000-marker-leak" if leak_marker else "lk000-marker-control",
        detector="LK000",
        kind="leak" if leak_marker else "control",
        expected=Verdict.LEAK if leak_marker else Verdict.CLEAR,
        build=build,
    )


LEAK = _build(True)
CONTROL = _build(False)
ALL_CASES = (LEAK, CONTROL)
