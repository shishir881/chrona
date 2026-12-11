"""Contract gate tests: invalid input becomes OUT_OF_SCOPE/UNDETERMINED, never CLEAR."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest

import chrona
from chrona import engine
from chrona.context import AuditContext, SplitIndices
from chrona.report import Finding, Reason, Verdict


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "t": pd.date_range("2024-01-01", periods=6, freq="h"),
            "y": [0.0, 1.0, 2.0, 3.0, 4.0, 5.0],
            "entity": ["A", "A", "A", "B", "B", "B"],
        }
    )


def _reasons(report: chrona.AuditReport) -> set[Reason]:
    return {finding.reason for finding in report.findings if finding.reason is not None}


def test_unsupported_input_type() -> None:
    report = chrona.audit([{"t": 1, "y": 2}], target="y", time="t")
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert _reasons(report) == {Reason.BACKEND_UNSUPPORTED}


def test_missing_time_column() -> None:
    report = chrona.audit(_frame(), target="y", time="nope")
    assert Reason.NO_TIME_COLUMN in _reasons(report)


def test_missing_target_column() -> None:
    report = chrona.audit(_frame(), target="nope", time="t")
    assert Reason.TARGET_MISSING in _reasons(report)


def test_non_orderable_time() -> None:
    frame = _frame()
    frame["t"] = ["a", "b", "c", "d", "e", "f"]
    report = chrona.audit(frame, target="y", time="t")
    assert Reason.TIME_NOT_ORDERABLE in _reasons(report)


def test_missing_entity_column() -> None:
    report = chrona.audit(_frame(), target="y", time="t", entity="nope")
    assert Reason.NO_ENTITY_COLUMN in _reasons(report)


def test_new_entities_requires_entity() -> None:
    report = chrona.audit(_frame(), target="y", time="t", goal="new_entities")
    assert Reason.NO_ENTITY_COLUMN in _reasons(report)


@pytest.mark.parametrize("horizon", [0, -1, 1.5, True])
def test_invalid_horizon(horizon: Any) -> None:
    report = chrona.audit(_frame(), target="y", time="t", horizon=horizon)
    assert Reason.HORIZON_INVALID in _reasons(report)


def test_invalid_goal() -> None:
    report = chrona.audit(_frame(), target="y", time="t", goal="sideways")  # type: ignore[arg-type]
    assert Reason.GOAL_NOT_GIVEN in _reasons(report)


def test_invalid_row_semantics() -> None:
    report = chrona.audit(_frame(), target="y", time="t", row_semantics="middle")  # type: ignore[arg-type]
    assert Reason.INVALID_ROW_SEMANTICS in _reasons(report)


def test_empty_frame() -> None:
    frame = _frame().iloc[0:0]
    report = chrona.audit(frame, target="y", time="t")
    assert Reason.EMPTY_FRAME in _reasons(report)


def test_non_callable_transform() -> None:
    report = chrona.audit(_frame(), target="y", time="t", transform_fn=42)
    assert Reason.NO_TRANSFORM_FN in _reasons(report)


def test_invalid_lag_is_undetermined() -> None:
    report = chrona.audit(
        _frame(),
        target="y",
        time="t",
        availability_lags={"y": "six hours"},
    )
    assert report.overall is Verdict.UNDETERMINED
    assert Reason.LAG_UNRESOLVABLE in _reasons(report)


def test_overlapping_split() -> None:
    split = SplitIndices((0, 1, 2), (2, 3))
    report = chrona.audit(_frame(), target="y", time="t", split=split)
    assert Reason.SPLIT_INVALID in _reasons(report)


def test_out_of_range_split() -> None:
    split = SplitIndices((0, 1), (99,))
    report = chrona.audit(_frame(), target="y", time="t", split=split)
    assert Reason.SPLIT_INVALID in _reasons(report)


def test_duplicate_split_positions() -> None:
    split = SplitIndices((0, 0, 1), (2,))
    report = chrona.audit(_frame(), target="y", time="t", split=split)
    assert Reason.SPLIT_INVALID in _reasons(report)


def test_invalid_split_pair_returns_report_not_exception() -> None:
    report = chrona.audit(_frame(), target="y", time="t", split=([], []))
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert Reason.SPLIT_INVALID in _reasons(report)


def test_unknown_detector_raises() -> None:
    with pytest.raises(ValueError, match="unknown detector"):
        chrona.audit(_frame(), target="y", time="t", detectors=["LK999"])


def test_missing_requires_becomes_undetermined(monkeypatch: pytest.MonkeyPatch) -> None:
    class NeedsSplit:
        code = "LK555"
        requires = frozenset({"split"})
        can_leak = True

        def run(self, ctx: AuditContext) -> Finding:  # pragma: no cover - not reached
            raise AssertionError("should not run")

    monkeypatch.setattr(engine, "all_detectors", lambda: (NeedsSplit,))
    report = chrona.audit(_frame(), target="y", time="t")
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.MISSING_CONTEXT


def test_detector_crash_becomes_undetermined(monkeypatch: pytest.MonkeyPatch) -> None:
    class Exploding:
        code = "LK556"
        requires: frozenset[str] = frozenset()
        can_leak = True

        def run(self, ctx: AuditContext) -> Finding:
            raise RuntimeError("boom")

    monkeypatch.setattr(engine, "all_detectors", lambda: (Exploding,))
    report = chrona.audit(_frame(), target="y", time="t")
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.INTERNAL_ERROR


def test_detector_mismatched_code_becomes_undetermined(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class WrongCode:
        code = "LK557"
        requires: frozenset[str] = frozenset()
        can_leak = True

        def run(self, ctx: AuditContext) -> Finding:
            return Finding(code="LK101", verdict=Verdict.CLEAR, title="wrong")

    monkeypatch.setattr(engine, "all_detectors", lambda: (WrongCode,))
    report = chrona.audit(_frame(), target="y", time="t")
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.INTERNAL_ERROR


def test_scope_records_run_and_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    class NeedsTransform:
        code = "LK558"
        requires = frozenset({"transform_fn"})
        can_leak = True

        def run(self, ctx: AuditContext) -> Finding:  # pragma: no cover
            return Finding(code="LK558", verdict=Verdict.CLEAR, title="clear")

    monkeypatch.setattr(engine, "all_detectors", lambda: (NeedsTransform,))
    report = chrona.audit(_frame(), target="y", time="t")
    assert report.scope["detectors_run"] == []
    assert report.scope["detectors_skipped"] == ["LK558"]
