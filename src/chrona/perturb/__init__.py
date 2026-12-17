"""Perturbation engine (Stage 1).

The isolation runner, cutoff selection, alteration trials, and output
comparison are available. Depth search lands with LK101 later in Stage 1.
"""

from __future__ import annotations

from chrona.perturb.alter import (
    DEFAULT_MODES,
    AlterationTrial,
    AlterMode,
    alter_at_cutoffs,
)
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
    "DEFAULT_MODES",
    "DEFAULT_QUANTILES",
    "DEFAULT_RTOL",
    "AlterMode",
    "AlterationTrial",
    "ComparisonResult",
    "CutoffSpec",
    "RunResult",
    "alter_at_cutoffs",
    "compare_outputs",
    "run_deterministic",
    "run_once",
    "select_cutoffs",
]
