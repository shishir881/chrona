"""LK103 unpublished-window proof, explicit semantics and failure contracts."""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any

import narwhals as nw
import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk103 import ALL_CASES, ORIGIN_CONTROL, ORIGIN_LEAK, TARGET_LEAK

import chrona
from chrona.backends.frames import Frame
from chrona.report import Reason, Verdict


def _audit(backend: str = "pandas", **kwargs: Any) -> chrona.AuditReport:
    inputs = ORIGIN_LEAK.build(0, backend)
    data = kwargs.pop("data", inputs.data)
    inputs.kwargs.update(kwargs)
    return chrona.audit(data, **inputs.kwargs, detectors=["LK103"])


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("case", ALL_CASES, ids=lambda case: case.id)
def test_publication_recipe(backend: str, case: Any) -> None:
    inputs = case.build(0, backend)
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"])
    assert report.overall is case.expected
    assert (
        report.to_json()
        == chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"]).to_json()
    )
    if case.expected is Verdict.LEAK:
        evidence = report.findings[0].evidence
        assert evidence is not None
        details = evidence.details
        assert details["column"] == "x"
        assert details["feature"] == "feature"
        assert details["declared_lag"] == "6:00:00"
        assert details["required_lag"] == ("9:00:00" if "target" in case.id else "6:00:00")
        assert details["n_compared"] >= 1


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_daily_target_horizon_is_time_based(backend: str) -> None:
    assert TARGET_LEAK.build_regime is not None
    inputs = TARGET_LEAK.build_regime(0, backend, Regime(24, "D", "single"))
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"])
    assert report.overall is Verdict.LEAK
    evidence = report.findings[0].evidence
    assert evidence is not None
    assert evidence.details["required_lag"] == "24 days, 6:00:00"


def test_missing_explicit_semantics_skips_lk103() -> None:
    inputs = ORIGIN_CONTROL.build(0, "pandas")
    inputs.kwargs.pop("row_semantics")
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"])
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.LAG_UNRESOLVABLE
    assert report.scope["detectors_skipped"] == ["LK103"]


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"availability_lags": {}}, Reason.LAG_UNRESOLVABLE),
        ({"availability_lags": {"missing": "6h"}}, Reason.LAG_UNRESOLVABLE),
        ({"availability_lags": {"t": "6h"}}, Reason.LAG_UNRESOLVABLE),
        ({"availability_lags": {"x": timedelta(hours=-1)}}, Reason.LAG_UNRESOLVABLE),
        ({"availability_lags": {"x": float("inf")}}, Reason.LAG_UNRESOLVABLE),
        ({"availability_lags": {"x": "0h"}}, Reason.NOT_APPLICABLE),
        ({"transform_fn": None}, Reason.NO_TRANSFORM_FN),
        ({"time_budget_s": 0}, Reason.CODE_TIMEOUT),
    ],
)
def test_context_failures(kwargs: dict[str, Any], reason: Reason) -> None:
    finding = _audit(**kwargs).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is reason


def test_non_datetime_axis_is_unresolvable() -> None:
    inputs = ORIGIN_LEAK.build(0, "pandas")
    data = nw.from_native(inputs.data).with_columns(nw.col("x").alias("t")).to_native()
    finding = _audit(data=data).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.LAG_UNRESOLVABLE


def test_irregular_target_cadence_is_unresolvable() -> None:
    inputs = TARGET_LEAK.build(0, "pandas")
    data = Frame(inputs.data).take([0, 2, 3, 4, 5]).to_native()
    finding = _audit(data=data, row_semantics="target").findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.LAG_UNRESOLVABLE


def shifted_keys(data: Any) -> Any:
    return nw.from_native(data).with_columns(nw.col("t") + timedelta(days=30)).to_native()


def crashing(data: Any) -> Any:
    raise RuntimeError("transform failed")


def altered_only_randomness(data: Any) -> Any:
    frame = nw.from_native(data)
    x = frame.get_column("x").to_list()
    offset = 0 if x == list(map(float, range(len(x)))) else time.time_ns()
    return frame.select("entity", "t", (nw.col("x") + offset).alias("feature")).to_native()


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "transform,reason",
    [
        (shifted_keys, Reason.ROWS_NOT_ALIGNABLE),
        (crashing, Reason.CODE_CRASHED),
        (altered_only_randomness, Reason.NONDETERMINISTIC_CODE),
    ],
)
def test_transform_failures(backend: str, transform: Any, reason: Reason) -> None:
    finding = _audit(backend, transform_fn=transform).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is reason


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_all_missing_window_cannot_clear(backend: str) -> None:
    inputs = ORIGIN_LEAK.build(0, backend)
    data = nw.from_native(inputs.data).with_columns(nw.lit(float("nan")).alias("x")).to_native()
    finding = _audit(backend, data=data).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NOT_APPLICABLE


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_alter_rows_only_changes_requested_positions(backend: str) -> None:
    inputs = ORIGIN_LEAK.build(0, backend)
    frame = Frame(inputs.data)
    before = frame.column("x")
    after = frame.alter_rows([3, 5], ["x"], "flip", 0)
    assert [
        i for i, (a, b) in enumerate(zip(before, after.column("x"), strict=True)) if a != b
    ] == [3, 5]
    assert frame.column("x") == before
    assert frame.column("t") == after.column("t")


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_panel_windows_share_trials_and_compare_every_sampled_entity(backend: str) -> None:
    assert ORIGIN_CONTROL.build_regime is not None
    inputs = ORIGIN_CONTROL.build_regime(0, backend, Regime(1, "h", "ten"))
    finding = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"]).findings[0]
    assert finding.verdict is Verdict.CLEAR
    assert finding.message is not None
    assert "3 sampled windows" in finding.message
    assert "90 effective comparisons" in finding.message


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_long_daily_panel_target_control(backend: str) -> None:
    from benchmarks.recipes.lk103 import TARGET_CONTROL

    assert TARGET_CONTROL.build_regime is not None
    inputs = TARGET_CONTROL.build_regime(0, backend, Regime(24, "D", "ten"))
    assert chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK103"]).overall is Verdict.CLEAR


def unrelated_feature(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t", nw.col("y").alias("feature")).to_native()


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_only_declared_column_is_altered(backend: str) -> None:
    assert _audit(backend, transform_fn=unrelated_feature).overall is Verdict.CLEAR


def dtype_feature(data: Any) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", nw.lit(str(frame.schema["x"])).alias("feature")).to_native()


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_dtype_only_feature_does_not_prove_publication_leak(backend: str) -> None:
    inputs = ORIGIN_LEAK.build(0, backend)
    data = nw.from_native(inputs.data).with_columns(nw.col("x").cast(nw.Int64)).to_native()
    assert _audit(backend, data=data, transform_fn=dtype_feature).overall is Verdict.CLEAR
