"""LK101 — prove feature code does not read rows after a cutoff.

The proof is a perturbation: run the user's transform on the original frame,
then run it on copies whose non-key columns are altered strictly after
per-entity quantile cutoffs. Output rows at or before each cutoff must not
change. Any difference is deterministic proof of look-ahead; alignment failures
and transform failures are ``UNDETERMINED``, never ``CLEAR``.

Depth measurement lands in the next micro-step; this detector currently proves
whether look-ahead exists and records the first changed row as evidence.
"""

from __future__ import annotations

import time
from typing import Any, ClassVar, Final, cast

from pydantic import JsonValue

from chrona.backends._common import FrameError, freeze, is_missing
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
    CutoffSpec,
    RunResult,
    alter_at_cutoffs,
    compare_outputs,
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
    return cast(Frame, frame).take(positions), None


def _build_trials(
    ctx: AuditContext,
) -> tuple[tuple[CutoffSpec, ...], tuple[AlterationTrial, ...], Finding | None]:
    frame = ctx.frame
    key_columns = {ctx.time}
    if ctx.entity is not None:
        key_columns.add(ctx.entity)
    columns = [name for name in frame.columns() if name not in key_columns]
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

        for trial_number, trial in enumerate(trials, start=1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return _timeout_finding(
                    "time budget exhausted before all perturbation trials completed"
                )
            altered_run = run_once(
                ctx.transform_fn,
                trial.frame.to_native(),
                timeout_s=remaining,
            )
            context = f"mode {trial.mode!r} after cutoff " f"{json_time(trial.cutoff)!r}"
            if not altered_run.ok:
                return _run_failure(self.code, altered_run, context)
            altered_output, output_failure = _validate_output(ctx, altered_run.value, keys)
            if output_failure is not None:
                return output_failure
            assert altered_output is not None

            left_slice, left_error = _rows_through_cutoff(
                original_output,
                time_column=ctx.time,
                entity_column=ctx.entity,
                cutoff=trial.cutoff,
                cutoff_entity=trial.entity,
            )
            if left_slice is None:
                return _unalignable(ctx, keys, left_error or "output rows could not be sliced")
            right_slice, right_error = _rows_through_cutoff(
                altered_output,
                time_column=ctx.time,
                entity_column=ctx.entity,
                cutoff=trial.cutoff,
                cutoff_entity=trial.entity,
            )
            if right_slice is None:
                return _unalignable(
                    ctx, keys, right_error or "altered output rows could not be sliced"
                )

            comparison = compare_outputs(left_slice, right_slice, keys=keys)
            if not comparison.alignable:
                return undetermined(
                    self.code,
                    Reason.ROWS_NOT_ALIGNABLE,
                    "Feature output rows cannot be aligned for comparison",
                    message=comparison.message or None,
                    columns=keys,
                )
            if comparison.equal:
                continue
            if comparison.first_index is None or comparison.first_column is None:
                return _unalignable(
                    ctx,
                    keys,
                    "comparison reported a difference without a location",
                )
            first_index = comparison.first_index
            first_time = left_slice.column(ctx.time)[first_index]
            first_entity = (
                left_slice.column(ctx.entity)[first_index] if ctx.entity is not None else None
            )
            details: dict[str, JsonValue] = {
                "scope": "global" if ctx.entity is None else "entity",
                "first_ts": json_time(first_time),
                "column": comparison.first_column,
                "cutoff": json_time(trial.cutoff),
                "quantile": trial.quantile,
                "mode": trial.mode,
                "n_trials": trial_number,
                "trials_planned": len(trials),
                "trial_seed": trial.seed,
            }
            if ctx.entity is not None:
                details["entity"] = json_key(first_entity)
            entity_note = ""
            if ctx.entity is not None:
                entity_note = f" for entity {first_entity!r}"
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Feature code reads rows after the cutoff",
                message=(
                    f"output row {json_time(first_time)!r}{entity_note} changed in "
                    f"column {comparison.first_column!r} after altering rows after "
                    f"cutoff {json_time(trial.cutoff)!r} with mode {trial.mode!r}"
                ),
                evidence=Evidence(kind="perturbation", details=details, seed=ctx.seed),
                fix=_FIX,
                columns=(comparison.first_column,),
            )

        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="No look-ahead detected in feature code",
            message=(
                f"checked {len(cutoffs)} cutoff(s) with {len(trials)} perturbation "
                "trial(s); outputs at or before every cutoff were unchanged"
            ),
            columns=keys,
        )


__all__ = ["LookaheadDetector"]
