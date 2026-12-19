"""Core LK102 three-way comparison and isolation contracts."""

from __future__ import annotations

import time
from typing import Any

import numpy as np
import pytest
from benchmarks.recipes.lk102 import CONTROL, LEAK
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.preprocessing import FunctionTransformer, StandardScaler

import chrona
from chrona.report import Reason, Verdict


class RandomTransformer(TransformerMixin, BaseEstimator):
    def fit(self, X: Any, y: Any = None) -> RandomTransformer:
        self.offset_ = time.time_ns()
        return self

    def transform(self, X: Any) -> Any:
        return np.asarray(X) + self.offset_


class CrashingTransformer(TransformerMixin, BaseEstimator):
    def fit(self, X: Any, y: Any = None) -> CrashingTransformer:
        self.fitted_ = True
        return self

    def transform(self, X: Any) -> Any:
        raise RuntimeError("transform failed")


def _audit(backend: str, pipeline: Any, **kwargs: Any) -> chrona.AuditReport:
    inputs = CONTROL.build(0, backend)
    inputs.kwargs.update(kwargs, pipeline=pipeline)
    return chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("case", [LEAK, CONTROL], ids=lambda case: case.id)
def test_recipe_fit_order(backend: str, case: Any) -> None:
    inputs = case.build(0, backend)
    first = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])
    second = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])
    assert first.overall is case.expected
    assert first.to_json() == second.to_json()
    if first.overall is Verdict.LEAK:
        evidence = first.findings[0].evidence
        assert evidence is not None
        assert evidence.kind == "refit_compare"
        assert evidence.details["user_hash"] == evidence.details["all_data_hash"]
        assert evidence.details["train_hash"] != evidence.details["user_hash"]
        assert evidence.details["test_position"] == 12


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_matches_neither_reference(backend: str) -> None:
    fitted = StandardScaler().fit(np.arange(6, dtype=float).reshape(-1, 1))
    finding = _audit(backend, fitted).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.FIT_SUBSET_UNKNOWN


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_identical_references_clear(backend: str) -> None:
    fitted = FunctionTransformer().fit(np.arange(12, dtype=float).reshape(-1, 1))
    assert _audit(backend, fitted).overall is Verdict.CLEAR


def test_missing_pipeline() -> None:
    finding = _audit("pandas", None).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_PIPELINE


def test_non_transformer_out_of_scope() -> None:
    assert _audit("pandas", object()).overall is Verdict.OUT_OF_SCOPE


def test_unfitted_pipeline_is_undetermined() -> None:
    finding = _audit("pandas", StandardScaler()).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.CODE_CRASHED


def test_random_refit_undetermined() -> None:
    fitted = RandomTransformer().fit(np.arange(12).reshape(-1, 1))
    finding = _audit("pandas", fitted).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NONDETERMINISTIC_CODE


def test_crashing_transform_undetermined() -> None:
    fitted = CrashingTransformer().fit(np.arange(12).reshape(-1, 1))
    finding = _audit("pandas", fitted).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.CODE_CRASHED


def test_time_budget() -> None:
    fitted = StandardScaler().fit(np.arange(12).reshape(-1, 1))
    finding = _audit("pandas", fitted, time_budget_s=0).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.CODE_TIMEOUT


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_named_input_feature_subset_and_user_state(backend: str) -> None:
    import narwhals as nw

    inputs = LEAK.build(0, backend)
    frame = nw.from_native(inputs.data).with_columns((nw.col("x") * 2).alias("unused"))
    fitted = StandardScaler().fit(frame.select("x").to_native())
    before = fitted.mean_.copy()
    inputs.kwargs["pipeline"] = fitted
    report = chrona.audit(frame.to_native(), **inputs.kwargs, detectors=["LK102"])
    assert report.overall is Verdict.LEAK
    assert report.findings[0].columns == ("x",)
    np.testing.assert_array_equal(fitted.mean_, before)
    evidence = report.findings[0].evidence
    assert evidence is not None
    assert len(evidence.details["user_hash"]) == 32


def test_all_data_reference_uses_only_split_union() -> None:
    inputs = LEAK.build(0, "pandas")
    # The fitted pipeline saw all 24 rows, whereas the declared split covers 20.
    inputs.kwargs["split"] = (range(12), range(12, 20))
    finding = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"]).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.FIT_SUBSET_UNKNOWN


def test_missing_split() -> None:
    fitted = StandardScaler().fit(np.arange(12).reshape(-1, 1))
    finding = _audit("pandas", fitted, split=None).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.SPLIT_NOT_GIVEN


def test_empty_transform_output_is_undetermined() -> None:
    fitted = FunctionTransformer(lambda x: x[:, :0]).fit(np.arange(12).reshape(-1, 1))
    finding = _audit("pandas", fitted).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE


def test_predictor_only_out_of_scope() -> None:
    from sklearn.linear_model import LinearRegression

    fitted = LinearRegression().fit(np.arange(12).reshape(-1, 1), np.arange(12))
    finding = _audit("pandas", fitted).findings[0]
    assert finding.verdict is Verdict.OUT_OF_SCOPE
    assert finding.reason is Reason.PIPELINE_UNSUPPORTED
