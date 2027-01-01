"""LK201 unit tests: temporal order of a supplied split."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
import polars as pl
import pytest
from tests.conftest import pandas_frame, polars_frame

import chrona
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore, SplitIndices
from chrona.detectors.lk201_split_order import SplitOrderDetector
from chrona.report import Reason, Verdict

START = datetime(2024, 1, 1)
BACKENDS = ("pandas", "polars")


def _frame(backend: str, times: list[Any], entities: list[str]) -> Any:
    data: dict[str, list[Any]] = {
        "t": times,
        "y": [float(index) for index in range(len(times))],
        "entity": entities,
    }
    if backend == "pandas":
        return pd.DataFrame(data)
    return pl.DataFrame(data)


def _ctx(
    data: Any,
    *,
    time: str = "t",
    entity: str | None = "entity",
    goal: str = "future_time",
    split: SplitIndices | None = None,
) -> AuditContext:
    frame = data if hasattr(data, "schema") else Frame(data)
    return AuditContext(
        frame=frame,
        target="y",
        time=time,
        entity=entity,
        horizon=1,
        row_semantics="origin",
        goal=goal,  # type: ignore[arg-type]
        split=split,
        transform_fn=None,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=60.0,
        evidence=EvidenceStore(),
    )


def _audit(data: Any, split: SplitIndices, **kwargs: Any) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        split=split,
        detectors=["LK201"],
        **kwargs,
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_shuffled_split_leaks(backend: str) -> None:
    times = [START.replace(hour=index) for index in range(12)]
    frame = _frame(backend, times, ["A"] * 12)
    split = SplitIndices.from_positions(range(0, 12, 2), range(1, 12, 2))
    report = _audit(frame, split)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.code == "LK201"
    assert finding.evidence is not None
    assert finding.evidence.kind == "split_order"
    details = finding.evidence.details
    assert details["scope"] == "entity"
    assert details["entity"] == "A"
    assert details["violations"] == 1
    assert details["train_rows"] == 6
    assert details["test_rows"] == 6
    assert report.scope["detectors_run"] == ["LK201"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_chronological_split_is_clear(backend: str) -> None:
    frame = pandas_frame() if backend == "pandas" else polars_frame()
    split = SplitIndices.from_positions(range(6), range(6, 12))
    report = _audit(frame, split)

    assert report.overall is Verdict.CLEAR
    finding = report.findings[0]
    assert finding.code == "LK201"
    assert finding.evidence is None
    assert finding.message is not None and "checked 2 scope(s)" in finding.message


@pytest.mark.parametrize("backend", BACKENDS)
def test_global_scope_when_entity_is_absent(backend: str) -> None:
    frame = pandas_frame() if backend == "pandas" else polars_frame()
    split = SplitIndices.from_positions(range(0, 12, 2), range(1, 12, 2))
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        split=split,
        detectors=["LK201"],
    )
    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["scope"] == "global"
    assert "entity" not in finding.evidence.details


@pytest.mark.parametrize("backend", BACKENDS)
def test_new_entities_compares_globally(backend: str) -> None:
    frame = pandas_frame() if backend == "pandas" else polars_frame()
    # Entity A is train-only and entity B is test-only. Per-entity scopes would
    # be undecidable, so the detector must fall back to the global range.
    leak_split = SplitIndices.from_positions(range(0, 12, 2), range(1, 12, 2))
    leak = _audit(frame, leak_split, goal="new_entities")
    assert leak.overall is Verdict.LEAK
    assert leak.findings[0].evidence is not None
    assert leak.findings[0].evidence.details["scope"] == "global"

    control_split = SplitIndices.from_positions((0, 2, 4), (7, 9, 11))
    control = _audit(frame, control_split, goal="new_entities")
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_equal_timestamp_is_a_leak(backend: str) -> None:
    times = [START, START.replace(hour=1), START.replace(hour=1), START.replace(hour=2)]
    frame = _frame(backend, times, ["A"] * 4)
    # Rows 1 and 2 share 01:00, so the earliest test time equals the latest
    # train time: "not later" is a leak.
    split = SplitIndices.from_positions((0, 1), (2, 3))
    report = _audit(frame, split)

    assert report.overall is Verdict.LEAK
    assert report.findings[0].evidence is not None
    assert report.findings[0].evidence.details["train_time"] == "2024-01-01T01:00:00"
    assert report.findings[0].evidence.details["test_time"] == "2024-01-01T01:00:00"


def test_missing_split_is_undetermined() -> None:
    report = chrona.audit(
        pandas_frame(),
        target="y",
        time="t",
        entity="entity",
        detectors=["LK201"],
    )
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.MISSING_CONTEXT
    assert report.scope["detectors_skipped"] == ["LK201"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_timestamp_is_undetermined(backend: str) -> None:
    missing = pd.NaT if backend == "pandas" else None
    times = [START.replace(hour=index) for index in range(6)]
    times[4] = missing
    frame = _frame(backend, times, ["A"] * 6)
    split = SplitIndices.from_positions((0, 1, 2), (3, 4, 5))
    report = _audit(frame, split)

    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.TIES_UNORDERABLE


def test_test_only_entity_is_undetermined() -> None:
    frame = pandas_frame()
    # Entity A appears in train and test; entity B is test-only.
    split = SplitIndices.from_positions((0, 2), (6, 7, 9))
    report = _audit(frame, split, split_scope="entity")

    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.MISSING_CONTEXT
    assert report.findings[0].message is not None
    assert "B" in report.findings[0].message


def test_train_only_entity_is_ignored() -> None:
    frame = pandas_frame()
    # Entity A is shared; entity B is train-only, so only A is compared.
    split = SplitIndices.from_positions((0, 1, 2, 6), (8,))
    report = _audit(frame, split)

    assert report.overall is Verdict.CLEAR
    assert report.findings[0].message is not None
    assert "checked 1 scope(s)" in report.findings[0].message


@pytest.mark.parametrize("backend", BACKENDS)
def test_numeric_time_is_supported(backend: str) -> None:
    frame = _frame(backend, [0, 1, 2, 3], ["A"] * 4)
    split = SplitIndices.from_positions((0, 2), (1, 3))
    report = _audit(frame, split)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["train_time"] == 2
    assert finding.evidence.details["test_time"] == 1


def test_incomparable_times_are_undetermined() -> None:
    class IncomparableFrame:
        def columns(self) -> list[str]:
            return ["t"]

        def height(self) -> int:
            return 4

        def schema(self) -> dict[str, str]:
            return {"t": "datetime"}

        def column(self, name: str) -> list[Any]:
            assert name == "t"
            return [START, "not-a-time", START, START]

    split = SplitIndices.from_positions((0, 1), (2, 3))
    finding = SplitOrderDetector().run(_ctx(IncomparableFrame(), entity=None, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.TIES_UNORDERABLE


@pytest.mark.parametrize("backend", BACKENDS)
def test_proven_leak_wins_over_an_undecidable_scope(backend: str) -> None:
    missing = pd.NaT if backend == "pandas" else None
    times = [START.replace(hour=index) for index in range(8)]
    times[0] = missing
    frame = _frame(backend, times, ["A", "A", "A", "A", "B", "B", "B", "B"])
    # Entity A has a missing train timestamp; entity B is ordered but its test
    # window starts before its train window ends. A proof beats uncertainty.
    split = SplitIndices.from_positions((0, 2, 4, 6), (1, 3, 5, 7))
    report = _audit(frame, split, split_scope="entity")

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["entity"] == "B"


def test_detector_is_deterministic() -> None:
    frame = pandas_frame()
    split = SplitIndices.from_positions(range(0, 12, 2), range(1, 12, 2))
    first = _audit(frame, split)
    second = _audit(frame, split)
    assert first.to_json() == second.to_json()


def test_defensive_missing_time_column() -> None:
    finding = SplitOrderDetector().run(_ctx(pandas_frame(), time="nope"))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_TIME_COLUMN


def test_defensive_missing_split() -> None:
    finding = SplitOrderDetector().run(_ctx(pandas_frame()))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.SPLIT_NOT_GIVEN


def test_defensive_missing_entity_column() -> None:
    split = SplitIndices.from_positions((0,), (1,))
    finding = SplitOrderDetector().run(_ctx(pandas_frame(), entity="nope", split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_ENTITY_COLUMN


def test_defensive_non_orderable_time() -> None:
    frame = pandas_frame()
    frame["t"] = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l"]
    split = SplitIndices.from_positions((0,), (1,))
    finding = SplitOrderDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.TIME_NOT_ORDERABLE


def test_defensive_empty_frame() -> None:
    frame = pandas_frame().iloc[0:0]
    split = SplitIndices.from_positions((0,), (1,))
    finding = SplitOrderDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.EMPTY_FRAME


def test_defensive_out_of_range_split() -> None:
    frame = pandas_frame()
    split = SplitIndices.from_positions((0,), (99,))
    finding = SplitOrderDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.SPLIT_INVALID
