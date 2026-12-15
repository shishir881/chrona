"""LK201 — the supplied split must be in temporal order.

Every test timestamp must be later than the latest train timestamp in its
scope. A scope is one entity's series when the split shares entities, otherwise
the whole series; panels without entity overlap (including ``new_entities``)
are compared globally, as the playbook specifies.

The check is exact: ``min(test) > max(train)`` per scope. A test timestamp
equal to the latest train timestamp is not later, so it is a leak. Times that
cannot be ordered (missing values or incomparable types) make that scope
undecidable; a leak proven in any other scope still wins, otherwise the result
is ``UNDETERMINED``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta
from typing import Any, ClassVar, Final

from pydantic import JsonValue

from chrona.backends._common import freeze, is_missing
from chrona.context import AuditContext
from chrona.detectors.registry import register
from chrona.report import Evidence, Finding, Reason, Verdict

_TIME_KINDS: Final = frozenset({"numeric", "datetime", "date", "duration"})
_FIX: Final = (
    "Sort the split chronologically per scope so every test timestamp is later "
    "than the latest train timestamp; add an embargo if a gap is required."
)


def _json_time(value: Any) -> JsonValue:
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


def _json_key(value: Any) -> JsonValue:
    """Encode an entity key for canonical evidence."""

    if is_missing(value):
        return "missing"
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else "nan"
    return str(value)


def _undetermined(
    reason: Reason,
    title: str,
    *,
    message: str | None = None,
    columns: Sequence[str] = (),
) -> Finding:
    return Finding(
        code=SplitOrderDetector.code,
        verdict=Verdict.UNDETERMINED,
        title=title,
        reason=reason,
        message=message,
        columns=tuple(columns),
    )


def _scopes(ctx: AuditContext, entities: list[Any]) -> list[tuple[Any, list[int], list[int]]]:
    """Return ``(label, train_rows, test_rows)`` comparisons for this split."""

    split = ctx.split
    assert split is not None  # guarded by run()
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


@register
class SplitOrderDetector:
    """Detect a split whose test window starts before the train window ends."""

    code: ClassVar[str] = "LK201"
    requires: ClassVar[frozenset[str]] = frozenset({"split", "time"})
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        frame = ctx.frame
        columns = frame.columns()
        if ctx.time not in columns:
            return _undetermined(
                Reason.NO_TIME_COLUMN,
                f"Time column {ctx.time!r} not found",
                columns=(ctx.time,),
            )
        if ctx.split is None:
            return _undetermined(
                Reason.SPLIT_NOT_GIVEN,
                "Split indices are required to check temporal order",
            )
        if ctx.entity is not None and ctx.entity not in columns:
            return _undetermined(
                Reason.NO_ENTITY_COLUMN,
                f"Entity column {ctx.entity!r} not found",
                columns=(ctx.entity,),
            )
        kind = frame.schema().get(ctx.time)
        if kind not in _TIME_KINDS:
            return _undetermined(
                Reason.TIME_NOT_ORDERABLE,
                f"Time column {ctx.time!r} is not orderable",
                message=f"dtype kind: {kind}",
                columns=(ctx.time,),
            )
        height = frame.height()
        if height == 0:
            return _undetermined(Reason.EMPTY_FRAME, "Input frame is empty")
        positions = (*ctx.split.train, *ctx.split.test)
        if any(position < 0 or position >= height for position in positions):
            return _undetermined(
                Reason.SPLIT_INVALID,
                "Split contains out-of-range row positions",
                message=f"frame has {height} rows",
            )

        times = frame.column(ctx.time)
        entities = frame.column(ctx.entity) if ctx.entity is not None else [None] * height
        scopes = _scopes(ctx, entities)

        violations: list[tuple[Any, Any, Any, int, int]] = []
        unorderable = False
        test_only: list[Any] = []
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
                ordered = earliest_test > latest_train
            except TypeError:
                unorderable = True
                continue
            if not ordered:
                violations.append(
                    (label, latest_train, earliest_test, len(train_rows), len(test_rows))
                )

        if violations:
            label, latest_train, earliest_test, train_count, test_count = violations[0]
            details: dict[str, JsonValue] = {
                "scope": "global" if label is None else "entity",
                "train_time": _json_time(latest_train),
                "test_time": _json_time(earliest_test),
                "train_rows": train_count,
                "test_rows": test_count,
                "violations": len(violations),
            }
            if label is not None:
                details["entity"] = _json_key(label)
            evidence_columns = (ctx.time,) if ctx.entity is None else (ctx.time, ctx.entity)
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Test rows are not later than train rows",
                evidence=Evidence(kind="split_order", details=details, seed=ctx.seed),
                fix=_FIX,
                columns=evidence_columns,
            )

        if unorderable:
            return _undetermined(
                Reason.TIES_UNORDERABLE,
                "Split times cannot be ordered",
                message="a compared row has a missing or incomparable timestamp",
                columns=(ctx.time,),
            )
        if test_only:
            shown = ", ".join(str(label) for label in test_only[:5])
            return _undetermined(
                Reason.MISSING_CONTEXT,
                "Test entities have no train rows",
                message=f"no train range for entity scope(s): {shown}",
                columns=(ctx.time,) if ctx.entity is None else (ctx.time, ctx.entity),
            )
        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="Split is in temporal order",
            message=(
                f"checked {len(scopes)} scope(s); every test timestamp is later "
                "than the latest train timestamp"
            ),
            columns=(ctx.time,),
        )
