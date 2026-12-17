"""Output alignment and comparison helpers."""

from __future__ import annotations

import dataclasses
import math
from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd
import pytest
from tests.conftest import START

from chrona.backends.frames import Frame
from chrona.perturb import (
    DEFAULT_ATOL,
    DEFAULT_RTOL,
    ComparisonResult,
    compare_outputs,
)
from chrona.report import Reason


def _rows() -> list[tuple[Any, ...]]:
    return [
        ("A", START, 1.0, 10),
        ("A", START + timedelta(hours=1), 2.0, 20),
        ("A", START + timedelta(hours=2), 3.0, 30),
        ("B", START, 4.0, 40),
        ("B", START + timedelta(hours=1), 5.0, 50),
    ]


def _pandas(rows: list[tuple[Any, ...]] | None = None) -> pd.DataFrame:
    return pd.DataFrame(
        _rows() if rows is None else rows,
        columns=["entity", "t", "x", "y"],
    )


def _frame(rows: list[tuple[Any, ...]] | None = None) -> Frame:
    return Frame(_pandas(rows))


def test_equal_outputs() -> None:
    left = _frame()
    right = _frame()
    result = compare_outputs(left, right, keys=["entity", "t"])

    assert result == ComparisonResult(equal=True)
    assert result.alignable
    assert result.reason is None
    assert result.n_diff == 0


def test_reordered_rows_align_by_keys() -> None:
    rows = _rows()
    right = _frame(list(reversed(rows)))
    result = compare_outputs(_frame(rows), right, keys=["entity", "t"])

    assert result.equal
    assert result.first_index is None
    assert result.first_column is None
    assert result.n_diff == 0


def test_changed_values_report_first_difference_and_count() -> None:
    rows = [list(row) for row in _rows()]
    rows[1][2] = 2.5
    rows[1][3] = 21
    rows[3][3] = 41
    right = _frame([tuple(row) for row in reversed(rows)])

    result = compare_outputs(
        _frame(),
        right,
        keys=["entity", "t"],
        columns=["x", "y"],
    )

    assert not result.equal
    assert result.alignable
    assert result.reason is None
    assert result.first_index == 1
    assert result.first_column == "x"
    assert result.n_diff == 2


def test_subset_ignores_unselected_changes() -> None:
    rows = [list(row) for row in _rows()]
    rows[0][2] = 999.0
    result = compare_outputs(
        _frame(),
        _frame([tuple(row) for row in rows]),
        keys=["entity", "t"],
        columns=["y"],
    )
    assert result.equal


def test_float_tolerance() -> None:
    rows = [list(row) for row in _rows()]
    rows[0][2] = 1.0 + 5e-10
    right = _frame([tuple(row) for row in rows])

    with_default = compare_outputs(_frame(), right, keys=["entity", "t"], columns=["x"])
    assert with_default.equal
    assert DEFAULT_RTOL == 1e-9
    assert DEFAULT_ATOL == 1e-12

    tight = compare_outputs(
        _frame(),
        right,
        keys=["entity", "t"],
        columns=["x"],
        rtol=0.0,
        atol=1e-12,
    )
    assert not tight.equal
    assert tight.first_index == 0
    assert tight.first_column == "x"
    assert tight.n_diff == 1


def test_absolute_tolerance_applies_to_zero() -> None:
    base_rows = [list(row) for row in _rows()]
    base_rows[0][2] = 0.0
    rows = [list(row) for row in _rows()]
    rows[0][2] = 1e-13
    close = compare_outputs(
        _frame([tuple(row) for row in base_rows]),
        _frame([tuple(row) for row in rows]),
        keys=["entity", "t"],
        columns=["x"],
        rtol=0.0,
        atol=1e-12,
    )
    assert close.equal

    rows[0][2] = 1.0
    far = compare_outputs(
        _frame([tuple(row) for row in base_rows]),
        _frame([tuple(row) for row in rows]),
        keys=["entity", "t"],
        columns=["x"],
        rtol=0.0,
        atol=1e-12,
    )
    assert not far.equal


def test_negative_tolerance_is_rejected() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        compare_outputs(_frame(), _frame(), keys=["entity", "t"], rtol=-1.0)
    with pytest.raises(ValueError, match="non-negative"):
        compare_outputs(_frame(), _frame(), keys=["entity", "t"], atol=-1.0)


def test_missing_equals_missing_and_nan_equals_nan() -> None:
    rows = [
        ("A", START, 1.0, None),
        ("A", START + timedelta(hours=1), 2.0, math.nan),
        ("A", START + timedelta(hours=2), 3.0, 3.0),
    ]
    other = [
        ("A", START, 1.0, math.nan),
        ("A", START + timedelta(hours=1), 2.0, None),
        ("A", START + timedelta(hours=2), 3.0, 3.0),
    ]
    result = compare_outputs(
        Frame(_pandas(rows)),
        Frame(_pandas(other)),
        keys=["entity", "t"],
        columns=["y"],
    )
    assert result.equal

    different = [("A", START, 1.0, 0.0), ("A", START + timedelta(hours=1), 2.0, None)]
    missing = compare_outputs(
        _frame(rows),
        _frame([*different, rows[2]]),
        keys=["entity", "t"],
        columns=["y"],
    )
    assert not missing.equal
    assert missing.first_index == 0
    assert missing.n_diff == 1


