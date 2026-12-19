"""LK102 imputation, multi-step attribution and awkward fit contracts."""

from __future__ import annotations

from typing import Any

import narwhals as nw
import numpy as np
import pytest
from benchmarks.recipes.lk102 import CONTROL, IMPUTER_CONTROL, IMPUTER_LEAK
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

import chrona
from chrona.report import Reason, Verdict


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("case", [IMPUTER_LEAK, IMPUTER_CONTROL], ids=lambda case: case.id)
def test_imputer_recipe(backend: str, case: Any) -> None:
    inputs = case.build(0, backend)
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])
    assert report.overall is case.expected
    if case.expected is Verdict.LEAK:
        evidence = report.findings[0].evidence
        assert evidence is not None
        assert evidence.details["first_differing_step"] == "imputer"
        assert evidence.details["test_position"] == 15


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("leak", [False, True])
def test_only_scaler_leaks_in_two_step_pipeline(backend: str, leak: bool) -> None:
    inputs = CONTROL.build(0, backend)
    # Train and test have equal observed means but different variances.
    # Imputer refits therefore match while scaler refits differ.
    values = np.array([-1.0, 1.0, np.nan] * 4 + [-10.0, 10.0, np.nan] * 4).reshape(-1, 1)
    data = (
        nw.from_native(inputs.data)
        .with_columns(
            nw.new_series("x", values[:, 0], backend=nw.from_native(inputs.data).implementation)
        )
        .to_native()
    )
    imputer = SimpleImputer(strategy="mean").fit(values[:12])
    scaler = StandardScaler().fit(imputer.transform(values if leak else values[:12]))
    pipeline = Pipeline([("imputer", imputer), ("scaler", scaler)])
    inputs.kwargs["pipeline"] = pipeline
    report = chrona.audit(data, **inputs.kwargs, detectors=["LK102"])
    assert report.overall is (Verdict.LEAK if leak else Verdict.CLEAR)
    if leak:
        evidence = report.findings[0].evidence
        assert evidence is not None
        assert evidence.details["step_names"] == ["imputer", "scaler"]
        assert evidence.details["first_differing_step"] == "scaler"
        assert evidence.details["first_differing_step_matches_all_data"] is True


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_first_differing_step_can_be_upstream(backend: str) -> None:
    inputs = IMPUTER_LEAK.build(0, backend)
    x = np.asarray(inputs.data["x"], dtype=float).reshape(-1, 1)
    inputs.kwargs["pipeline"] = Pipeline(
        [
            ("imputer", SimpleImputer()),
            ("scaler", StandardScaler()),
        ]
    ).fit(x)
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])
    assert report.overall is Verdict.LEAK
    evidence = report.findings[0].evidence
    assert evidence is not None
    assert evidence.details["first_differing_step"] == "imputer"
    assert evidence.details["first_differing_step_matches_all_data"] is True


class RandomOffset(TransformerMixin, BaseEstimator):
    def __init__(self, random_state: int | None = None) -> None:
        self.random_state = random_state

    def fit(self, X: Any, y: Any = None) -> RandomOffset:
        self.offset_ = (
            float(np.asarray(X).mean()) + np.random.default_rng(self.random_state).normal()
        )
        return self

    def transform(self, X: Any) -> Any:
        return np.asarray(X) + self.offset_


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("random_state", [None, 42])
def test_seeded_and_unseeded_transformer(backend: str, random_state: int | None) -> None:
    inputs = CONTROL.build(0, backend)
    values = np.asarray(inputs.data["x"], dtype=float).reshape(-1, 1)
    inputs.kwargs["pipeline"] = RandomOffset(random_state=random_state).fit(values[:12])
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"])
    if random_state is None:
        assert report.overall is Verdict.UNDETERMINED
        assert report.findings[0].reason is Reason.NONDETERMINISTIC_CODE
    else:
        assert report.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("leak", [False, True])
