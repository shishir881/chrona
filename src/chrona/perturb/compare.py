"""Align and compare two frame outputs for perturbation proofs.

Perturbation changes values after a cutoff, reruns user code, and must compare
the outputs at or before that cutoff. Outputs may reorder rows, so comparison
always aligns by explicit key columns first. Any output that cannot be aligned
is an explicit ``rows_not_alignable`` result, never a silent equality.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, cast

from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.context import FrameLike
from chrona.report import Reason

DEFAULT_RTOL: Final = 1e-9
DEFAULT_ATOL: Final = 1e-12


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    """Outcome of aligning and comparing two outputs."""

    equal: bool
    first_index: int | None = None
    first_column: str | None = None
    n_diff: int = 0
    reason: Reason | None = None
    message: str = ""

    @property
    def alignable(self) -> bool:
        """Whether the outputs could be aligned and compared."""

        return self.reason is None


def _unalignable(message: str) -> ComparisonResult:
    return ComparisonResult(
        equal=False,
        reason=Reason.ROWS_NOT_ALIGNABLE,
        message=message,
    )


def _coerce_output(output: object) -> FrameLike:
    if isinstance(output, Frame | ArrayFrame):
        return output
    module = type(output).__module__.split(".")[0]
    if module in {"pandas", "polars"}:
        return Frame.from_native(output)
    if module == "numpy":
        return ArrayFrame.from_native(output)
    raise TypeError(f"unsupported output type: {type(output).__name__}")


def compare_outputs(
    left: object,
    right: object,
    *,
    keys: Sequence[str],
    columns: Sequence[str] | None = None,
    rtol: float = DEFAULT_RTOL,
    atol: float = DEFAULT_ATOL,
) -> ComparisonResult:
    """Align two outputs by ``keys`` and compare their selected ``columns``.

    ``columns=None`` compares every column and requires matching schemas. An
    explicit sequence compares only those columns (``[]`` compares no values).
    Rows are aligned by ``keys`` first, so reordered outputs are still compared
    row for row. Heights, duplicate keys, missing keys, missing columns, or
    non-frame outputs return ``ComparisonResult(equal=False,
    reason=Reason.ROWS_NOT_ALIGNABLE)``.
    """

    if rtol < 0 or atol < 0:
        raise ValueError("rtol and atol must be non-negative")
    key_list = list(keys)
    if not key_list:
        return _unalignable("no key columns supplied")
    try:
        left_frame = _coerce_output(left)
        right_frame = _coerce_output(right)
    except Exception as exc:
        return _unalignable(f"output is not frame-like: {exc}")

    left_columns = left_frame.columns()
    right_columns = right_frame.columns()
    missing_keys = [key for key in key_list if key not in left_columns or key not in right_columns]
    if missing_keys:
        return _unalignable("missing key column(s): " + ", ".join(missing_keys))

    if columns is None:
        if set(left_columns) != set(right_columns):
            missing = [name for name in left_columns if name not in right_columns]
            extra = [name for name in right_columns if name not in left_columns]
            parts = []
            if missing:
                parts.append("missing: " + ", ".join(missing))
            if extra:
                parts.append("extra: " + ", ".join(extra))
            return _unalignable("column sets differ (" + "; ".join(parts) + ")")
        selected = list(left_columns)
    else:
        selected = list(dict.fromkeys(columns))
        missing_columns = [
            name for name in selected if name not in left_columns or name not in right_columns
        ]
        if missing_columns:
            return _unalignable("missing comparison column(s): " + ", ".join(missing_columns))

    # Frame and ArrayFrame share the alignment/comparison surface, but each
    # annotates the other operand with its own concrete type.
    left_aligned = cast(Frame, left_frame)
    right_aligned = cast(Frame, right_frame)
    try:
        aligned_left, aligned_right = left_aligned.key_align(right_aligned, key_list)
    except Exception as exc:
        return _unalignable(f"rows cannot be aligned by keys: {exc}")
    try:
        diff = aligned_left.equal_rows(aligned_right, selected, rtol=rtol, atol=atol)
    except Exception as exc:
        return _unalignable(f"rows cannot be compared: {exc}")

    if diff.equal:
        return ComparisonResult(equal=True)
    return ComparisonResult(
        equal=False,
        first_index=diff.first_index,
        first_column=diff.first_column,
        n_diff=diff.n_diff,
    )


__all__ = [
    "DEFAULT_ATOL",
    "DEFAULT_RTOL",
    "ComparisonResult",
    "compare_outputs",
]
