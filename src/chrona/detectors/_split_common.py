"""Shared split/time checks and scope selection for LK201 and LK202."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Final

from pydantic import JsonValue

from chrona.backends._common import freeze, is_missing
from chrona.backends.frames import Frame
from chrona.context import AuditContext
from chrona.report import Finding, Reason, Verdict

TIME_KINDS: Final = frozenset({"numeric", "datetime", "date", "duration"})


def split_times(ctx: AuditContext) -> list[Any]:
    """Read split timestamps without discarding native sub-microsecond ticks."""
    frame = ctx.frame
    return frame.time_values(ctx.time) if isinstance(frame, Frame) else frame.column(ctx.time)


def json_time(value: Any) -> JsonValue:
    """Encode a timestamp for canonical evidence (ADR-008)."""

    if is_missing(value):
        return "missing"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, timedelta):
        return str(value)
    if isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else "nan"
    return str(value)


def json_key(value: Any) -> JsonValue:
    """Encode an entity key for canonical evidence."""

    if is_missing(value):
        return "missing"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        if math.isinf(value):
            return "+inf" if value > 0 else "-inf"
        return value if math.isfinite(value) else "nan"
    return str(value)


def undetermined(
    code: str,
    reason: Reason,
    title: str,
    *,
    message: str | None = None,
    columns: tuple[str, ...] = (),
) -> Finding:
    return Finding(
        code=code,
        verdict=Verdict.UNDETERMINED,
        title=title,
        reason=reason,
        message=message,
        columns=columns,
    )


def precheck(ctx: AuditContext, code: str, *, split_title: str) -> Finding | None:
    """Run the defensive checks shared by the split detectors."""

    frame = ctx.frame
    columns = frame.columns()
    if ctx.time not in columns:
        return undetermined(
            code,
            Reason.NO_TIME_COLUMN,
            f"Time column {ctx.time!r} not found",
            columns=(ctx.time,),
        )
    if ctx.split is None:
        return undetermined(code, Reason.SPLIT_NOT_GIVEN, split_title)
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
    height = frame.height()
    if height == 0:
        return undetermined(code, Reason.EMPTY_FRAME, "Input frame is empty")
    positions = (*ctx.split.train, *ctx.split.test)
    if any(position < 0 or position >= height for position in positions):
        return undetermined(
            code,
            Reason.SPLIT_INVALID,
            "Split contains out-of-range row positions",
            message=f"frame has {height} rows",
        )
    return None


def split_scopes(
    ctx: AuditContext,
    entities: list[Any],
) -> list[tuple[Any, list[int], list[int]]]:
    """Return ``(label, train_rows, test_rows)`` comparisons for this split."""

    split = ctx.split
    assert split is not None  # guarded by precheck()
    if ctx.entity is None:
        return [(None, list(split.train), list(split.test))]
    train_keys = {freeze(entities[index]) for index in split.train}
    test_keys = {freeze(entities[index]) for index in split.test}
    if ctx.goal == "new_entities" or train_keys.isdisjoint(test_keys):
        return [(None, list(split.train), list(split.test))]

    grouped: dict[Any, tuple[Any, list[int], list[int]]] = {}
    order: list[Any] = []
    for index in split.test:
        key = freeze(entities[index])
        if key not in grouped:
            grouped[key] = (entities[index], [], [])
            order.append(key)
        grouped[key][2].append(index)
    for index in split.train:
        key = freeze(entities[index])
        if key in grouped:
            grouped[key][1].append(index)
    return [grouped[key] for key in order]
