"""Focused tests of the worker's comparison and normalization contracts."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from benchmarks.recipes.lk102 import CONTROL, LEAK
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from chrona.detectors.lk102_fit_order import (
    _evidence_value,
    _first_difference,
    _output,
    _refit_outputs,
    _same_output,
)


@pytest.mark.parametrize(
    "frame", [pd.DataFrame({"feature": [1.0, None]}), pl.DataFrame({"feature": [1.0, None]})]
)
def test_normalize_named_frame(frame: Any) -> None:
    assert _output(frame, 2) == {"columns": ["feature"], "values": [[1.0], [None]]}


def test_normalize_array_list_and_distinct_scalar_types() -> None:
    values = _output(np.array([np.float32(1), np.nan]), 2)
    assert values == {"columns": ["0"], "values": [[1.0], [None]]}
    assert _same_output(values, _output([[1], [None]], 2))
    assert _first_difference(values, _output([["1"], [None]], 2)) == (0, 0)
    assert _first_difference(values, _output([[True], [None]], 2)) == (0, 0)
    assert _first_difference(values, _output([[1 + 1e-10], [None]], 2)) is None
    assert _evidence_value(float("inf")) == "+inf"
    assert _evidence_value(float("-inf")) == "-inf"


@pytest.mark.parametrize(
    "value,rows,message",
    [
        (np.empty((2, 0)), 2, "at least one column"),
        (np.ones((2, 2, 2)), 2, "dimensional"),
        (np.array([1]), 2, "one row per test input"),
        ([{"x": 1}], 1, "unsupported scalar"),
        (np.array(["2024-01-01"], dtype="datetime64[ns]"), 1, "temporal"),
    ],
)
def test_reject_unalignable_output(value: Any, rows: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _output(value, rows)


def _payload(
    pipeline: Any, columns: list[str] | None = None
) -> tuple[Any, Any, list[str], tuple[int, ...], tuple[int, ...]]:
    inputs = CONTROL.build(0, "pandas")
    return (
        inputs.data,
        pipeline,
        ["x"] if columns is None else columns,
        tuple(range(12)),
        tuple(range(12, 24)),
    )


class CloneIdentity(TransformerMixin, BaseEstimator):
    def __sklearn_clone__(self) -> CloneIdentity:
        return self

    def fit(self, X: Any, y: Any = None) -> CloneIdentity:
        raise AssertionError("invalid clone should not be fitted")

    def transform(self, X: Any) -> Any:
        return X


class CloneFailure(CloneIdentity):
    def __sklearn_clone__(self) -> CloneIdentity:
        raise TypeError("cannot clone")


@pytest.mark.parametrize("pipeline", [object(), CloneIdentity(), CloneFailure()])
def test_reject_unsupported_worker_estimators(pipeline: Any) -> None:
    assert "unsupported" in _refit_outputs(_payload(pipeline))


def test_worker_feature_contract_and_invalid_output() -> None:
    fitted = StandardScaler().fit(np.ones((12, 2)))
    assert "fit" in _refit_outputs(_payload(fitted))["invalid"]
    assert "columns" in _refit_outputs(_payload(fitted, []))["invalid"]
    named = StandardScaler().fit(pd.DataFrame({"other": np.ones(12)}))
    assert "columns" in _refit_outputs(_payload(named))["invalid"]
    invalid = FunctionTransformer(lambda x: x[:, :0]).fit(np.ones((12, 1)))
    assert "at least one column" in _refit_outputs(_payload(invalid))["invalid"]


def test_worker_outputs_use_actual_pipeline_without_refitting_it() -> None:
    fitted = LEAK.build(0, "pandas").kwargs["pipeline"]
    before = fitted.named_steps["scaler"].mean_.copy()
    result = _refit_outputs(_payload(fitted))
    user, train, all_data = result["outputs"]
    assert _same_output(user, all_data)
    assert not _same_output(user, train)
    assert result["step_evidence"]["first_differing_step"] == "scaler"
    np.testing.assert_array_equal(fitted.named_steps["scaler"].mean_, before)
