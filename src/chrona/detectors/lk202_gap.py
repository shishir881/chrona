"""LK202 — the split must leave at least the required gap between train and test.

Required gap = ``horizon + look-ahead depth`` time steps. The depth comes from
LK101 through the evidence store; if LK101 did not run, depth 0 is assumed and
the finding states that depth was not measured (ADR-004).

The time step is inferred from the observed non-missing timestamps in the
scope: the smallest positive difference between consecutive distinct
timestamps. That keeps ``horizon`` meaning "one step" for hourly, daily, or
numeric axes without asking the caller to declare a frequency. If no positive
step exists, the detector cannot compare the gaps and returns ``UNDETERMINED``.

Measured gap = earliest test time minus latest train time per scope. It is a
leak only when measured < required; equality is clear. Missing or incomparable
timestamps make a scope undecidable, and a proven leak in any scope still wins.
"""

from __future__ import annotations

import math
from datetime import timedelta
from itertools import pairwise
from typing import Any, ClassVar, Final

from pydantic import JsonValue

from chrona.backends._common import TemporalPoint, freeze, is_missing
from chrona.context import AuditContext
from chrona.detectors._split_common import (
    evaluate_split_scope,
    json_key,
    json_time,
    precheck,
    split_scopes,
    split_times,
    undetermined,
)
from chrona.detectors.registry import register
from chrona.report import Evidence, Finding, Reason, Verdict

_FIX: Final = (
    "Increase the separation between the latest train row and the earliest test "
    "row to at least horizon + look-ahead depth time steps."
)


def _normalize_gap(value: Any) -> Any:
    if isinstance(value, timedelta):
        return timedelta(days=value.days, seconds=value.seconds, microseconds=value.microseconds)
    return value


def _time_difference(end: Any, start: Any) -> Any:
    if isinstance(end, TemporalPoint) and isinstance(start, TemporalPoint):
        return end.nanoseconds - start.nanoseconds
    return end - start


def _encode_gap(value: Any, *, nanoseconds: bool) -> JsonValue:
    if nanoseconds:
        return f"{value}ns"
    if isinstance(value, timedelta):
        return str(_normalize_gap(value))
    if isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else "nan"
    return str(value)


def _is_positive(value: Any) -> bool:
    if isinstance(value, timedelta):
        return bool(_normalize_gap(value) > timedelta(0))
    return bool(value > 0)


def _infer_step(values: list[Any]) -> Any | None:
    """Return the smallest positive spacing between distinct timestamps."""

    present: list[Any] = []
    for value in values:
        if is_missing(value):
            continue
        if isinstance(value, float) and not math.isfinite(value):
            return None
        present.append(value)
    if len(present) < 2:
        return None
    try:
        ordered = sorted(present)
    except TypeError:
        return None
    step: Any | None = None
    for previous, current in pairwise(ordered):
        try:
            diff = _time_difference(current, previous)
            if not _is_positive(diff):
                continue
            if step is None or diff < step:
                step = diff
        except TypeError:
            return None
    return _normalize_gap(step)


def _scope_axis(
    label: Any,
    times: list[Any],
    entities: list[Any],
) -> list[Any]:
    if label is None:
        return list(times)
    key = freeze(label)
    return [value for value, entity in zip(times, entities, strict=True) if freeze(entity) == key]


def _describe_gap(value: Any, *, nanoseconds: bool) -> str:
    if nanoseconds:
        return f"{value}ns"
    if isinstance(value, timedelta):
        return str(_normalize_gap(value))
    if isinstance(value, float) and not math.isfinite(value):
        return "non-finite"
    return str(value)


