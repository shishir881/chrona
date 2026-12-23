"""LK204 core proof, full-row identity and collision regressions."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore, SplitIndices
from chrona.detectors import lk204_duplicates as lk204
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, rows: list[tuple[Any, ...]]) -> Any:
    columns = ["t", "entity", "x", "y"]
    return (
        pd.DataFrame(rows, columns=columns)
        if backend == "pandas"
        else pl.DataFrame(rows, schema=columns, orient="row")
    )


def _audit(
    frame: Any, train: tuple[int, ...], test: tuple[int, ...], **kwargs: Any
) -> chrona.AuditReport:
    return chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        split=(train, test),
        detectors=["LK204"],
        **kwargs,
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_exact_duplicate_witness(backend: str) -> None:
    rows = [(0, "A", 2.0, 1), (1, "A", 3.0, 0), (0, "A", 2.0, 1)]
    frame = _frame(backend, rows)
    report = _audit(frame, (0, 1), (2,), seed=11)
    finding = report.findings[0]
    assert report.overall is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.kind == "exact_duplicates"
    assert finding.evidence.seed == 11
    assert finding.evidence.details["duplicate_count"] == 1
    assert finding.evidence.details["matched_test_rows"] == 1
    assert finding.evidence.details["count_is_lower_bound"] is False
    witnesses = finding.evidence.details["witnesses"]
    assert isinstance(witnesses, list)
    assert len(witnesses) == 1
    witness = witnesses[0]
    assert isinstance(witness, dict)
    assert witness["train_row"] == 0 and witness["test_row"] == 2
    assert finding.columns == ("t", "entity", "x", "y")
    assert _audit(frame, (0, 1), (2,), seed=11).to_json() == report.to_json()


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("column", range(4))
def test_each_column_must_match(backend: str, column: int) -> None:
    original = (0, "A", 2.0, 1)
    replacement = (1, "B", np.nextafter(2.0, 3.0), 0)
    changed = tuple(replacement[i] if i == column else original[i] for i in range(4))
    frame = _frame(backend, [original, changed])
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_hash_collision_is_not_duplicate_proof(
    backend: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lk204, "hash_encoded_values", lambda values: 0)
    frame = _frame(backend, [(0, "A", 1, 0), (0, "A", 2, 0), (0, "A", 2, 0)])
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    finding = _audit(frame, (0, 1), (2,)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["witnesses"] == [
        {"train_row": 1, "test_row": 2, "row_hash": "0000000000000000"}
    ]


@pytest.mark.parametrize("backend", BACKENDS)
def test_repetition_counts_and_sample_limit(backend: str) -> None:
    rows = [(i, "A", i, 0) for i in range(12)]
    frame = _frame(backend, rows + rows + rows)
    finding = _audit(frame, tuple(range(12)), tuple(range(12, 36))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["duplicate_count"] == 12
    assert finding.evidence.details["matched_test_rows"] == 24
    witnesses = finding.evidence.details["witnesses"]
    assert isinstance(witnesses, list) and len(witnesses) == 10


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_values_are_canonical_nulls(backend: str) -> None:
    frame = _frame(backend, [(0, "A", None, 0), (0, "A", float("nan"), 0)])
    assert _audit(frame, (0,), (1,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsupported_values_do_not_become_proof(backend: str) -> None:
    frame = _frame(backend, [(0, "A", [1], 0), (0, "A", [1], 0)])
    finding = _audit(frame, (0,), (1,)).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.UNHASHABLE_COLUMN
    assert finding.columns == ("x",)


@pytest.mark.parametrize("backend", BACKENDS)
def test_proven_duplicate_wins_over_unsupported_rows(backend: str) -> None:
    frame = _frame(backend, [(0, "A", 1, 0), (0, "A", 1, 0), (1, "A", 2, 0)])
    if backend == "pandas":
        frame["x"] = pd.Series([1, 1, [2]], dtype=object)
    else:
        frame = frame.with_columns(pl.Series("x", [1, 1, [2]], dtype=pl.Object))
    finding = _audit(frame, (0,), (1, 2)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["invalid_rows"] == 1
    assert finding.evidence.details["count_is_lower_bound"] is True
    assert _audit(frame, (0,), (1,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_nanosecond_timestamps_and_durations_are_exact(backend: str) -> None:
    ticks = [1_700_000_000_000_000_000, 1_700_000_000_000_000_001, 1_700_000_000_000_000_000]
    frame = _frame(backend, [(i, "A", 0, 0) for i in range(3)])
    if backend == "pandas":
        frame["t"] = pd.to_datetime(ticks, unit="ns")
        frame["x"] = pd.to_timedelta([1, 1, 2], unit="ns")
    else:
        frame = frame.with_columns(
            pl.Series("t", ticks).cast(pl.Datetime("ns")),
            pl.Series("x", [1, 1, 2]).cast(pl.Duration("ns")),
        )
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.CLEAR
    if backend == "pandas":
        frame["x"] = pd.to_timedelta([1, 1, 1], unit="ns")
    else:
        frame = frame.with_columns(pl.Series("x", [1, 1, 1]).cast(pl.Duration("ns")))
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


def test_hash_evidence_matches_across_backends() -> None:
    stamp = datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=5)))
    rows = [(stamp, "A", 2.0, 1)] * 2
    findings = [_audit(_frame(backend, rows), (0,), (1,)).findings[0] for backend in BACKENDS]
    assert findings[0].verdict is findings[1].verdict is Verdict.LEAK
    assert findings[0].evidence == findings[1].evidence


def test_mixed_scalar_types_are_distinct() -> None:
    frame = _frame("pandas", [(0, "A", 1, 0), (0, "A", 1, 0), (0, "A", 1, 0)])
    frame["x"] = pd.Series([1, 1.0, True], dtype=object)
    assert _audit(frame, (0,), (1, 2)).overall is Verdict.CLEAR


def test_numpy_foundation_duplicate_support() -> None:
    frame = np.array([[0.0, 1.0], [0.0, 1.0]])
    report = chrona.audit(frame, time="c0", target="c1", split=((0,), (1,)), detectors=["LK204"])
    assert report.overall is Verdict.LEAK


def test_missing_split_is_undetermined() -> None:
    report = chrona.audit(
        _frame("pandas", [(0, "A", 1, 0)]), target="y", time="t", detectors=["LK204"]
    )
    assert report.findings[0].reason is Reason.SPLIT_NOT_GIVEN


@pytest.mark.parametrize("backend", BACKENDS)
def test_unused_unsupported_row_does_not_block_clear(backend: str) -> None:
    frame = _frame(backend, [(0, "A", 1, 0), (1, "A", 1, 0), (2, "A", 1, 0)])
    if backend == "pandas":
        frame["x"] = pd.Series([1, 1, [1]], dtype=object)
    else:
        frame = frame.with_columns(pl.Series("x", [1, 1, [1]], dtype=pl.Object))
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert Frame(frame).height() == 3


@pytest.mark.parametrize("backend", BACKENDS)
def test_duplicates_within_one_partition_are_clear(backend: str) -> None:
    frame = _frame(backend, [(0, "A", 1, 0)] * 2 + [(1, "A", 1, 0)] * 2)
    assert _audit(frame, (0, 1), (2, 3)).overall is Verdict.CLEAR


def test_direct_split_validation() -> None:
    ctx = AuditContext(
        frame=Frame(_frame("pandas", [(0, "A", 1, 0), (1, "A", 1, 0)])),
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        goal="future_time",
        row_semantics="origin",
        split=None,
        transform_fn=None,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=30,
        evidence=EvidenceStore(),
    )
    detector = lk204.ExactDuplicateDetector()
    assert detector.run(ctx).reason is Reason.SPLIT_NOT_GIVEN
    for train, test in (((0, 0), (1,)), ((0,), (0,)), ((0,), (2,))):
        split = SplitIndices.from_positions(train, test)
        assert detector.run(replace(ctx, split=split)).reason is Reason.SPLIT_INVALID