def test_empty_column_selection_compares_no_values() -> None:
    rows = [list(row) for row in _rows()]
    rows[0][2] = 999.0
    changed = _frame([tuple(row) for row in rows])
    for columns in ([], ()):
        result = compare_outputs(_frame(), changed, keys=["entity", "t"], columns=columns)
        assert result.equal
        assert result.n_diff == 0


def test_reordered_columns_compare_by_name() -> None:
    native = _pandas()[["y", "t", "x", "entity"]]
    result = compare_outputs(_frame(), Frame(native), keys=["entity", "t"])
    assert result.equal


def test_zero_rows_align_and_compare() -> None:
    empty = _frame([])
    result = compare_outputs(empty, empty, keys=["entity", "t"])
    assert result.equal


def test_missing_key_values_align_as_equal_when_unique() -> None:
    rows = [("A", START, 1.0, None), (None, START, 2.0, 20)]
    other = [(None, START, 2.0, 20), ("A", START, 1.0, None)]
    result = compare_outputs(
        _frame(rows),
        _frame(other),
        keys=["entity", "t"],
        columns=["x", "y"],
    )
    assert result.equal


def test_accepts_native_pandas_frames() -> None:
    result = compare_outputs(
        _pandas(),
        _pandas().iloc[::-1],
        keys=["entity", "t"],
    )
    assert result.equal


def test_accepts_native_numpy_arrays() -> None:
    left = np.array([[0.0, 1.0], [1.0, 2.0]])
    right = np.array([[1.0, 2.0], [0.0, 1.0]])
    result = compare_outputs(left, right, keys=["c0"], columns=["c1"])
    assert result.equal


def test_height_mismatch_is_unalignable() -> None:
    frame = _frame()
    result = compare_outputs(frame, _frame(_rows()[:-1]), keys=["entity", "t"])

    assert not result.equal
    assert not result.alignable
    assert result.reason is Reason.ROWS_NOT_ALIGNABLE
    assert result.reason == "rows_not_alignable"
    assert result.first_index is None
    assert result.first_column is None
    assert result.n_diff == 0
    assert "row counts" in result.message


def test_duplicate_keys_are_unalignable() -> None:
    left_rows = [*_rows(), ("C", START, 6.0, 60)]
    right_rows = [*_rows(), _rows()[0]]
    result = compare_outputs(_frame(left_rows), _frame(right_rows), keys=["entity", "t"])
    assert not result.alignable
    assert result.reason == "rows_not_alignable"
    assert "duplicate keys" in result.message


def test_different_key_sets_are_unalignable() -> None:
    rows = list(_rows())
    rows[0] = ("C", START, 1.0, 10)
    result = compare_outputs(_frame(), _frame(rows), keys=["entity", "t"])
    assert not result.alignable
    assert "key sets differ" in result.message


def test_missing_key_columns_are_unalignable() -> None:
    result = compare_outputs(_frame(), _frame(), keys=["entity", "missing"])
    assert not result.alignable
    assert "missing key column(s): missing" in result.message

    without_entity = Frame(_pandas().drop(columns=["entity"]))
    result = compare_outputs(_frame(), without_entity, keys=["entity", "t"])
    assert not result.alignable
    assert "missing key column(s): entity" in result.message


def test_no_keys_are_unalignable() -> None:
    result = compare_outputs(_frame(), _frame(), keys=[])
    assert not result.alignable
    assert "no key columns supplied" in result.message


def test_missing_selected_columns_are_unalignable() -> None:
    result = compare_outputs(_frame(), _frame(), keys=["entity", "t"], columns=["missing"])
    assert not result.alignable
    assert "missing comparison column(s): missing" in result.message


def test_schema_mismatch_with_default_columns_is_unalignable() -> None:
    changed = _pandas().drop(columns=["x"]).assign(z=1)
    result = compare_outputs(_frame(), Frame(changed), keys=["entity", "t"])
    assert not result.alignable
    assert "column sets differ" in result.message
    assert "missing: x" in result.message
    assert "extra: z" in result.message


@pytest.mark.parametrize("output", [[1, 2], "not a frame", object()])
def test_non_frame_outputs_are_unalignable(output: object) -> None:
    result = compare_outputs(output, output, keys=["t"])
    assert not result.equal
    assert result.reason == "rows_not_alignable"
    assert "not frame-like" in result.message


def test_result_is_frozen() -> None:
    result = compare_outputs(_frame(), _frame(), keys=["entity", "t"])
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.equal = False  # type: ignore[misc]


def test_comparison_failure_is_unalignable(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*args: object, **kwargs: object) -> object:
        raise RuntimeError("comparison failed")

    monkeypatch.setattr(Frame, "equal_rows", explode)
    result = compare_outputs(_frame(), _frame(), keys=["entity", "t"])
    assert not result.alignable
    assert result.reason == "rows_not_alignable"
    assert "cannot be compared: comparison failed" in result.message
