"""LK204 — prove exact full-row copies across disjoint split positions."""

from __future__ import annotations

from typing import ClassVar, Final, cast

from pydantic import JsonValue

from chrona.backends._common import hash_encoded_values
from chrona.context import AuditContext
from chrona.detectors._split_common import undetermined
from chrona.detectors.registry import register
from chrona.report import Evidence, Finding, Reason, Verdict

_MAX_WITNESSES: Final = 10
_FIX: Final = "Remove exact duplicated observations across the split before evaluating the model."


@register
class ExactDuplicateDetector:
    """Match canonical full-row keys after identifying candidate hashes."""

    code: ClassVar[str] = "LK204"
    requires: ClassVar[frozenset[str]] = frozenset({"split"})
    missing_reasons: ClassVar[dict[str, Reason]] = {"split": Reason.SPLIT_NOT_GIVEN}
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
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

        columns = tuple(ctx.frame.columns())
        if not columns:
            return undetermined(self.code, Reason.MISSING_CONTEXT, "No columns to compare")
        encoded = [ctx.frame.exact_column_keys(name) for name in columns]
        train: dict[int, dict[tuple[bytes, ...], int]] = {}
        invalid_columns: set[str] = set()
        invalid_rows = 0
        matched: set[tuple[bytes, ...]] = set()
        matched_test_rows = 0
        witnesses: list[JsonValue] = []

        for partition, positions in (("train", split.train), ("test", split.test)):
            for position in positions:
                values = tuple(column[position] for column in encoded)
                if None in values:
                    invalid_rows += 1
                    invalid_columns.update(
                        name for name, key in zip(columns, values, strict=True) if key is None
                    )
                    continue
                row = cast(tuple[bytes, ...], values)
                digest = hash_encoded_values(row)
                if partition == "train":
                    train.setdefault(digest, {}).setdefault(row, position)
                    continue
                # A digest is only a candidate. Exact canonical cell keys
                # must agree, even when multiple rows share a hash.
                candidate = train.get(digest, {}).get(row)
                if candidate is None:
                    continue
                matched_test_rows += 1
                if row in matched:
                    continue
                matched.add(row)
                if len(witnesses) < _MAX_WITNESSES:
                    witnesses.append(
                        {
                            "train_row": candidate,
                            "test_row": position,
                            "row_hash": f"{digest:016x}",
                        }
                    )

        if matched:
            details: dict[str, JsonValue] = {
                "duplicate_count": len(matched),
                "matched_test_rows": matched_test_rows,
                "witnesses": witnesses,
                "invalid_rows": invalid_rows,
                "invalid_columns": [name for name in columns if name in invalid_columns],
                "count_is_lower_bound": bool(invalid_rows),
            }
            return Finding(
                code=self.code,
                verdict=Verdict.LEAK,
                title="Exact duplicate rows cross the train/test split",
                message=f"{len(matched)} distinct full-row duplicate(s) confirmed",
                evidence=Evidence(kind="exact_duplicates", details=details, seed=ctx.seed),
                fix=_FIX,
                columns=columns,
            )
        if invalid_rows:
            return undetermined(
                self.code,
                Reason.UNHASHABLE_COLUMN,
                "Full-row identity could not be established",
                message=f"{invalid_rows} split row(s) contain unsupported values",
                columns=tuple(name for name in columns if name in invalid_columns),
            )
        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="No exact cross-split duplicate rows",
            message=f"checked {len(split.train)} train and {len(split.test)} test rows",
            columns=columns,
        )
