"""Perturbation engine (Stage 1).

Stage 0 ships only the isolation runner. Alteration, cutoff selection,
comparison, and depth search land with LK101 in Stage 1.
"""

from __future__ import annotations

from chrona.perturb.runner import RunResult, run_deterministic, run_once

__all__ = ["RunResult", "run_deterministic", "run_once"]
