"""Perturbation engine (Stage 1).

The isolation runner, cutoff selection, alteration trials, output comparison,
and budget-aware depth search are available for LK101.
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
from chrona.perturb.depth import DepthProbeError, DepthResult, measure_depth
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
    "DepthProbeError",
    "DepthResult",
    "RunResult",
    "alter_at_cutoffs",
    "compare_outputs",
    "measure_depth",
    "run_deterministic",
    "run_once",
    "select_cutoffs",
]
