"""LK103 — perturb values that were unpublished at the prediction origin."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any, ClassVar, Final

from pydantic import JsonValue

from chrona.backends._common import FrameError, TemporalPoint, freeze, is_missing
from chrona.backends.frames import Frame, fingerprints_equal
from chrona.context import AuditContext
from chrona.detectors._split_common import json_key, json_time, undetermined
from chrona.detectors._transform_common import run_failure, unalignable, validate_output
from chrona.detectors.registry import register
from chrona.perturb import (
    DEFAULT_MODES,
    compare_outputs,
    run_deterministic,
    run_once,
    select_cutoffs,
)
from chrona.report import Evidence, Finding, Reason, Verdict

_CODE: Final = "LK103"
_ZERO: Final = timedelta(0)
Instant = datetime | TemporalPoint


@dataclass(frozen=True, slots=True)
class PublicationWindow:
    column: str
    row_positions: list[int]
    timestamp: Instant
    start: Instant
    prediction_origin: Instant
    declared_lag: timedelta
    required_lag: timedelta
    positions: tuple[int, ...]


def _instant(value: Any) -> Instant:
    if isinstance(value, TemporalPoint) and not value.duration:
        return value
    if not isinstance(value, datetime) or is_missing(value):
        raise ValueError("every time key must be a nonmissing datetime")
    return value.astimezone(UTC) if value.tzinfo is not None else value


def _elapsed(later: Instant, earlier: Instant) -> timedelta:
    if isinstance(later, TemporalPoint) and isinstance(earlier, TemporalPoint):
        micros, remainder = divmod(later.nanoseconds - earlier.nanoseconds, 1000)
        if remainder:
            raise ValueError("target cadence must be representable in whole microseconds")
        return timedelta(microseconds=micros)
    if isinstance(later, datetime) and isinstance(earlier, datetime):
        return later - earlier
    raise ValueError("incompatible datetime representations")


def _subtract_lag(timestamp: Instant, lag: timedelta) -> Instant:
    if isinstance(timestamp, TemporalPoint):
        ticks = (lag // timedelta(microseconds=1)) * 1000
        return TemporalPoint(timestamp.nanoseconds - ticks, aware=timestamp.aware)
    return timestamp - lag


def _is_unpublished(value: Instant, start: Instant, end: Instant) -> bool:
    if (
        isinstance(value, TemporalPoint)
        and isinstance(start, TemporalPoint)
        and isinstance(end, TemporalPoint)
    ):
        return start < value <= end
    if isinstance(value, datetime) and isinstance(start, datetime) and isinstance(end, datetime):
        return start < value <= end
    raise ValueError("incompatible datetime representations")


def _regular_step(times: list[Instant]) -> timedelta:
    differences = {_elapsed(later, earlier) for earlier, later in pairwise(sorted(times))}
    if len(differences) != 1 or next(iter(differences)) <= _ZERO:
        raise ValueError("target rows require a regular positive datetime cadence per entity")
    step = next(iter(differences))
    normalized = timedelta(days=step.days, seconds=step.seconds, microseconds=step.microseconds)
    if normalized != step:
        raise ValueError("target cadence must be representable in whole microseconds")
    return normalized


def _windows(ctx: AuditContext, frame: Frame) -> list[PublicationWindow]:
    times = [_instant(value) for value in frame.time_values(ctx.time)]
    entities = frame.column(ctx.entity) if ctx.entity is not None else [None] * frame.height()
    groups: dict[Any, list[int]] = {}
    for position, entity in enumerate(entities):
        if ctx.entity is not None and is_missing(entity):
            raise ValueError("entity key is missing")
        groups.setdefault(freeze(entity), []).append(position)
    horizons = {
        key: _regular_step([times[i] for i in positions]) * ctx.horizon
        if ctx.row_semantics == "target"
        else _ZERO
        for key, positions in groups.items()
    }
    windows: dict[tuple[str, Instant, Instant], PublicationWindow] = {}
    for cutoff in select_cutoffs(frame, entity=ctx.entity, time=ctx.time):
        key = freeze(cutoff.entity)
        positions = groups[key]
        timestamp = _instant(cutoff.time)
        matching = [i for i in positions if times[i] == timestamp]
        if len(matching) != 1:
            raise FrameError("sampled output key is not unique")
        origin = _subtract_lag(timestamp, horizons[key])
        for column, declared in sorted(ctx.availability_lags.items()):
            required = declared + horizons[key]
            if required == _ZERO:
                continue
            start = _subtract_lag(timestamp, required)
            window_key = (column, timestamp, start)
            if window_key in windows:
                # Identical wall-clock windows can share one isolated rerun.
                windows[window_key].row_positions.append(matching[0])
                continue
            window_positions = tuple(
                i for i, value in enumerate(times) if _is_unpublished(value, start, timestamp)
            )
            windows[window_key] = PublicationWindow(
                column,
                [matching[0]],
                timestamp,
                start,
                origin,
                declared,
                required,
                window_positions,
            )
    return list(windows.values())


def _effective_change(original: list[Any], altered: list[Any], positions: tuple[int, ...]) -> bool:
    selected = set(positions)
    changed = False
    for index, (before, after) in enumerate(zip(original, altered, strict=True)):
        differs = freeze(before) != freeze(after)
        if index in selected:
            changed |= differs
        elif differs or type(before) is not type(after):
            # A backend cast must not alter values or scalar representations
            # outside the selected window, even if the column dtype matches.
            return False
    return changed


def _lag_failure(message: str) -> Finding:
    return undetermined(
        _CODE, Reason.LAG_UNRESOLVABLE, "Publication lag cannot be resolved", message=message
    )


@register
class PublicationLagDetector:
    code: ClassVar[str] = _CODE
    requires: ClassVar[frozenset[str]] = frozenset(
        {"availability_lags", "row_semantics", "transform_fn"}
    )
    missing_reasons: ClassVar[dict[str, Reason]] = {
        "availability_lags": Reason.LAG_UNRESOLVABLE,
        "row_semantics": Reason.LAG_UNRESOLVABLE,
        "transform_fn": Reason.NO_TRANSFORM_FN,
    }
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        deadline = time.monotonic() + ctx.time_budget_s
        frame = ctx.frame
        if not isinstance(frame, Frame) or frame.schema().get(ctx.time) != "datetime":
            return _lag_failure("a datetime time axis is required")
        if ctx.row_semantics not in {"origin", "target"} or not ctx.availability_lags:
            return _lag_failure("explicit row semantics and publication lags are required")
        if ctx.transform_fn is None or not callable(ctx.transform_fn):
            return undetermined(_CODE, Reason.NO_TRANSFORM_FN, "Feature transform is required")
        keys = (ctx.time,) if ctx.entity is None else (ctx.entity, ctx.time)
        for column, lag in ctx.availability_lags.items():
            if column not in frame.columns() or column in keys or lag < _ZERO:
                return _lag_failure(f"invalid publication lag column or duration: {column!r}")
            normalized = timedelta(
                days=lag.days, seconds=lag.seconds, microseconds=lag.microseconds
            )
            if normalized != lag:
                return _lag_failure(
                    "declared publication lag must be representable in whole microseconds"
                )
        try:
            windows = _windows(ctx, frame)
        except FrameError as exc:
            return unalignable(_CODE, keys, str(exc))
        except (TypeError, ValueError, OverflowError) as exc:
            return _lag_failure(str(exc))
        if not windows:
            return undetermined(_CODE, Reason.NOT_APPLICABLE, "No nonempty publication-lag window")
        baseline = run_deterministic(
            ctx.transform_fn, frame.to_native(), timeout_s=deadline - time.monotonic()
        )
        if not baseline.ok:
            return run_failure(_CODE, baseline, "original transform")
        original, failure = validate_output(
            ctx, baseline.value, keys, code=_CODE, align_to_input=True
        )
        if failure is not None:
            return failure
        if not isinstance(original, Frame) or not set(original.columns()).difference(keys):
            return unalignable(_CODE, keys, "transform must return at least one feature column")
        n_compared = 0
        unchecked = 0
        trial_index = 0
        for window in windows:
            left = original.take(window.row_positions)
            values = frame.column(window.column)
            dtype = frame.column_dtype(window.column)
            precise_source = frame.has_submicrosecond_time(window.column)
            compared = False
            for mode in DEFAULT_MODES:
                seed = ctx.seed + trial_index
                trial_index += 1
                altered = frame.alter_rows(window.positions, (window.column,), mode, seed)
                if precise_source:
                    # Scalar conversions can hide changes outside an exact temporal window.
                    altered, changed = frame.guard_alteration(
                        altered, window.positions, (window.column,)
                    )
                    if not changed:
                        continue
                elif altered.column_dtype(window.column) != dtype or not _effective_change(
                    values, altered.column(window.column), window.positions
                ):
                    continue
                context = f"{window.column!r} at {json_time(window.timestamp)}, mode {mode!r}"
                trial = run_once(
                    ctx.transform_fn, altered.to_native(), timeout_s=deadline - time.monotonic()
                )
                if not trial.ok:
                    return run_failure(_CODE, trial, context)
                right, failure = validate_output(
                    ctx, trial.value, keys, code=_CODE, align_to_input=True
                )
                if failure is not None:
                    return failure
                if not isinstance(right, Frame):
                    return unalignable(_CODE, keys, "transform output must be tabular")
                right_slice = right.take(window.row_positions)
                comparison = compare_outputs(left, right_slice, keys=keys)
                if not comparison.alignable:
                    return unalignable(_CODE, keys, comparison.message)
                compared = True
                n_compared += len(window.row_positions)
                if comparison.equal:
                    continue
                repeat = run_once(
                    ctx.transform_fn, altered.to_native(), timeout_s=deadline - time.monotonic()
                )
                if not repeat.ok:
                    return run_failure(_CODE, repeat, context)
                if not fingerprints_equal(trial.value, repeat.value):
                    return undetermined(
                        _CODE,
                        Reason.NONDETERMINISTIC_CODE,
                        "Triggering publication perturbation could not be reproduced",
                        message=context,
                    )
                if comparison.first_index is None or comparison.first_column is None:
                    return unalignable(_CODE, keys, "difference has no location")
                affected = window.row_positions[comparison.first_index]
                details: dict[str, JsonValue] = {
                    "column": window.column,
                    "row_semantics": ctx.row_semantics,
                    "horizon": ctx.horizon,
                    "declared_lag": str(window.declared_lag),
                    "required_lag": str(window.required_lag),
                    "origin": json_time(window.prediction_origin),
                    "window_start_exclusive": json_time(window.start),
                    "window_end_inclusive": json_time(window.timestamp),
                    "first_ts": json_time(window.timestamp),
                    "feature": comparison.first_column,
                    "row_position": affected,
                    "before_value": json_key(
                        left.time_values(comparison.first_column)[comparison.first_index]
                    ),
                    "after_value": json_key(
                        right_slice.time_values(comparison.first_column)[comparison.first_index]
                    ),
                    "mode": mode,
                    "trial_seed": seed,
                    "n_compared": n_compared,
                    "window_rows": len(window.positions),
                }
                if ctx.entity is not None:
                    details["entity"] = json_key(frame.column(ctx.entity)[affected])
                return Finding(
                    code=_CODE,
                    verdict=Verdict.LEAK,
                    title="Feature uses a value unpublished at prediction time",
                    evidence=Evidence(kind="publication_lag", details=details, seed=ctx.seed),
                    columns=(window.column,),
                    fix="Delay the feature until its declared publication time.",
                )
            if not compared:
                unchecked += 1
        if unchecked or not n_compared:
            return undetermined(
                _CODE,
                Reason.NOT_APPLICABLE,
                "Publication windows could not all be perturbed",
                message=f"{unchecked} of {len(windows)} windows had no effective alteration",
            )
        return Finding(
            code=_CODE,
            verdict=Verdict.CLEAR,
            title="No publication-lag leakage detected",
            message=(
                f"checked {len(windows)} sampled windows "
                f"with {n_compared} effective comparisons"
            ),
            columns=tuple(sorted(ctx.availability_lags)),
        )
