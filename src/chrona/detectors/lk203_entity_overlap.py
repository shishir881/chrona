"""LK203 — detect shared entity IDs under the unseen-entity prediction goal."""

from __future__ import annotations

from typing import Any, ClassVar, Final

from pydantic import JsonValue

from chrona.backends._common import scalar_entity_key
from chrona.context import AuditContext
from chrona.detectors._split_common import json_key, undetermined
from chrona.detectors.registry import register
from chrona.report import Evidence, Finding, Reason, Verdict

_FIX: Final = "Hold out entire entities so no test entity appears in the training split."
_MAX_IDS: Final = 10
_NUMERIC_TYPES: Final = ("bool", "int", "float")


def _partition_entities(
    values: list[Any], positions: tuple[int, ...]
) -> tuple[dict[tuple[str, Any], int], int]:
    first_rows: dict[tuple[str, Any], int] = {}
    invalid = 0
    for position in positions:
        key = scalar_entity_key(values[position])
        if key is None:
            invalid += 1
        else:
            first_rows.setdefault(key, position)
    return first_rows, invalid


@register
class EntityOverlapDetector:
    """Check whether train and test share entity IDs."""

    code: ClassVar[str] = "LK203"
    requires: ClassVar[frozenset[str]] = frozenset({"split", "entity", "goal"})
    missing_reasons: ClassVar[dict[str, Reason]] = {
        "split": Reason.SPLIT_NOT_GIVEN,
        "entity": Reason.NO_ENTITY_COLUMN,
        "goal": Reason.GOAL_NOT_GIVEN,
    }
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        if ctx.entity is None or ctx.entity not in ctx.frame.columns():
            return undetermined(self.code, Reason.NO_ENTITY_COLUMN, "Entity column is required")
        if ctx.goal not in {"new_entities", "future_time"}:
            return undetermined(self.code, Reason.GOAL_NOT_GIVEN, "Evaluation goal is required")
        split = ctx.split
        if split is None:
            return undetermined(self.code, Reason.SPLIT_NOT_GIVEN, "Split indices are required")
        height = ctx.frame.height()
        train_positions, test_positions = set(split.train), set(split.test)
        if (
            not train_positions
            or not test_positions
            or len(train_positions) != len(split.train)
            or len(test_positions) != len(split.test)
            or train_positions & test_positions
            or any(position < 0 or position >= height for position in (*split.train, *split.test))
        ):
            return undetermined(self.code, Reason.SPLIT_INVALID, "Split row positions are invalid")

        values = ctx.frame.column(ctx.entity)
        train, invalid_train = _partition_entities(values, split.train)
        test, invalid_test = _partition_entities(values, split.test)
        shared = [key for key in train if key in test]
        invalid = invalid_train + invalid_test
        ambiguous = any(
            (other_kind, value) in test
            for kind, value in train
            if kind in _NUMERIC_TYPES
            for other_kind in _NUMERIC_TYPES
            if other_kind != kind
        )
        sample = shared[:_MAX_IDS]
        details: dict[str, JsonValue] = {
            "goal": ctx.goal,
            "train_entities": len(train),
            "test_entities": len(test),
            "overlap_count": len(shared),
            "overlap_ids": [json_key(value) for _, value in sample],
            "overlap_id_types": [kind for kind, _ in sample],
            "train_rows": [train[key] for key in sample],
            "test_rows": [test[key] for key in sample],
            "invalid_entity_rows": invalid,
            "ambiguous_numeric_ids": ambiguous,
            "count_is_lower_bound": bool(invalid),
        }
        evidence = Evidence(kind="entity_overlap", details=details, seed=ctx.seed)
        columns = (ctx.entity,)
        if ctx.goal == "new_entities" and shared:
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Training and test entities overlap",
                message=f"{len(shared)} exact shared entity ID(s) confirmed",
                evidence=evidence,
                fix=_FIX,
                columns=columns,
            )
        if invalid or ambiguous:
            return undetermined(
                self.code,
                Reason.MISSING_CONTEXT,
                "Entity overlap could not be fully checked",
                message=(
                    f"{invalid} split row(s) have missing or unsupported entity IDs; "
                    f"ambiguous mixed numeric IDs: {ambiguous}"
                ),
                columns=columns,
            )
        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title=(
                "Entity overlap is permitted for future-time prediction"
                if ctx.goal == "future_time"
                else "Test entities are held out"
            ),
            message=f"{len(shared)} shared entity ID(s)",
            evidence=evidence,
            columns=columns,
        )
