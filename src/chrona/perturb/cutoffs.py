"""Deterministic per-entity cutoff selection for perturbation probes.

LK101 perturbs rows strictly after a cutoff and compares outputs at or before
it. The cutoffs are quantiles of each entity's own sorted time axis (or of the
global axis when no entity is supplied). Selecting by global row position would
mix entities with different time ranges, so this module never does that.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Any, Final

import numpy as np

from chrona.backends._common import freeze, is_missing
from chrona.backends.frames import Frame
from chrona.context import FrameLike

DEFAULT_QUANTILES: Final = (0.3, 0.5, 0.8)


@dataclass(frozen=True, slots=True)
class CutoffSpec:
    """One perturbation boundary and the quantile that produced it."""

    entity: Any
    time: Any
    quantile: float


@dataclass(frozen=True, slots=True)
class LookaheadCutoffPlan:
    base: tuple[CutoffSpec, ...]
    supplemental: tuple[CutoffSpec, ...]
    eligible_boundaries: int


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


def _numeric_columns(frame: FrameLike, columns: Sequence[str]) -> list[np.ndarray[Any, Any]]:
    schema = frame.schema()
    result = []
    for name in columns:
        if schema[name] != "numeric":
            continue
        try:
            values = np.asarray(
                [np.nan if is_missing(value) else value for value in frame.column(name)],
                dtype=np.float64,
            )
        except (TypeError, ValueError, OverflowError):
            continue
        result.append(values)
    return result


def _departure_scores(values: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    scores = np.zeros(len(values), dtype=np.float64)
    finite = np.isfinite(values)
    if not finite.any():
        return scores
    present = values[finite]
    magnitude = np.max(np.abs(present))
    if magnitude == 0:
        return scores
    normalized = present / magnitude
    deviations = np.abs(normalized - np.median(normalized))
    scale = np.median(deviations) or np.std(normalized)
    if scale > 0:
        scores[finite] = deviations / max(scale, np.finfo(np.float64).eps)
    return scores


def _numeric_departures(
    columns: Sequence[np.ndarray[Any, Any]], rows: list[int]
) -> np.ndarray[Any, Any]:
    """Rank unusual values and incoming changes within each ordered entity."""

    scores = np.zeros(len(rows), dtype=np.float64)
    for column in columns:
        values = column[rows]
        with np.errstate(over="ignore", invalid="ignore"):
            changes = np.diff(values, prepend=np.nan)
        scores = np.maximum(scores, _departure_scores(values))
        scores = np.maximum(scores, _departure_scores(changes))
    return scores


def plan_lookahead_cutoffs(
    frame: FrameLike,
    *,
    entity: str | None,
    time: str,
    columns: Sequence[str],
    seed: int,
    time_budget_s: float,
) -> LookaheadCutoffPlan:
    """Keep the original probes and fill a bounded set of coverage gaps for LK101."""

    base = select_cutoffs(frame, entity=entity, time=time)
    if not base:
        return LookaheadCutoffPlan((), (), 0)
    times = frame.time_values(time) if isinstance(frame, Frame) else frame.column(time)
    entities = frame.column(entity) if entity is not None else [None] * len(times)
    groups: dict[Any, tuple[Any, list[int]]] = {}
    for index, (label, stamp) in enumerate(zip(entities, times, strict=True)):
        if not is_missing(stamp):
            groups.setdefault(freeze(label), (label, []))[1].append(index)

    limit = (
        6
        if frame.height() * len(frame.columns()) <= 50_000
        and len(groups) <= 2
        and time_budget_s >= 30
        else 3
    )
    numeric = _numeric_columns(frame, columns)
    seen = {(freeze(spec.entity), freeze(spec.time)) for spec in base}
    rng = random.Random(seed)
    extra: list[CutoffSpec] = []
    eligible = 0
    for key, (label, positions) in groups.items():
        positions.sort(key=lambda index: times[index])
        rows = list({freeze(times[index]): index for index in positions}.values())
        usable = len(rows) - 1
        eligible += usable
        if not usable:
            continue
        chosen = dict.fromkeys(i for i in range(usable) if (key, freeze(times[rows[i]])) in seen)
        initial_count = len(chosen)
        chosen[usable - 1] = None
        if len(chosen) < usable:
            scores = _numeric_departures(numeric, rows)[:usable]
            scores[list(chosen)] = -1
            peak = int(np.argmax(scores))
            if scores[peak] > 0:
                chosen[peak] = None

        while len(chosen) < usable and len(chosen) - initial_count < limit:
            edges = [-1, *sorted(chosen), usable]
            left, right = max(pairwise(edges), key=lambda pair: pair[1] - pair[0])
            margin = (right - left - 1) // 3
            chosen[rng.randint(left + 1 + margin, right - 1 - margin)] = None

        extra.extend(
            CutoffSpec(label, times[rows[position]], position / usable)
            for position in list(chosen)[initial_count:]
        )

    return LookaheadCutoffPlan(base, tuple(extra), eligible)


__all__ = [
    "DEFAULT_QUANTILES",
    "CutoffSpec",
    "LookaheadCutoffPlan",
    "plan_lookahead_cutoffs",
    "select_cutoffs",
]