@register
class GapDetector:
    """Detect a split whose train/test separation is shorter than required."""

    code: ClassVar[str] = "LK202"
    requires: ClassVar[frozenset[str]] = frozenset({"split", "time"})
    can_leak: ClassVar[bool] = True
    depends_on: ClassVar[frozenset[str]] = frozenset({"LK101"})

    def run(self, ctx: AuditContext) -> Finding:
        failure = precheck(
            ctx,
            self.code,
            split_title="Split indices are required to check the split gap",
        )
        if failure is not None:
            return failure
        return evaluate_split_scope(ctx, self.code, self._evaluate)

    def _evaluate(self, ctx: AuditContext) -> Finding:
        if not isinstance(ctx.horizon, int) or isinstance(ctx.horizon, bool) or ctx.horizon < 1:
            return undetermined(
                self.code,
                Reason.HORIZON_INVALID,
                "horizon must be an integer >= 1",
                message=f"got {ctx.horizon!r}",
            )

        raw_depth = ctx.evidence.get("lookahead_depth")
        if raw_depth is None:
            depth = 0
            depth_measured = False
        elif isinstance(raw_depth, int) and not isinstance(raw_depth, bool) and raw_depth >= 0:
            depth = raw_depth
            depth_measured = True
        else:
            return undetermined(
                self.code,
                Reason.MISSING_CONTEXT,
                "Stored look-ahead depth is invalid",
                message=f"lookahead_depth={raw_depth!r}",
            )
        incomplete = bool(
            ctx.evidence.get("lookahead_depth_incomplete", False)
            or ctx.evidence.get("lookahead_depth_sampled", False)
        )
        required_steps = ctx.horizon + depth

        frame = ctx.frame
        height = frame.height()
        assert ctx.split is not None  # guarded by precheck()
        times = split_times(ctx)
        nanoseconds = any(isinstance(value, TemporalPoint) for value in times)
        entities = frame.column(ctx.entity) if ctx.entity is not None else [None] * height
        scopes = split_scopes(ctx, entities)
        global_step = _infer_step(times)

        violations: list[tuple[Any, Any, Any, Any, Any, Any, int, int]] = []
        checked: list[tuple[Any, Any, Any, Any]] = []
        unorderable = False
        test_only: list[Any] = []
        missing_step: list[Any] = []

        for label, train_rows, test_rows in scopes:
            if not train_rows:
                test_only.append(label)
                continue
            train_times = [times[index] for index in train_rows]
            test_times = [times[index] for index in test_rows]
            if any(is_missing(value) for value in train_times) or any(
                is_missing(value) for value in test_times
            ):
                unorderable = True
                continue
            try:
                latest_train = max(train_times)
                earliest_test = min(test_times)
                measured = _normalize_gap(_time_difference(earliest_test, latest_train))
            except TypeError:
                unorderable = True
                continue

            step = _infer_step(_scope_axis(label, times, entities))
            if step is None:
                step = global_step
            if step is None:
                missing_step.append(label)
                continue
            try:
                required = step * required_steps
                is_short = bool(measured < required)
            except TypeError:
                unorderable = True
                continue

            checked.append((label, measured, required, step))
            if is_short:
                violations.append(
                    (
                        label,
                        latest_train,
                        earliest_test,
                        measured,
                        required,
                        step,
                        len(train_rows),
                        len(test_rows),
                    )
                )

        if violations:
            (
                label,
                latest_train,
                earliest_test,
                measured,
                required,
                step,
                train_count,
                test_count,
            ) = violations[0]
            details: dict[str, JsonValue] = {
                "scope": "global" if label is None else "entity",
                "train_time": json_time(latest_train),
                "test_time": json_time(earliest_test),
                "measured_gap": _encode_gap(measured, nanoseconds=nanoseconds),
                "required_gap": _encode_gap(required, nanoseconds=nanoseconds),
                "required_steps": required_steps,
                "horizon": ctx.horizon,
                "depth": depth,
                "depth_measured": depth_measured,
                "depth_is_lower_bound": incomplete,
                "step": _encode_gap(step, nanoseconds=nanoseconds),
                "train_rows": train_count,
                "test_rows": test_count,
                "violations": len(violations),
            }
            if label is not None:
                details["entity"] = json_key(label)
            message = (
                f"measured gap {_describe_gap(measured, nanoseconds=nanoseconds)} < required gap "
                f"{_describe_gap(required, nanoseconds=nanoseconds)} "
                f"(horizon {ctx.horizon} + depth {depth})"
            )
            if not depth_measured:
                message += "; look-ahead depth was not measured (assumed 0)"
            if incomplete:
                message += "; required gap is a confirmed lower bound"
            evidence_columns = (ctx.time,) if ctx.entity is None else (ctx.time, ctx.entity)
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Train and test are closer than the required gap",
                message=message,
                evidence=Evidence(kind="split_gap", details=details, seed=ctx.seed),
                fix=_FIX,
                columns=evidence_columns,
            )

        if unorderable:
            return undetermined(
                self.code,
                Reason.TIES_UNORDERABLE,
                "Split times cannot be ordered",
                message="a compared row has a missing or incomparable timestamp",
                columns=(ctx.time,),
            )
        if test_only:
            shown = ", ".join(str(label) for label in test_only[:5])
            return undetermined(
                self.code,
                Reason.MISSING_CONTEXT,
                "Test entities have no train rows",
                message=f"no train range for entity scope(s): {shown}",
                columns=(ctx.time,) if ctx.entity is None else (ctx.time, ctx.entity),
            )
        if missing_step:
            shown = ", ".join(str(label) for label in missing_step[:5])
            return undetermined(
                self.code,
                Reason.MISSING_CONTEXT,
                "Time step could not be inferred",
                message=(
                    "cannot infer time step: no positive spacing between distinct "
                    f"timestamps for scope(s): {shown}"
                ),
                columns=(ctx.time,) if ctx.entity is None else (ctx.time, ctx.entity),
            )

        if incomplete:
            return undetermined(
                self.code,
                Reason.DEPTH_INCOMPLETE,
                "Look-ahead depth is incomplete",
                message=(
                    "The measured gap meets the known lower bound, "
                    "but a larger depth may require a larger gap."
                ),
                columns=(ctx.time,),
            )

        assert checked
        worst = min(checked, key=lambda item: item[1] - item[2])
        depth_note = (
            f"look-ahead depth {depth} measured"
            if depth_measured
            else "horizon-only check; look-ahead depth was not measured (assumed 0)"
        )
        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="Gap between train and test meets the requirement",
            message=(
                f"checked {len(scopes)} scope(s); smallest gap "
                f"{_describe_gap(worst[1], nanoseconds=nanoseconds)} >= required gap "
                f"{_describe_gap(worst[2], nanoseconds=nanoseconds)} "
                f"(horizon {ctx.horizon} + depth {depth}); "
                f"{depth_note}"
            ),
            columns=(ctx.time,),
        )
