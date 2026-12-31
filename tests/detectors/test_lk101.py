"""LK101 unit tests: perturbation proofs, controls, and failure modes."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore
from chrona.detectors import lk101_lookahead as lk101_module
from chrona.detectors.lk101_lookahead import LookaheadDetector
from chrona.perturb import DepthProbeError, DepthResult
from chrona.report import Reason, Verdict

START = datetime(2024, 1, 1)
BACKENDS = ("pandas", "polars")


def _frame(
    backend: str,
    *,
    rows: int = 8,
    entities: tuple[str, ...] = ("A",),
    times: list[Any] | None = None,
) -> Any:
    stamps = [START + timedelta(hours=index) for index in range(rows)] if times is None else times
    data: dict[str, list[Any]] = {
        "entity": [entities[index % len(entities)] for index in range(rows)],
        "t": stamps,
        "x": [float(index) for index in range(rows)],
        "y": [float((index * 7) % 11) for index in range(rows)],
    }
    if backend == "pandas":
        return pd.DataFrame(data)
    return pl.DataFrame(data)


def _select_feature(data: Any, feature: nw.Expr) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def lead_shift(data: Any) -> Any:
    return _select_feature(data, nw.col("x").shift(-1).over("entity"))


def lag_shift(data: Any) -> Any:
    return _select_feature(data, nw.col("x").shift(1).over("entity"))


def centered_rolling(data: Any) -> Any:
    return _select_feature(
        data,
        nw.col("x").rolling_mean(window_size=5, min_samples=1, center=True),
    )


def trailing_rolling(data: Any) -> Any:
    return _select_feature(
        data,
        nw.col("x").rolling_mean(window_size=5, min_samples=1, center=False),
    )


def global_mean(data: Any) -> Any:
    x = nw.col("x")
    return _select_feature(data, x - x.mean())


def causal_mean(data: Any) -> Any:
    x = nw.col("x")
    return _select_feature(data, x - x.cum_sum() / x.cum_count())


def drop_last_row(data: Any) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", "x").head(frame.shape[0] - 1).to_native()


def feature_only(data: Any) -> Any:
    return nw.from_native(data).select(nw.col("x").alias("feature")).to_native()


def nondeterministic(data: Any) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", (nw.col("x") + time.time_ns()).alias("feature")).to_native()


def crash(data: Any) -> Any:
    raise RuntimeError(f"boom {type(data).__name__}")


def _audit(
    data: Any,
    transform_fn: Any,
    *,
    seed: int = 0,
    time_budget_s: float = 60.0,
) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        transform_fn=transform_fn,
        seed=seed,
        time_budget_s=time_budget_s,
        detectors=["LK101"],
    )


def _ctx(
    data: Any,
    *,
    transform_fn: Any = None,
    time_column: str = "t",
    entity: str | None = "entity",
) -> AuditContext:
    return AuditContext(
        frame=Frame(data),
        target="y",
        time=time_column,
        entity=entity,
        horizon=1,
        row_semantics="origin",
        goal="future_time",
        split=None,
        transform_fn=transform_fn,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=60.0,
        evidence=EvidenceStore(),
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_lead_shift_leaks_with_evidence(backend: str) -> None:
    report = _audit(_frame(backend), lead_shift)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.code == "LK101"
    assert finding.columns == ("feature",)
    assert finding.evidence is not None
    assert finding.evidence.kind == "perturbation"
    details = finding.evidence.details
    assert details["scope"] == "entity"
    assert details["entity"] == "A"
    assert details["column"] == "feature"
    assert details["first_ts"] == "2024-01-01T02:00:00"
    assert details["cutoff"] == "2024-01-01T02:00:00"
    assert details["mode"] in {"noise", "flip", "missing"}
    assert details["trials_planned"] == 17
    assert details["n_trials"] >= 1
    assert details["depth_k"] == 1
    assert details["depth_sampled"] is False
    assert details["depth_probes"] >= 1
    assert "depth_lower_bound" not in details
    assert report.scope["detectors_run"] == ["LK101"]
    assert report.scope["lookahead_depth"] == 1
    assert report.scope["depth_measured"] is True


@pytest.mark.parametrize("backend", BACKENDS)
def test_lag_shift_control_is_clear(backend: str) -> None:
    report = _audit(_frame(backend), lag_shift)

    assert report.overall is Verdict.CLEAR
    finding = report.findings[0]
    assert finding.code == "LK101"
    assert finding.reason is None
    assert finding.evidence is None
    assert finding.message is not None
    assert "cutoff(s)" in finding.message
    assert "perturbation trial(s)" in finding.message
    assert "CLEAR applies to the tested perturbations only" in finding.message
    assert report.scope["lookahead_coverage"] == {
        "eligible_boundaries": 7,
        "planned_boundaries": 7,
        "checked_boundaries": 7,
        "sampled": False,
        "planned_trials": 17,
        "runnable_trials": 17,
        "completed_trials": 17,
    }
    assert "lookahead_depth" not in report.scope
    assert report.scope["depth_measured"] is False


@pytest.mark.parametrize("backend", BACKENDS)
def test_isolated_large_move_is_audited_without_entity(backend: str) -> None:
    values = {
        "t": list(range(100)),
        "x": [float(i + (20 if i >= 41 else 0)) for i in range(100)],
        "y": [0.0] * 100,
    }
    data = pd.DataFrame(values) if backend == "pandas" else pl.DataFrame(values)

    def transform(frame: Any, shift: int) -> Any:
        x = nw.col("x")
        active = (x - x.shift(1)).abs() > 10
        return (
            nw.from_native(frame)
            .select("t", nw.when(active).then(x.shift(shift)).otherwise(x).alias("feature"))
            .to_native()
        )

    leak = chrona.audit(
        data,
        target="y",
        time="t",
        transform_fn=lambda frame: transform(frame, -1),
        detectors=["LK101"],
    )
    assert leak.overall is Verdict.LEAK, leak.to_text()
    evidence = leak.findings[0].evidence
    assert evidence is not None
    assert evidence.details["first_ts"] == evidence.details["cutoff"] == 41
    assert evidence.details["depth_k"] == 1
    control = chrona.audit(
        data,
        target="y",
        time="t",
        transform_fn=lambda frame: transform(frame, 1),
        detectors=["LK101"],
    )
    assert control.overall is Verdict.CLEAR, control.to_text()
    coverage = control.scope["lookahead_coverage"]
    assert isinstance(coverage, dict)
    assert coverage["sampled"] is True
    assert coverage["eligible_boundaries"] == 99
    assert coverage["checked_boundaries"] == coverage["planned_boundaries"] == 9


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("target_value", [0.0, 1.0])
def test_supplemental_noise_detects_zero_future_source(backend: str, target_value: float) -> None:
    values = {"t": list(range(8)), "x": [1.0] * 7 + [0.0], "y": [target_value] * 8}
    data = pd.DataFrame(values) if backend == "pandas" else pl.DataFrame(values)

    def transform(frame: Any) -> Any:
        x = nw.col("x")
        return (
            nw.from_native(frame)
            .select("t", nw.when(nw.col("t") == 6).then(x.shift(-1)).otherwise(x).alias("feature"))
            .to_native()
        )

    report = chrona.audit(data, target="y", time="t", transform_fn=transform, detectors=["LK101"])
    assert report.overall is Verdict.LEAK, report.to_text()
    evidence = report.findings[0].evidence
    assert evidence is not None
    assert evidence.details["first_ts"] == evidence.details["cutoff"] == 6
    assert evidence.details["mode"] == "noise"


def test_centered_rolling_window_leaks() -> None:
    report = _audit(_frame("pandas"), centered_rolling)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["first_ts"] == "2024-01-01T01:00:00"
    assert finding.evidence.details["cutoff"] == "2024-01-01T02:00:00"
    assert finding.evidence.details["depth_k"] == 2


def test_trailing_rolling_window_control_is_clear() -> None:
    report = _audit(_frame("pandas"), trailing_rolling)

    assert report.overall is Verdict.CLEAR


def test_global_mean_leaks() -> None:
    report = _audit(_frame("pandas"), global_mean)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["first_ts"] == "2024-01-01T00:00:00"
    assert finding.evidence.details["depth_k"] == 7


def test_causal_mean_control_is_clear() -> None:
    report = _audit(_frame("pandas"), causal_mean)

    assert report.overall is Verdict.CLEAR


def test_per_entity_cutoffs_report_the_affected_entity() -> None:
    report = _audit(_frame("pandas", rows=12, entities=("A", "B")), lead_shift)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["scope"] == "entity"
    assert details["entity"] == "A"
    assert details["first_ts"] == "2024-01-01T02:00:00"
    assert details["trials_planned"] == 26
    assert details["depth_k"] == 1


def test_output_row_count_must_match_the_input() -> None:
    report = _audit(_frame("pandas"), drop_last_row)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE
    assert finding.message is not None
    assert "expected 8" in finding.message


def test_output_must_carry_key_columns() -> None:
    report = _audit(_frame("pandas"), feature_only)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE
    assert finding.message is not None
    assert "missing key column(s)" in finding.message


def test_nondeterministic_transform_is_undetermined() -> None:
    report = _audit(_frame("pandas"), nondeterministic)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.NONDETERMINISTIC_CODE


def test_crashing_transform_is_undetermined() -> None:
    report = _audit(_frame("pandas"), crash)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.CODE_CRASHED
    assert finding.message is not None
    assert "RuntimeError" in finding.message


def test_zero_time_budget_is_undetermined() -> None:
    report = _audit(_frame("pandas"), lead_shift, time_budget_s=0)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.CODE_TIMEOUT
    assert finding.message is not None
    assert "budget exhausted" in finding.message


def test_detector_is_deterministic() -> None:
    frame = _frame("pandas")
    first = _audit(frame, lead_shift, seed=7)
    second = _audit(frame, lead_shift, seed=7)
    assert first.to_json() == second.to_json()


def test_defensive_missing_transform_fn() -> None:
    finding = LookaheadDetector().run(_ctx(_frame("pandas")))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_TRANSFORM_FN


def test_defensive_non_callable_transform_fn() -> None:
    finding = LookaheadDetector().run(_ctx(_frame("pandas"), transform_fn=42))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_TRANSFORM_FN


def test_defensive_missing_time_column() -> None:
    finding = LookaheadDetector().run(
        _ctx(_frame("pandas"), transform_fn=lead_shift, time_column="nope")
    )
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_TIME_COLUMN


def test_defensive_missing_entity_column() -> None:
    finding = LookaheadDetector().run(
        _ctx(_frame("pandas"), transform_fn=lead_shift, entity="nope")
    )
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_ENTITY_COLUMN


def test_defensive_non_orderable_time_column() -> None:
    frame = _frame("pandas")
    frame["t"] = ["a", "b", "c", "d", "e", "f", "g", "h"]
    finding = LookaheadDetector().run(_ctx(frame, transform_fn=lead_shift))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.TIME_NOT_ORDERABLE


def test_defensive_empty_frame() -> None:
    frame = _frame("pandas").iloc[0:0]
    finding = LookaheadDetector().run(_ctx(frame, transform_fn=lead_shift))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.EMPTY_FRAME


def test_no_valid_timestamps_is_undetermined() -> None:
    frame = _frame("pandas", rows=4)
    frame["t"] = pd.to_datetime([None] * 4)
    finding = LookaheadDetector().run(_ctx(frame, transform_fn=lead_shift))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT
    assert finding.message is not None
    assert "timestamp" in finding.message


def test_depth_measurement_failure_keeps_the_leak(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args: Any, **kwargs: Any) -> DepthResult:
        raise DepthProbeError("probe failed")

    monkeypatch.setattr(lk101_module, "measure_depth", fail)
    report = _audit(_frame("pandas"), lead_shift)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["depth_error"] == "probe failed"
    assert "lookahead_depth" not in report.scope
    assert report.scope["depth_measured"] is False


def test_sampled_depth_is_recorded_as_a_lower_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def sampled(*args: Any, **kwargs: Any) -> DepthResult:
        return DepthResult(depth=2, sampled=True, probes=3)

    monkeypatch.setattr(lk101_module, "measure_depth", sampled)
    report = _audit(_frame("pandas"), lead_shift)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["depth_k"] == 2
    assert details["depth_sampled"] is True
    assert details["depth_lower_bound"] == 2
    assert details["depth_probes"] == 3
    assert report.scope["lookahead_depth"] == 2


def test_no_future_times_records_depth_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lk101_module, "_future_times", lambda *args, **kwargs: ((), None))
    report = _audit(_frame("pandas"), lead_shift)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["depth_k"] == 0
    assert finding.evidence.details["depth_sampled"] is False
    assert report.scope["lookahead_depth"] == 0
    assert report.scope["depth_measured"] is True


def dtype_feature(data: Any) -> Any:
    frame = nw.from_native(data)
    return _select_feature(data, nw.lit(str(frame.schema["x"])))


@pytest.mark.parametrize("backend", BACKENDS)
def test_integer_dtype_is_not_a_lookahead_witness(backend: str) -> None:
    data = _frame(backend)
    if backend == "pandas":
        data["x"] = data["x"].astype("int64")
    else:
        data = data.with_columns(pl.col("x").cast(pl.Int64))
    assert _audit(data, dtype_feature).overall is Verdict.CLEAR
    assert _audit(data, lead_shift).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_nonempty_unalterable_windows_are_undetermined(backend: str) -> None:
    data = _frame(backend)
    if backend == "pandas":
        data[["x", "y"]] = float("nan")
    else:
        data = data.with_columns(pl.lit(float("nan")).alias("x"), pl.lit(float("nan")).alias("y"))
    report = _audit(data, lag_shift)
    assert report.overall is Verdict.UNDETERMINED


@pytest.mark.parametrize("backend", BACKENDS)
def test_ineffective_depth_probe_preserves_original_witness(
    backend: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = lk101_module.alter_at_cutoffs

    def ineffective_depth(*args: Any, **kwargs: Any) -> Any:
        trials = original(*args, **kwargs)
        if "modes" in kwargs:
            return tuple(replace(trial, changed_columns=()) for trial in trials)
        return trials

    monkeypatch.setattr(lk101_module, "alter_at_cutoffs", ineffective_depth)
    report = _audit(_frame(backend), lead_shift)
    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert "ineffective alterations" in finding.evidence.details["depth_error"]
    assert report.scope["depth_measured"] is False


@pytest.mark.parametrize("backend", BACKENDS)
def test_depth_probe_plan_does_not_depend_on_measured_worker_duration(
    backend: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = _frame(backend)
    original = lk101_module.run_deterministic

    def duration_override(duration: float) -> Any:
        def run(*args: Any, **kwargs: Any) -> Any:
            return replace(original(*args, **kwargs), duration_s=duration)

        return run

    monkeypatch.setattr(lk101_module, "run_deterministic", duration_override(0.01))
    fast = _audit(data, lead_shift)
    monkeypatch.setattr(lk101_module, "run_deterministic", duration_override(40.0))
    slow = _audit(data, lead_shift)
    assert fast.overall is slow.overall is Verdict.LEAK
    assert fast.to_json() == slow.to_json()


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("shift, expected", [(-1, Verdict.LEAK), (1, Verdict.CLEAR)])
def test_single_series_native_datetime_audit(backend: str, shift: int, expected: Verdict) -> None:
    data = nw.from_native(_frame(backend, rows=24)).select("t", "x", "y").to_native()

    def transform(frame: Any) -> Any:
        return (
            nw.from_native(frame).select("t", nw.col("x").shift(shift).alias("feature")).to_native()
        )

    report = chrona.audit(data, target="y", time="t", transform_fn=transform, detectors=["LK101"])
    assert report.overall is expected, report.to_text()
    if expected is Verdict.LEAK:
        assert report.scope["lookahead_depth"] == 1
        finding = report.findings[0]
        assert finding.evidence is not None
        assert finding.evidence.details["first_ts"] == "2024-01-01T06:00:00"
        assert finding.evidence.details["cutoff"] == "2024-01-01T06:00:00"


def _nanosecond_frame(backend: str, *, dense: bool) -> Any:
    base = pd.Timestamp(START).value
    ticks = [base + i * (1 if dense else 3_600_000_000_000) for i in range(24)]
    values = {"x": [float(i) for i in range(24)], "y": [float(i) for i in range(24)]}
    if backend == "pandas":
        return pd.DataFrame({"t": pd.to_datetime(ticks, unit="ns"), **values})
    return pl.DataFrame({"t": pl.Series(ticks).cast(pl.Datetime("ns")), **values})


def rewrite_time_keys(data: Any) -> Any:
    if type(data).__module__.split(".")[0] == "pandas":
        return data.assign(t=data.t + pd.Timedelta(1, unit="ns"), feature=data.x)[["t", "feature"]]
    return data.select(
        (pl.col("t") + pl.duration(nanoseconds=1)).alias("t"), pl.col("x").alias("feature")
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.filterwarnings("ignore:Discarding nonzero nanoseconds")
def test_one_nanosecond_output_key_rewrite_is_inconclusive(backend: str) -> None:
    report = chrona.audit(
        _nanosecond_frame(backend, dense=False),
        target="y",
        time="t",
        transform_fn=rewrite_time_keys,
        detectors=["LK101"],
    )
    assert report.overall is Verdict.UNDETERMINED, report.to_text()
    assert report.findings[0].reason is Reason.ROWS_NOT_ALIGNABLE


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("shift, expected", [(-1, Verdict.LEAK), (1, Verdict.CLEAR)])
@pytest.mark.filterwarnings("ignore:Discarding nonzero nanoseconds")
def test_distinct_nanosecond_origins_are_audited(
    backend: str, shift: int, expected: Verdict
) -> None:
    data = _nanosecond_frame(backend, dense=True)

    def transform(frame: Any) -> Any:
        return (
            nw.from_native(frame)
            .select("t", nw.col("x").shift(shift).alias("feature"))
            .sort("t", descending=True)
            .to_native()
        )

    report = chrona.audit(data, target="y", time="t", transform_fn=transform, detectors=["LK101"])
    assert report.overall is expected, report.to_text()
    if expected is Verdict.LEAK:
        evidence = report.findings[0].evidence
        assert evidence is not None
        assert evidence.details["cutoff"] == "2024-01-01T00:00:00.000000006"
        assert evidence.details["first_ts"] == "2024-01-01T00:00:00.000000006"
        assert evidence.details["depth_k"] == 1


@pytest.mark.parametrize("backend", BACKENDS)
def test_altered_run_cannot_rewrite_nanoscale_keys(backend: str) -> None:
    data = _nanosecond_frame(backend, dense=False)

    def transform(frame: Any) -> Any:
        wrapped = nw.from_native(frame)
        if wrapped.get_column("x").sum() != 276.0:
            return rewrite_time_keys(frame)
        return wrapped.select("t", nw.col("x").alias("feature")).to_native()

    report = chrona.audit(data, target="y", time="t", transform_fn=transform, detectors=["LK101"])
    assert report.overall is Verdict.UNDETERMINED, report.to_text()
    assert report.findings[0].reason is Reason.ROWS_NOT_ALIGNABLE


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("axis", ["aware", "duration"])
def test_precise_panel_cutoffs_and_depth(backend: str, axis: str) -> None:
    ticks = list(range(24)) * 2
    labels = ["A"] * 24 + ["B"] * 24
    columns = {"entity": labels, "x": [float(i) for i in range(48)], "y": [0.0] * 48}
    if backend == "pandas":
        times = (
            pd.to_timedelta(ticks, unit="ns")
            if axis == "duration"
            else pd.to_datetime([pd.Timestamp(START).value + i for i in ticks], unit="ns", utc=True)
        )
        data = pd.DataFrame({"t": times, **columns})
    else:
        times = (
            pl.Series(ticks).cast(pl.Duration("ns"))
            if axis == "duration"
            else pl.Series([pd.Timestamp(START).value + i for i in ticks]).cast(
                pl.Datetime("ns", "UTC")
            )
        )
        data = pl.DataFrame({"t": times, **columns})
    report = _audit(data, lead_shift)
    assert report.overall is Verdict.LEAK, report.to_text()
    evidence = report.findings[0].evidence
    assert evidence is not None
    assert evidence.details["depth_k"] == 1
    expected = "6ns" if axis == "duration" else "2024-01-01T00:00:00.000000006+00:00"
    assert evidence.details["cutoff"] == expected
    assert evidence.details["first_ts"] == expected
    assert len(evidence.details["entity_depths"]) == 2
    control = _audit(data, lag_shift)
    assert control.overall is Verdict.CLEAR, control.to_text()
