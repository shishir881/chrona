"""Deterministic per-entity cutoff selection for perturbation probes.

LK101 perturbs rows strictly after a cutoff and compares outputs at or before
it. The cutoffs are quantiles of each entity's own sorted time axis (or of the
global axis when no entity is supplied). Selecting by global row position would
mix entities with different time ranges, so this module never does that.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from chrona.backends._common import freeze
from chrona.context import FrameLike

DEFAULT_QUANTILES: Final = (0.3, 0.5, 0.8)


@dataclass(frozen=True, slots=True)
class CutoffSpec:
    """One perturbation boundary and the quantile that produced it."""

    entity: Any
    time: Any
    quantile: float


def select_cutoffs(
    frame: FrameLike,
    *,
    entity: str | None,
    time: str,
    quantiles: Sequence[float] = DEFAULT_QUANTILES,
) -> tuple[CutoffSpec, ...]:
    """Return cutoffs ordered by quantile, then by first-seen entity order.

    Duplicate boundaries are collapsed: a tiny entity can map several quantiles
    to the same timestamp, and repeating that perturbation would only waste the
    budget. The first quantile that produced a boundary is kept. Missing
    timestamps are ignored by the backend selector; entities with no valid
    timestamp are absent from the result.
    """

    specs: list[CutoffSpec] = []
    seen: set[tuple[Any, Any]] = set()
    for quantile in quantiles:
        cutoffs = frame.per_entity_cutoff(entity, time, quantile)
        for entity_value, cutoff in cutoffs.items():
            key = (freeze(entity_value), freeze(cutoff))
            if key in seen:
                continue
            seen.add(key)
            specs.append(CutoffSpec(entity=entity_value, time=cutoff, quantile=quantile))
    return tuple(specs)


__all__ = ["DEFAULT_QUANTILES", "CutoffSpec", "select_cutoffs"]
