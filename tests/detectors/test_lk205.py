"""LK205 core proofs, sampling, validity and isolated transform failures."""

from __future__ import annotations

import time
from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest
from benchmarks.base import Regime
from benchmarks.recipes.lk205 import ALL_CASES, FUTURE_LEAK, HOLDOUT_LEAK

import chrona
from chrona.backends.frames import Frame
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, *, entities: tuple[str, ...] = ("A", "B")) -> Any:
    rows = 8 * len(entities)
    data = {
        "entity": [entities[i % len(entities)] for i in range(rows)],
        "t": [i // len(entities) for i in range(rows)],
        "x": [float(i + 1) for i in range(rows)],
        "y": [float(i % 3) for i in range(rows)],
    }
    return pd.DataFrame(data) if backend == "pandas" else pl.DataFrame(data)


def _audit(frame: Any, transform: Any, **kwargs: Any) -> chrona.AuditReport:
    options = {
        "entity": "entity",
        "split": (tuple(range(len(frame) // 2)), tuple(range(len(frame) // 2, len(frame)))),
        **kwargs,
    }
    return chrona.audit(
        frame, target="y", time="t", transform_fn=transform, detectors=["LK205"], **options
    )


def identity(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t", "x").to_native()


def own_future(data: Any) -> Any:
    return (
        nw.from_native(data)
        .select("entity", "t", nw.col("x").shift(-1).over("entity").alias("feature"))
        .to_native()
    )


def dtype_only(data: Any) -> Any:
    frame = nw.from_native(data)
    return frame.select("entity", "t", nw.lit(str(frame.schema["x"])).alias("feature")).to_native()


def keys_only(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t").to_native()


def nondeterministic(data: Any) -> Any:
    return (
        nw.from_native(data)
        .select("entity", "t", nw.lit(time.time_ns()).alias("feature"))
        .to_native()
    )


def nondeterministic_after_alteration(data: Any) -> Any:
    frame = nw.from_native(data)
    value = time.time_ns() if frame.get_column("x").min() < 0 else 0
    return frame.select("entity", "t", nw.lit(value).alias("feature")).to_native()


def crashing(data: Any) -> Any:
    raise RuntimeError("transform failure")


def shifted_key(data: Any) -> Any:
    if isinstance(data, pd.DataFrame):
        result = data.copy()
        result["t"] = result["t"] + pd.Timedelta(1, unit="ns")
        return result
    return data.with_columns(pl.col("t") + pl.duration(nanoseconds=1))


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("case", ALL_CASES, ids=lambda case: case.id)
def test_recipe_verdict_and_evidence(backend: str, case: Any) -> None:
    inputs = case.build(0, backend)
    report = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK205"], seed=7)
    finding = report.findings[0]
    assert finding.verdict is case.expected
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["goal"] == inputs.kwargs["goal"]
    assert details["sampled"] is False
    if case.kind == "leak":
        assert finding.evidence.kind == "cross_entity_perturbation"
        assert details["source_entity"] != details["affected_entity"]
        assert details["before_key"] != details["after_key"]
        assert details["altered_columns"]
        if inputs.kwargs["goal"] == "new_entities":
            assert details["cutoff"] is None
            assert details["affected_row"] in inputs.kwargs["split"].train
            assert details["source_rows"] == 64
        else:
            assert details["cutoff"] is not None
    else:
        assert details["windows_completed"] == details["windows_planned"]
        assert details["n_compared"] > 0


@pytest.mark.parametrize("backend", BACKENDS)
def test_holdout_dependency_is_permitted_under_future_time(backend: str) -> None:
    inputs = HOLDOUT_LEAK.build(0, backend)
    report = chrona.audit(
        inputs.data, **{**inputs.kwargs, "goal": "future_time"}, detectors=["LK205"]
    )
    assert report.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_own_entity_future_is_not_cross_entity_leak(backend: str) -> None:
    assert _audit(_frame(backend), own_future).overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_sampling_is_deterministic_and_reports_coverage(backend: str) -> None:
    inputs = ALL_CASES[1].build_regime(0, backend, Regime(1, "h", "ten"))
    first = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK205"], seed=11)
    second = chrona.audit(inputs.data, **inputs.kwargs, detectors=["LK205"], seed=11)
    assert first.to_json() == second.to_json()
    finding = first.findings[0]
    assert finding.verdict is Verdict.CLEAR
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["eligible_pairs"] == 90
    assert details["sampled_pairs"] == 18
    assert details["sampled"] is True
    assert details["windows_planned"] == details["windows_completed"] == 6


@pytest.mark.parametrize("backend", BACKENDS)
def test_single_entity_is_undetermined(backend: str) -> None:
    finding = _audit(_frame(backend, entities=("A",)), identity).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NOT_APPLICABLE


@pytest.mark.parametrize("backend", BACKENDS)
def test_holdout_requires_disjoint_entity_ids(backend: str) -> None:
    finding = _audit(_frame(backend), identity, goal="new_entities").findings[0]
    assert finding.verdict is Verdict.UNDETERMINED


@pytest.mark.parametrize("backend", BACKENDS)
def test_dtype_only_transform_does_not_leak(backend: str) -> None:
    frame = _frame(backend)
    if backend == "pandas":
        frame["x"] = frame["x"].astype("int64")
    else:
        frame = frame.with_columns(pl.col("x").cast(pl.Int64))
    report = _audit(frame, dtype_only)
    assert report.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_nonempty_windows_without_effective_changes_are_undetermined(backend: str) -> None:
    frame = _frame(backend)
    if backend == "pandas":
        frame[["x", "y"]] = float("nan")
    else:
        frame = frame.with_columns(pl.lit(float("nan")).alias("x"), pl.lit(float("nan")).alias("y"))
    assert _audit(frame, identity).overall is Verdict.UNDETERMINED


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(
    "transform,reason",
    [
        (keys_only, Reason.ROWS_NOT_ALIGNABLE),
        (nondeterministic, Reason.NONDETERMINISTIC_CODE),
        (nondeterministic_after_alteration, Reason.NONDETERMINISTIC_CODE),
        (crashing, Reason.CODE_CRASHED),
    ],
)
def test_invalid_or_unreproducible_transform(backend: str, transform: Any, reason: Reason) -> None:
    finding = _audit(_frame(backend), transform).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is reason


@pytest.mark.parametrize("backend", BACKENDS)
def test_native_key_precision_is_validated(backend: str) -> None:
    frame = _frame(backend)
    ticks = [1_700_000_000_000_000_000 + i * 1_000_000_000 for i in Frame(frame).column("t")]
    if backend == "pandas":
        frame["t"] = pd.to_datetime(ticks, unit="ns")
    else:
        frame = frame.with_columns(pl.Series("t", ticks).cast(pl.Datetime("ns")))
    finding = _audit(frame, shifted_key).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_prerequisites_and_timeout(backend: str) -> None:
    frame = _frame(backend)
    assert _audit(frame, identity, split=None).findings[0].reason is Reason.SPLIT_NOT_GIVEN
    assert _audit(frame, None).findings[0].reason is Reason.NO_TRANSFORM_FN
    assert _audit(frame, identity, entity=None).findings[0].reason is Reason.NO_ENTITY_COLUMN
    assert _audit(frame, identity, time_budget_s=0.0).findings[0].reason is Reason.CODE_TIMEOUT


@pytest.mark.parametrize("backend", BACKENDS)
def test_submicrosecond_cutoffs_preserve_temporal_proofs(backend: str) -> None:
    frame = _frame(backend)
    ticks = [1_700_000_000_000_000_000 + i for i in Frame(frame).column("t")]
    if backend == "pandas":
        frame["t"] = pd.to_datetime(ticks, unit="ns")
    else:
        frame = frame.with_columns(pl.Series("t", ticks).cast(pl.Datetime("ns")))
    transform = FUTURE_LEAK.build(0, backend).kwargs["transform_fn"]
    finding = _audit(frame, transform).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["cutoff_key"] is not None
