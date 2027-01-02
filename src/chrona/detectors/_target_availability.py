"""Single-label perturbation witnesses at prediction origins before publication."""

from __future__ import annotations

import time
from typing import Any, cast

from pydantic import JsonValue

from chrona.backends._common import freeze, is_missing
from chrona.backends.frames import Frame, fingerprints_equal
from chrona.context import AuditContext, FrameLike
from chrona.detectors._split_common import json_key, json_time, undetermined
from chrona.detectors._transform_common import run_failure, unalignable, validate_output
from chrona.perturb import run_once
from chrona.report import Evidence, Finding, Reason, Verdict


def _passthrough(source: FrameLike, output: FrameLike, target: str) -> bool:
    if target not in output.columns() or source.column_dtype(target) != output.column_dtype(target):
        return False
    values = source.exact_column_keys(target)
    return None not in values and values == output.exact_column_keys(target)


def check_target_availability(
    ctx: AuditContext,
    baseline: FrameLike,
    keys: tuple[str, ...],
    deadline: float,
    coverage: dict[str, JsonValue],
) -> Finding | None:
    frame = ctx.frame
    if ctx.target in keys:
        return undetermined(
            "LK101", Reason.MISSING_CONTEXT, "Target needs a perturbable value column"
        )
    if ctx.row_semantics not in ("origin", "target"):
        return undetermined(
            "LK101", Reason.MISSING_CONTEXT, "Target availability requires row semantics"
        )
    assert ctx.transform_fn is not None
    _, original = cast(Frame, frame).key_align(cast(Frame, baseline), list(keys))
    passthrough = _passthrough(frame, original, ctx.target)
    times = (
        frame.time_values(ctx.time, exact=frame.schema()[ctx.time] in {"datetime", "duration"})
        if isinstance(frame, Frame)
        else frame.column(ctx.time)
    )
    entities = frame.column(ctx.entity) if ctx.entity is not None else [None] * len(times)
    groups: dict[Any, list[int]] = {}
    for row, (stamp, entity) in enumerate(zip(times, entities, strict=True)):
        if is_missing(stamp) or (ctx.entity is not None and is_missing(entity)):
            return undetermined(
                "LK101",
                Reason.MISSING_CONTEXT,
                "Target observation order is unknown",
                message="a label row has a missing timestamp or entity identifier",
            )
        groups.setdefault(freeze(entity), []).append(row)
    completed = 0
    coverage["label_observations"] = len(times)
    coverage["checked_label_observations"] = completed
    for rows in groups.values():
        rows.sort(key=times.__getitem__)
        # Prefer sources whose entire delay window and publication boundary
        # are present. A short series still has provably unavailable labels.
        last = max(0, len(rows) - ctx.horizon - 1)
        for index in dict.fromkeys((last // 2, last)):
            if time.monotonic() >= deadline:
                return undetermined(
                    "LK101", Reason.CODE_TIMEOUT, "Target availability check timed out"
                )
            source = rows[index]
            seed = ctx.seed + completed
            altered, mode = frame.target_probe(source, ctx.target, seed)
            if mode is None:
                return undetermined(
                    "LK101",
                    Reason.NOT_APPLICABLE,
                    "A sampled target value could not be perturbed",
                    message=f"label timestamp {json_time(times[source])!r}",
                )
            context = f"label {ctx.target!r} at {json_time(times[source])!r}"
            run = run_once(
                ctx.transform_fn, altered.to_native(), timeout_s=deadline - time.monotonic()
            )
            if not run.ok:
                return run_failure("LK101", run, context)
            output, failure = validate_output(
                ctx, run.value, keys, code="LK101", align_to_input=True
            )
            if failure:
                return failure
            assert output is not None
            if set(output.columns()) != set(original.columns()):
                return unalignable("LK101", keys, "output column set changed during a label trial")
            features = [c for c in original.columns() if c not in keys]
            if ctx.target in features:
                features.remove(ctx.target)
            window = rows[index : index + ctx.horizon]
            left, right = original.take(window), cast(Frame, output).take(window)
            diff = left.equal_rows(right, features, rtol=0, atol=0)
            completed += 1
            coverage["checked_label_observations"] = completed
            if diff.equal:
                if (
                    ctx.target in output.columns()
                    and not (passthrough and _passthrough(altered, output, ctx.target))
                    and not left.equal_rows(right, [ctx.target], rtol=0, atol=0).equal
                ):
                    return undetermined(
                        "LK101",
                        Reason.MISSING_CONTEXT,
                        "Changed target output has an ambiguous role",
                        message="preserve the label or give a derived feature a distinct name",
                    )
                continue
            repeat = run_once(
                ctx.transform_fn, altered.to_native(), timeout_s=deadline - time.monotonic()
            )
            if not repeat.ok:
                return run_failure("LK101", repeat, context)
            if not fingerprints_equal(run.value, repeat.value):
                return undetermined(
                    "LK101",
                    Reason.NONDETERMINISTIC_CODE,
                    "Target perturbation output could not be reproduced",
                    message=context,
                )
            assert diff.first_index is not None and diff.first_column is not None
            affected = index + diff.first_index
            origin = affected if ctx.row_semantics == "origin" else affected - ctx.horizon
            available = index + ctx.horizon if ctx.row_semantics == "origin" else index
            details: dict[str, JsonValue] = {
                "target": ctx.target,
                "column": diff.first_column,
                "row_semantics": ctx.row_semantics,
                "horizon": ctx.horizon,
                "label_time": json_time(times[source]),
                "feature_time": json_time(times[rows[affected]]),
                "label_position": index,
                "origin_position": origin,
                "available_position": available,
                "origin_time": json_time(times[rows[origin]]) if origin >= 0 else None,
                "available_time": json_time(times[rows[available]])
                if available < len(rows)
                else None,
                "mode": mode,
                "trial_seed": seed,
            }
            if ctx.entity is not None:
                details["entity"] = json_key(entities[source])
            return Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="Feature uses a label before it is available",
                message=f"changing {context} changed feature {diff.first_column!r} "
                f"{available-origin} observation(s) before label availability",
                evidence=Evidence(kind="target_availability", details=details, seed=ctx.seed),
                fix="Lag label-derived features until the label is available at prediction time.",
                columns=tuple(dict.fromkeys((ctx.target, diff.first_column))),
            )
    return None
