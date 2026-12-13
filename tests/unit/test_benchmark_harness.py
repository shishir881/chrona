"""Benchmark harness contract: a case runs only its own detector."""

from __future__ import annotations

import numpy as np
from benchmarks.base import Case, CaseInputs
from benchmarks.run import _run_case

from chrona.report import Verdict


def _array_frame() -> np.ndarray:
    return np.column_stack(
        [
            np.arange(6, dtype=float),
            np.arange(6, dtype=float),
            np.arange(6, dtype=float),
        ]
    )


def test_missing_detector_is_undetermined_not_clear() -> None:
    case = Case(
        id="missing-detector",
        detector="LK999",
        kind="leak",
        expected=Verdict.LEAK,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0"},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.UNDETERMINED.value
    assert observation.error is not None
    assert "unknown detector" in observation.error
    assert not observation.deterministic


def test_case_runs_only_the_named_detector() -> None:
    case = Case(
        id="lk000-control",
        detector="LK000",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0"},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.CLEAR.value
    assert observation.error is None
    assert observation.deterministic


def test_explicit_detector_list_overrides_the_case_default() -> None:
    case = Case(
        id="explicit-list",
        detector="LK000",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0", "detectors": ["LK000"]},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.CLEAR.value
