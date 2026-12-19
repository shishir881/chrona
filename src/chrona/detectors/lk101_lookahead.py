"""LK101 — prove feature code does not read rows after a cutoff.

The proof is a perturbation: run the user's transform on the original frame,
then run it on copies whose non-key columns are altered strictly after
per-entity quantile cutoffs. Output rows at or before each cutoff must not
change. Any difference is deterministic proof of look-ahead; alignment failures
and transform failures are ``UNDETERMINED``, never ``CLEAR``.

Depth is measured only after a leak is confirmed. The probe advances the
cutoff one future timestamp at a time and asks whether the affected output row
still changes; the largest true shift is stored in the evidence store for
LK202. A budget-limited search records a confirmed lower bound with
``sampled=True`` instead of claiming an exact depth.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any, ClassVar, Final, cast

from pydantic import JsonValue

from chrona.backends._common import FrameError, canonical_fingerprint, freeze, is_missing
from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.context import AuditContext, FrameLike
from chrona.detectors._split_common import (
    TIME_KINDS,
    json_key,
    json_time,
    undetermined,
)
from chrona.detectors.registry import register
from chrona.perturb import (
    AlterationTrial,
    AlterMode,
    ComparisonResult,
    CutoffSpec,
    DepthProbeError,
    DepthResult,
    RunResult,
    alter_at_cutoffs,
    compare_outputs,
    measure_depth,
    run_deterministic,
    run_once,
    select_cutoffs,
)
from chrona.report import Evidence, Finding, Reason, Verdict

_FIX: Final = (
    "Compute features only from rows at or before each row's timestamp; remove "
    "shifts, rolling windows, or aggregates that read future rows."
)
_TITLES: Final[dict[Reason, str]] = {
    Reason.NONDETERMINISTIC_CODE: "Feature transform is nondeterministic",
    Reason.CODE_CRASHED: "Feature transform crashed",
    Reason.CODE_TIMEOUT: "Feature transform timed out",
}


def _coerce_output(output: object) -> FrameLike:
    if isinstance(output, Frame | ArrayFrame):
        return output
    module = type(output).__module__.split(".")[0]
    if module in {"pandas", "polars"}:
        try:
            return Frame.from_native(output)
        except Exception as exc:
            raise TypeError(f"cannot wrap frame output: {exc}") from exc
    if module == "numpy":
        try:
            return ArrayFrame.from_native(output)
        except Exception as exc:
            raise TypeError(f"cannot wrap array output: {exc}") from exc
    raise TypeError(f"unsupported output type: {type(output).__name__}")


def _unalignable(ctx: AuditContext, keys: tuple[str, ...], message: str) -> Finding:
    return undetermined(
        "LK101",
        Reason.ROWS_NOT_ALIGNABLE,
        "Feature output cannot be aligned for perturbation",
        message=message,
        columns=keys,
    )


def _run_failure(code: str, result: RunResult, context: str) -> Finding:
    reason = result.reason() or Reason.INTERNAL_ERROR
    title = _TITLES.get(reason, f"{code} could not run")
    message = result.message
    if context:
        message = f"{context}: {message}" if message else context
    return Finding(
        code=code,
        verdict=Verdict.UNDETERMINED,
        title=title,
        reason=reason,
        message=message or None,
    )


def _timeout_finding(message: str) -> Finding:
    return Finding(
        code="LK101",
        verdict=Verdict.UNDETERMINED,
        title="Feature transform timed out",
        reason=Reason.CODE_TIMEOUT,
        message=message,
    )


def _precheck(ctx: AuditContext, code: str) -> Finding | None:
    frame = ctx.frame
    columns = frame.columns()
    if ctx.transform_fn is None or not callable(ctx.transform_fn):
        return undetermined(
            code,
            Reason.NO_TRANSFORM_FN,
            "Feature transform is required to check look-ahead",
            message="provide a callable transform_fn",
        )
    if ctx.time not in columns:
        return undetermined(
            code,
            Reason.NO_TIME_COLUMN,
            f"Time column {ctx.time!r} not found",
            columns=(ctx.time,),
        )
    if ctx.entity is not None and ctx.entity not in columns:
        return undetermined(
            code,
            Reason.NO_ENTITY_COLUMN,
            f"Entity column {ctx.entity!r} not found",
            columns=(ctx.entity,),
        )
    kind = frame.schema().get(ctx.time)
    if kind not in TIME_KINDS:
        return undetermined(
            code,
            Reason.TIME_NOT_ORDERABLE,
            f"Time column {ctx.time!r} is not orderable",
            message=f"dtype kind: {kind}",
            columns=(ctx.time,),
        )
    if frame.is_empty():
        return undetermined(code, Reason.EMPTY_FRAME, "Input frame is empty")
    return None


def _validate_output(
    ctx: AuditContext,
    output: object,
    keys: tuple[str, ...],
) -> tuple[FrameLike | None, Finding | None]:
    try:
        frame = _coerce_output(output)
    except Exception as exc:
        return None, _unalignable(ctx, keys, f"transform_fn output is not frame-like: {exc}")
    expected = ctx.frame.height()
    if frame.height() != expected:
        return (
            None,
            _unalignable(
                ctx,
                keys,
                f"transform_fn output has {frame.height()} row(s), expected {expected}",
            ),
        )
    missing_keys = [key for key in keys if key not in frame.columns()]
    if missing_keys:
        return (
            None,
            _unalignable(
                ctx,
                keys,
                "transform_fn output is missing key column(s): " + ", ".join(missing_keys),
            ),
        )
    # Validate the full key set before slicing. Empty prefixes otherwise compare equal.
    try:
        original = cast(Frame, ctx.frame)
        original.key_align(cast(Frame, frame), list(keys))
    except (TypeError, ValueError, FrameError) as exc:
        return None, _unalignable(ctx, keys, f"output keys differ from input keys: {exc}")
    return frame, None


def _rows_through_cutoff(
    frame: FrameLike,
    *,
    time_column: str,
    entity_column: str | None,
    cutoff: Any,
    cutoff_entity: Any,
) -> tuple[FrameLike | None, str | None]:
    times = frame.column(time_column)
    entities = frame.column(entity_column) if entity_column is not None else [None] * len(times)
    entity_key = freeze(cutoff_entity)
    positions: list[int] = []
    for index, (time_value, entity_value) in enumerate(zip(times, entities, strict=True)):
        if entity_column is not None and freeze(entity_value) != entity_key:
            continue
        if is_missing(time_value):
            continue
        try:
            if bool(time_value <= cutoff):
                positions.append(index)
        except TypeError:
            return None, f"output time at row {index} cannot be compared to the cutoff"
    if not positions:
        return None, "no output rows at or before the cutoff"
    return cast(Frame, frame).take(positions), None


def _value_columns(ctx: AuditContext) -> list[str]:
    key_columns = {ctx.time}
    if ctx.entity is not None:
        key_columns.add(ctx.entity)
    return [name for name in ctx.frame.columns() if name not in key_columns]


def _future_times(
    frame: FrameLike,
    *,
    time_column: str,
    entity_column: str | None,
    entity_value: Any,
    after: Any,
) -> tuple[tuple[Any, ...], str | None]:
    times = frame.column(time_column)
    entities = frame.column(entity_column) if entity_column is not None else [None] * len(times)
    entity_key = freeze(entity_value)
    seen: set[Any] = set()
    future: list[Any] = []
    for index, (time_value, row_entity) in enumerate(zip(times, entities, strict=True)):
        if entity_column is not None and freeze(row_entity) != entity_key:
            continue
        if is_missing(time_value):
            continue
        try:
            if not bool(time_value > after):
                continue
            key = freeze(time_value)
        except TypeError:
            return (), f"time at row {index} cannot be compared to {after!r}"
        except FrameError as exc:
            return (), f"time at row {index} cannot be keyed: {exc}"
        if key in seen:
            continue
        seen.add(key)
        future.append(time_value)
    try:
        future.sort()
    except TypeError:
        return (), "future timestamps cannot be ordered"
    return tuple(future), None


def _row_at_key(
    frame: FrameLike,
    *,
    time_column: str,
    entity_column: str | None,
    time_value: Any,
    entity_value: Any,
) -> tuple[FrameLike | None, str | None]:
    times = frame.column(time_column)
    entities = frame.column(entity_column) if entity_column is not None else [None] * len(times)
    time_key = freeze(time_value)
    entity_key = freeze(entity_value)
    for index, (row_time, row_entity) in enumerate(zip(times, entities, strict=True)):
        try:
            if freeze(row_time) != time_key:
                continue
            if entity_column is not None and freeze(row_entity) != entity_key:
                continue
        except FrameError as exc:
            return None, f"output key at row {index} cannot be keyed: {exc}"
        return cast(Frame, frame).take([index]), None
    return None, f"output row for timestamp {time_value!r} was not found"


def _measure_lookahead_depth(
    ctx: AuditContext,
    *,
    deadline: float,
    original_output: FrameLike,
    keys: tuple[str, ...],
    columns: Sequence[str],
    affected_time: Any,
    affected_entity: Any,
    affected_column: str,
    mode: AlterMode,
    seed: int,
    future_times: tuple[Any, ...],
    per_probe_s: float,
) -> tuple[DepthResult | None, str | None]:
    if not future_times:
        return DepthResult(depth=0, sampled=False, probes=0), None

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return DepthResult(depth=0, sampled=True, probes=0), None
    max_probes = max(0, int(remaining / max(per_probe_s, 1e-6)))
    max_depth = len(future_times) + 1
    transform_fn = ctx.transform_fn
    assert transform_fn is not None  # guarded by _precheck()

    left_row, left_error = _row_at_key(
        original_output,
        time_column=ctx.time,
        entity_column=ctx.entity,
        time_value=affected_time,
        entity_value=affected_entity,
    )
    if left_row is None:
        return None, left_error or "affected output row was not found"

    def probe(shift: int) -> bool:
        if shift > len(future_times):
            return False
        cutoff = affected_time if shift == 1 else future_times[shift - 2]
        try:
            trials = alter_at_cutoffs(
                ctx.frame,
                (CutoffSpec(entity=affected_entity, time=cutoff, quantile=0.0),),
                time=ctx.time,
                entity=ctx.entity,
                columns=columns,
                modes=(mode,),
                seed=seed,
            )
        except (TypeError, ValueError, FrameError) as exc:
            raise DepthProbeError(
                f"depth probe at shift {shift} could not build a trial: {exc}"
            ) from exc
        if not trials:
            raise DepthProbeError(f"depth probe at shift {shift} produced no trial")
        remaining_now = deadline - time.monotonic()
        if remaining_now <= 0:
            raise DepthProbeError("time budget exhausted during depth measurement")
        run = run_deterministic(transform_fn, trials[0].frame.to_native(), timeout_s=remaining_now)
        if not run.ok:
            raise DepthProbeError(
                f"depth probe at shift {shift} failed: {run.message or run.status}"
            )
        altered_output, output_failure = _validate_output(ctx, run.value, keys)
        if output_failure is not None:
            raise DepthProbeError(
                f"depth probe at shift {shift} returned an invalid output: "
                f"{output_failure.message or output_failure.title}"
            )
        assert altered_output is not None
        right_row, right_error = _row_at_key(
            altered_output,
            time_column=ctx.time,
            entity_column=ctx.entity,
            time_value=affected_time,
            entity_value=affected_entity,
        )
        if right_row is None:
            raise DepthProbeError(
                f"depth probe at shift {shift} lost the affected row: {right_error}"
            )
        comparison = compare_outputs(
            left_row,
            right_row,
            keys=keys,
            columns=(affected_column,),
        )
        if not comparison.alignable:
            raise DepthProbeError(
                f"depth probe at shift {shift} could not compare rows: {comparison.message}"
            )
        return not comparison.equal

    try:
        result = measure_depth(probe, max_depth=max_depth, max_probes=max_probes)
    except DepthProbeError as exc:
        return None, str(exc)
    return result, None


def _build_trials(
    ctx: AuditContext,
) -> tuple[tuple[CutoffSpec, ...], tuple[AlterationTrial, ...], Finding | None]:
    frame = ctx.frame
    columns = _value_columns(ctx)
    if not columns:
        return (
            (),
            (),
            undetermined(
                "LK101",
                Reason.MISSING_CONTEXT,
                "No non-key columns are available to perturb",
                message="look-ahead needs at least one value column",
            ),
        )
    try:
        cutoffs = select_cutoffs(frame, entity=ctx.entity, time=ctx.time)
        if not cutoffs:
            return (
                (),
                (),
                undetermined(
                    "LK101",
                    Reason.MISSING_CONTEXT,
                    "No valid timestamps are available to select cutoffs",
                    message="every timestamp is missing or the time axis is empty",
                    columns=(ctx.time,),
                ),
            )
        trials = alter_at_cutoffs(
            frame,
            cutoffs,
            time=ctx.time,
            entity=ctx.entity,
            columns=columns,
            seed=ctx.seed,
        )
    except (TypeError, ValueError, FrameError) as exc:
        return (
            (),
            (),
            undetermined(
                "LK101",
                Reason.TIME_NOT_ORDERABLE,
                "Feature perturbation cutoffs could not be built",
                message=f"{type(exc).__name__}: {exc}",
                columns=(ctx.time,),
            ),
        )
    return cutoffs, trials, None


def _compare_trial(
    ctx: AuditContext,
    original_output: FrameLike,
    trial: AlterationTrial,
    keys: tuple[str, ...],
    deadline: float,
) -> tuple[ComparisonResult | None, FrameLike | None, Finding | None]:
    assert ctx.transform_fn is not None
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None, None, _timeout_finding("time budget exhausted before all trials completed")
    run = run_once(ctx.transform_fn, trial.frame.to_native(), timeout_s=remaining)
    context = f"mode {trial.mode!r} after cutoff {json_time(trial.cutoff)!r}"
    if not run.ok:
        return None, None, _run_failure("LK101", run, context)
    altered, failure = _validate_output(ctx, run.value, keys)
    if failure is not None:
        return None, None, failure
    assert altered is not None
    slices = []
    for output in (original_output, altered):
        sliced, error = _rows_through_cutoff(
            output,
            time_column=ctx.time,
            entity_column=ctx.entity,
            cutoff=trial.cutoff,
            cutoff_entity=trial.entity,
        )
        if sliced is None:
            return None, None, _unalignable(ctx, keys, error or "cannot slice output")
        slices.append(sliced)
    left, right = slices
    comparison = compare_outputs(left, right, keys=keys)
    if not comparison.alignable:
        return None, None, _unalignable(ctx, keys, comparison.message)
    if not comparison.equal:
        # A stochastic transform can agree on baseline data but vary on altered data.
        repeat = run_once(
            ctx.transform_fn, trial.frame.to_native(), timeout_s=deadline - time.monotonic()
        )
        if not repeat.ok:
            return None, None, _run_failure("LK101", repeat, context)
        if canonical_fingerprint(run.value) != canonical_fingerprint(repeat.value):
            return (
                None,
                None,
                undetermined(
                    "LK101",
                    Reason.NONDETERMINISTIC_CODE,
                    "Triggering perturbation output could not be reproduced",
                    message=context,
                ),
            )
        if comparison.first_index is None or comparison.first_column is None:
            return None, None, _unalignable(ctx, keys, "difference has no location")
    return comparison, left, None


@register
class LookaheadDetector:
    """Detect feature code that reads rows after a cutoff."""

    code: ClassVar[str] = "LK101"
    requires: ClassVar[frozenset[str]] = frozenset({"transform_fn", "time"})
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        failure = _precheck(ctx, self.code)
        if failure is not None:
            return failure

        keys = (ctx.time,) if ctx.entity is None else (ctx.entity, ctx.time)
        cutoffs, trials, trial_failure = _build_trials(ctx)
        if trial_failure is not None:
            return trial_failure
        assert ctx.transform_fn is not None  # guarded by _precheck()

        deadline = time.monotonic() + ctx.time_budget_s
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return _timeout_finding("time budget exhausted before the original transform ran")
        original_run = run_deterministic(
            ctx.transform_fn,
            ctx.frame.to_native(),
            timeout_s=remaining,
        )
        if not original_run.ok:
            return _run_failure(self.code, original_run, "original transform")
        original_output, output_failure = _validate_output(ctx, original_run.value, keys)
        if output_failure is not None:
            return output_failure
        assert original_output is not None

        proofs: list[dict[str, JsonValue]] = []
        depths: list[DepthResult] = []
        checked_entities: set[Any] = set()
        incomplete = False
        n_compared = 0
        n_trials = 0
        all_entities = {freeze(trial.entity) for trial in trials}
        for trial_number, trial in enumerate(trials, start=1):
            entity_key = freeze(trial.entity)
            if entity_key in checked_entities:
                continue
            n_trials += 1
            comparison, left_slice, failure = _compare_trial(
                ctx, original_output, trial, keys, deadline
            )
            if failure is not None:
                if not proofs:
                    return failure
                incomplete = True
                break
            assert comparison is not None and left_slice is not None
            n_compared += left_slice.height()
            if comparison.equal:
                continue
            assert comparison.first_index is not None and comparison.first_column is not None
            first_index = comparison.first_index
            first_time = left_slice.column(ctx.time)[first_index]
            first_entity = (
                left_slice.column(ctx.entity)[first_index] if ctx.entity is not None else None
            )
            value_columns = _value_columns(ctx)
            future_times, future_error = _future_times(
                ctx.frame,
                time_column=ctx.time,
                entity_column=ctx.entity,
                entity_value=first_entity,
                after=first_time,
            )
            depth_result: DepthResult | None = None
            depth_error = future_error
            if future_error is None:
                per_probe_s = max(
                    original_run.duration_s,
                    1e-6,
                )
                depth_result, depth_error = _measure_lookahead_depth(
                    ctx,
                    deadline=deadline,
                    original_output=original_output,
                    keys=keys,
                    columns=value_columns,
                    affected_time=first_time,
                    affected_entity=first_entity,
                    affected_column=comparison.first_column,
                    mode=trial.mode,
                    seed=trial.seed,
                    future_times=future_times,
                    per_probe_s=per_probe_s,
                )
            details: dict[str, JsonValue] = {
                "scope": "global" if ctx.entity is None else "entity",
                "first_ts": json_time(first_time),
                "column": comparison.first_column,
                "cutoff": json_time(trial.cutoff),
                "quantile": trial.quantile,
                "mode": trial.mode,
                "trial_number": trial_number,
                "n_compared": left_slice.height(),
                "trials_planned": len(trials),
                "trial_seed": trial.seed,
            }
            if depth_result is not None:
                details["depth_k"] = depth_result.depth
                details["depth_sampled"] = depth_result.sampled
                details["depth_probes"] = depth_result.probes
                depths.append(depth_result)
                incomplete |= depth_result.sampled
            else:
                details["depth_error"] = depth_error or "depth measurement failed"
                incomplete = True
            if ctx.entity is not None:
                details["entity"] = json_key(first_entity)
            proofs.append(details)
            checked_entities.add(entity_key)
            if checked_entities == all_entities:
                break

        if proofs:
            details = dict(proofs[0])
            details.update(
                {
                    "n_trials": n_trials,
                    "n_compared": n_compared,
                    "entity_depths": list(proofs),
                    "depth_is_lower_bound": True,
                }
            )
            if depths:
                depth = max(result.depth for result in depths)
                details["depth_k"] = depth
                details["depth_sampled"] = incomplete
                details["depth_probes"] = sum(result.probes for result in depths)
                if incomplete:
                    details["depth_lower_bound"] = depth
                ctx.evidence.set("lookahead_depth", depth)
                ctx.evidence.set("lookahead_depth_sampled", incomplete)
                ctx.evidence.set("lookahead_depth_probes", details["depth_probes"])
            ctx.evidence.set("lookahead_depth_incomplete", True)
            column = str(details["column"])
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Feature code reads rows after the cutoff",
                message=(
                    f"output row {details['first_ts']!r} changed in column {column!r} "
                    f"after altering rows after cutoff {details['cutoff']!r} "
                    f"with mode {details['mode']!r}; {len(proofs)} leaking scope(s)"
                ),
                evidence=Evidence(kind="perturbation", details=details, seed=ctx.seed),
                fix=_FIX,
                columns=(column,),
            )

        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="No look-ahead detected in feature code",
            message=(
                f"checked {len(cutoffs)} cutoff(s) with {len(trials)} perturbation "
                f"trial(s); compared {n_compared} rows; "
                "outputs at or before every cutoff were unchanged"
            ),
            columns=keys,
        )


__all__ = ["LookaheadDetector"]
