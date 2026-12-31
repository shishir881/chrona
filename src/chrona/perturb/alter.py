"""Deterministic alteration trials for perturbation probes.

Each cutoff/mode pair produces an altered copy of the frame while the original
stays untouched. Trials are ordered by cutoff, then by the playbook mode order
(``noise``, ``flip``, ``missing``), and each gets a deterministic seed derived
from the caller's base seed and its trial index.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal, cast

from chrona.backends._common import TemporalPoint, freeze, is_missing
from chrona.backends.frames import Frame
from chrona.context import FrameLike
from chrona.perturb.cutoffs import CutoffSpec

AlterMode = Literal["noise", "flip", "missing"]
DEFAULT_MODES: Final[tuple[AlterMode, ...]] = ("noise", "flip", "missing")
_VALID_MODES: Final = frozenset(DEFAULT_MODES)


@dataclass(frozen=True, slots=True)
class AlterationTrial:
    """One altered copy of the frame plus the metadata that produced it."""

    frame: FrameLike
    cutoff: Any
    entity: Any
    quantile: float
    mode: AlterMode
    seed: int
    changed_columns: tuple[str, ...] = ()
    future_rows: int = 0


def _ordered_modes(modes: Sequence[AlterMode]) -> tuple[AlterMode, ...]:
    selected: set[AlterMode] = set()
    for mode in modes:
        if mode not in _VALID_MODES:
            raise ValueError(f"unknown alteration mode: {mode}")
        selected.add(mode)
    return tuple(mode for mode in DEFAULT_MODES if mode in selected)


def alter_at_cutoffs(
    frame: FrameLike,
    cutoffs: Sequence[CutoffSpec],
    *,
    time: str,
    entity: str | None,
    columns: Sequence[str],
    modes: Sequence[AlterMode] = DEFAULT_MODES,
    seed: int = 0,
    preserve_schema: bool = False,
) -> tuple[AlterationTrial, ...]:
    """Return one altered copy per cutoff and requested mode.

    Modes are validated, deduplicated, and emitted in playbook order regardless
    of the input sequence. Each trial alters only rows strictly after that
    cutoff for the cutoff's entity (or globally when its entity is ``None``).
    The base frame is never mutated. Empty columns, modes, or cutoffs produce
    no trials; an unknown mode always raises ``ValueError``.
    """

    ordered_modes = _ordered_modes(modes)
    column_list = list(columns)
    cutoff_list = list(cutoffs)
    if not column_list or not ordered_modes or not cutoff_list:
        return ()

    trials: list[AlterationTrial] = []
    trial_index = 0
    for spec in cutoff_list:
        cutoff = frame.time_cutoff(time, spec.time) if isinstance(frame, Frame) else spec.time
        cutoff_map = {spec.entity: cutoff}
        positions = []
        native_positions = (
            frame.time_positions(time, cutoff, "after")
            if preserve_schema
            and entity is None
            and spec.entity is None
            and isinstance(frame, Frame)
            else None
        )
        if native_positions is not None:
            positions = native_positions
        elif preserve_schema:
            times = (
                frame.time_values(time, exact=isinstance(cutoff, TemporalPoint))
                if isinstance(frame, Frame)
                else frame.column(time)
            )
            entities = frame.column(entity) if entity is not None else [None] * len(times)
            positions = [
                i
                for i, (stamp, group) in enumerate(zip(times, entities, strict=True))
                if (entity is None or freeze(group) == freeze(spec.entity))
                and not is_missing(stamp)
                and bool(stamp > cutoff)
            ]
        for mode in ordered_modes:
            trial_seed = seed + trial_index
            # Frame and ArrayFrame share alter_after; cast for the narrower
            # concrete self type used by the frame adapter annotation.
            exact_scope = spec.entity is None if entity is None else not is_missing(spec.entity)
            if preserve_schema and isinstance(frame, Frame) and exact_scope:
                altered = frame.alter_rows(positions, column_list, mode, trial_seed)
            else:
                altered = cast(Frame, frame).alter_after(
                    time,
                    cutoff_map,
                    column_list,
                    mode,
                    trial_seed,
                    entity=entity,
                )
            changed_columns: tuple[str, ...] = ()
            if preserve_schema:
                altered, changed_columns = cast(Frame, frame).guard_alteration(
                    altered, positions, column_list
                )
            trials.append(
                AlterationTrial(
                    frame=altered,
                    entity=spec.entity,
                    cutoff=cutoff,
                    quantile=spec.quantile,
                    mode=mode,
                    seed=trial_seed,
                    changed_columns=changed_columns,
                    future_rows=len(positions),
                )
            )
            trial_index += 1
    return tuple(trials)


__all__ = [
    "DEFAULT_MODES",
    "AlterMode",
    "AlterationTrial",
    "alter_at_cutoffs",
]
