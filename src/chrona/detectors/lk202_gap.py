"""LK202 — the split must leave at least the required gap between train and test.

Required gap = ``horizon + look-ahead depth`` time steps. The depth comes from
LK101 through the evidence store; if LK101 did not run, depth 0 is assumed and
the finding states that depth was not measured (ADR-004).

Gap decisions count distinct observed timestamps. Elapsed time and minimum
spacing provide additional evidence. In pooled panels LK101's entity depth
advances on the source entity before the horizon advances on the pooled axis.
"""

from __future__ import annotations

import math
from bisect import bisect_left
from datetime import UTC, datetime, timedelta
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


def _pooled_depth_boundary(
    train_rows: list[int],
    times: list[Any],
    entities: list[Any],
    axes: dict[Any, list[Any]],
    depths: dict[Any, int],
) -> tuple[Any, Any, Any, int, bool]:
    """Find the latest depth-adjusted endpoint among the training entities."""
    latest: dict[Any, int] = {}
    for row in train_rows:
        key = freeze(entities[row])
        if key not in latest or times[row] > times[latest[key]]:
            latest[key] = row
    boundaries = []
    truncated = False
    for key, row in latest.items():
        axis = axes[key]
        depth = depths.get(key, 0)
        endpoint = bisect_left(axis, times[row]) + depth
        truncated |= endpoint >= len(axis)
        # Even the last available observation can establish a shortfall.
        end = axis[min(endpoint, len(axis) - 1)]
        boundaries.append((end, times[row], entities[row], depth))
    end, train, entity, depth = max(boundaries, key=lambda boundary: boundary[0])
    return end, train, entity, depth, truncated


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
        entity_depths: dict[Any, int] | None = ctx.evidence.get("lookahead_entity_depths")
        frame = ctx.frame
        times = split_times(ctx)
        # Python wall-clock comparison can collapse the repeated hour during
        # a DST fold. Preserve physical ordering across offset transitions.
        offsets = {t.utcoffset() for t in times if isinstance(t, datetime) and t.tzinfo is not None}
        if len(offsets) > 1:
            times = [
                t.astimezone(UTC) if isinstance(t, datetime) and t.tzinfo else t for t in times
            ]
        nanoseconds = any(isinstance(value, TemporalPoint) for value in times)
        entities = frame.column(ctx.entity) if ctx.entity is not None else [None] * len(times)
        scopes = split_scopes(ctx, entities)
        by_entity: dict[Any, set[Any]] = {}
        for entity, time in zip(entities, times, strict=True):
            if not is_missing(time):
                by_entity.setdefault(freeze(entity), set()).add(time)
        try:
            axes = {key: sorted(values) for key, values in by_entity.items()}
            global_axis = sorted(set().union(*by_entity.values()))
        except TypeError:
            return undetermined(
                self.code, Reason.TIES_UNORDERABLE, "Observed timestamps cannot be ordered"
            )
        global_step = _infer_step(global_axis)
        violations: list[dict[str, JsonValue]] = []
        checked: list[tuple[int, Any, Any]] = []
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
            except TypeError:
                unorderable = True
                continue

            axis = global_axis if label is None else axes[freeze(label)]
            step = global_step if label is None else _infer_step(axis)
            if step is None:
                step = global_step
            if step is None:
                missing_step.append(label)
                continue

            end = latest_train
            source = label
            scope_depth = depth if entity_depths is None else entity_depths.get(freeze(label), 0)
            remaining = ctx.horizon + scope_depth
            pooled = label is None and ctx.entity is not None and depth > 0
            if pooled:
                # With only a legacy aggregate depth we can still test the
                # horizon, but cannot safely attribute depth to any entity.
                if entity_depths is None:
                    incomplete = True
                end, latest_train, source, scope_depth, truncated = _pooled_depth_boundary(
                    train_rows, times, entities, axes, entity_depths or {}
                )
                incomplete |= truncated
                remaining = ctx.horizon
            start_rank = bisect_left(axis, latest_train)
            test_rank = bisect_left(axis, earliest_test)
            observed = test_rank - start_rank
            available = test_rank - bisect_left(axis, end)
            measured = _normalize_gap(_time_difference(earliest_test, latest_train))
            required = _time_difference(end, latest_train) + step * remaining
            checked.append((available - remaining, measured, required))
            if available >= remaining:
                continue
            details: dict[str, JsonValue] = {
                "scope": "global" if label is None else "entity",
                "train_time": json_time(latest_train),
                "test_time": json_time(earliest_test),
                "observed_steps": observed,
                "measured_gap": _encode_gap(measured, nanoseconds=nanoseconds),
                "required_gap": _encode_gap(required, nanoseconds=nanoseconds),
                "required_steps": ctx.horizon + scope_depth,
                "horizon": ctx.horizon,
                "depth": scope_depth,
                "depth_measured": depth_measured,
                "depth_is_lower_bound": incomplete,
                "step": _encode_gap(step, nanoseconds=nanoseconds),
                "train_rows": len(train_rows),
                "test_rows": len(test_rows),
            }
            if label is not None:
                details["entity"] = json_key(label)
            if pooled:
                details["depth_entity"] = json_key(source)
                details["depth_endpoint"] = json_time(end)
                details["steps_after_depth"] = available
            violations.append(details)

        if violations:
            details = violations[0]
            details["violations"] = len(violations)
            message = (
                f"observed gap {details['observed_steps']} steps "
                f"(horizon {ctx.horizon} + depth {details['depth']})"
            )
            if "steps_after_depth" in details:
                message += (
                    f"; {details['steps_after_depth']} pooled steps remain after entity depth"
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
        surplus = min(item[0] for item in checked)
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
                f"checked {len(scopes)} scope(s); minimum observed surplus {surplus} steps; "
                "smallest gap "
                f"{_describe_gap(worst[1], nanoseconds=nanoseconds)} >= required gap "
                f"{_describe_gap(worst[2], nanoseconds=nanoseconds)} "
                f"(horizon {ctx.horizon} + depth {depth}); "
                f"{depth_note}"
            ),
            columns=(ctx.time,),
        )
