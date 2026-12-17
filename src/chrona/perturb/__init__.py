"""Perturbation engine (Stage 1).

The isolation runner, cutoff selection, and output comparison are available.
Alteration and depth search land with LK101 later in Stage 1.
"""

from __future__ import annotations

from chrona.perturb.compare import (
    DEFAULT_ATOL,
    DEFAULT_RTOL,
    ComparisonResult,
    compare_outputs,
)
from chrona.perturb.cutoffs import DEFAULT_QUANTILES, CutoffSpec, select_cutoffs
from chrona.perturb.runner import RunResult, run_deterministic, run_once

__all__ = [
    "DEFAULT_ATOL",
    "DEFAULT_QUANTILES",
    "DEFAULT_RTOL",
    "ComparisonResult",
    "CutoffSpec",
    "RunResult",
    "compare_outputs",
    "run_deterministic",
    "run_once",
    "select_cutoffs",
]