def test_unsorted_rows_and_single_test_position(backend: str, leak: bool) -> None:
    inputs = CONTROL.build(0, backend)
    data = nw.from_native(inputs.data).sort("t", descending=True).to_native()
    values = np.asarray(data["x"], dtype=float).reshape(-1, 1)
    train, test = tuple(range(23, 0, -1)), (0,)
    fitted = StandardScaler().fit(values if leak else values[list(train)])
    inputs.kwargs.update(split=(train, test), pipeline=fitted)
    report = chrona.audit(data, **inputs.kwargs, detectors=["LK102"])
    assert report.overall is (Verdict.LEAK if leak else Verdict.CLEAR)
    if leak:
        evidence = report.findings[0].evidence
        assert evidence is not None and evidence.details["test_position"] == 0


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("different_width", [False, True])
def test_sparse_categorical_output(backend: str, different_width: bool) -> None:
    from sklearn.preprocessing import OneHotEncoder

    inputs = CONTROL.build(0, backend)
    values = np.array(["a", "b"] * 6 + ["a", "c" if different_width else "b"] * 6)
    native = nw.from_native(inputs.data)
    data = native.with_columns(
        nw.new_series("x", values, backend=native.implementation)
    ).to_native()
    inputs.kwargs["pipeline"] = OneHotEncoder(handle_unknown="ignore").fit(values.reshape(-1, 1))
    finding = chrona.audit(data, **inputs.kwargs, detectors=["LK102"]).findings[0]
    if different_width:
        assert finding.verdict is Verdict.UNDETERMINED
        assert finding.reason is Reason.ROWS_NOT_ALIGNABLE
    else:
        assert finding.verdict is Verdict.CLEAR


class DictFeature(TransformerMixin, BaseEstimator):
    def fit(self, X: Any, y: Any = None) -> DictFeature:
        self.mean_ = float(np.asarray(X).mean())
        return self

    def transform(self, X: Any) -> Any:
        return [{"value": float(row[0]) - self.mean_} for row in X]


class ExtractValue(TransformerMixin, BaseEstimator):
    def fit(self, X: Any, y: Any = None) -> ExtractValue:
        self.fitted_ = True
        return self

    def transform(self, X: Any) -> Any:
        return np.array([[item["value"]] for item in X])


def test_incomparable_intermediate_preserves_full_proof() -> None:
    inputs = CONTROL.build(0, "pandas")
    x = np.asarray(inputs.data["x"], dtype=float).reshape(-1, 1)
    fitted = Pipeline([("mapping", DictFeature()), ("extract", ExtractValue())]).fit(x)
    inputs.kwargs["pipeline"] = fitted
    finding = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"]).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["first_differing_step"] is None
    assert "unsupported scalar" in finding.evidence.details["step_attribution_error"]


def test_passthrough_prefix_does_not_hide_scaler_attribution() -> None:
    inputs = CONTROL.build(0, "pandas")
    x = np.asarray(inputs.data["x"], dtype=float).reshape(-1, 1)
    inputs.kwargs["pipeline"] = Pipeline(
        [("identity", "passthrough"), ("scaler", StandardScaler())]
    ).fit(x)
    finding = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"]).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["first_differing_step"] == "scaler"


class FeatureOffset(TransformerMixin, BaseEstimator):
    def fit(self, X: Any, y: Any = None) -> FeatureOffset:
        self.offset_ = float(np.asarray(X).mean())
        return self

    def transform(self, X: Any) -> Any:
        values = np.asarray(X)
        return np.column_stack((values, values + self.offset_))


def test_prefix_difference_need_not_match_all_data() -> None:
    from sklearn.preprocessing import FunctionTransformer

    inputs = CONTROL.build(0, "pandas")
    x = np.asarray(inputs.data["x"], dtype=float).reshape(-1, 1)
    offset = FeatureOffset().fit(x[:6])
    select = FunctionTransformer(lambda values: values[:, :1]).fit(offset.transform(x[:12]))
    scaler = StandardScaler().fit(x)
    inputs.kwargs["pipeline"] = Pipeline(
        [("offset", offset), ("select", select), ("scaler", scaler)]
    )
    finding = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK102"]).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["first_differing_step"] == "offset"
    assert finding.evidence.details["first_differing_step_matches_all_data"] is False


def test_array_input_is_out_of_scope() -> None:
    data = np.column_stack((np.arange(12), np.arange(12), np.arange(12)))
    fitted = StandardScaler().fit(data[:6, 2:])
    finding = chrona.audit(
        data,
        target="c1",
        time="c0",
        split=(range(6), range(6, 12)),
        pipeline=fitted,
        detectors=["LK102"],
    ).findings[0]
    assert finding.verdict is Verdict.OUT_OF_SCOPE
    assert finding.reason is Reason.BACKEND_UNSUPPORTED
