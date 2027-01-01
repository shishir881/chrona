"""LK202 unit tests: minimum train/test gap including measured look-ahead depth."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pandas as pd
import polars as pl
import pytest
from tests.conftest import pandas_frame

import chrona
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore, SplitIndices
from chrona.detectors.lk202_gap import GapDetector
from chrona.report import Reason, Verdict

START = datetime(2024, 1, 1)
BACKENDS = ("pandas", "polars")


def _hours(count: int, start: datetime = START) -> list[datetime]:
    return [start + timedelta(hours=index) for index in range(count)]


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
    horizon: int = 3,
    goal: str = "future_time",
    split: SplitIndices | None = None,
    depth: Any = None,
) -> AuditContext:
    frame = data if callable(getattr(data, "columns", None)) else Frame(data)
    store = EvidenceStore()
    if depth is not None:
        store.set("lookahead_depth", depth)
    return AuditContext(
        frame=frame,
        target="y",
        time=time,
        entity=entity,
        horizon=horizon,
        row_semantics="origin",
        goal=goal,  # type: ignore[arg-type]
        split=split,
        transform_fn=None,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=60.0,
        evidence=store,
    )


def _audit(
    data: Any,
    split: SplitIndices,
    *,
    horizon: int = 3,
    entity: str | None = "entity",
    **kwargs: Any,
) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity=entity,
        horizon=horizon,
        split=split,
        detectors=["LK202"],
        **kwargs,
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_short_gap_leaks(backend: str) -> None:
    frame = _frame(backend, _hours(24), ["A"] * 24)
    split = SplitIndices.from_positions(range(12), range(12, 24))
    report = _audit(frame, split)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.code == "LK202"
    assert finding.evidence is not None
    assert finding.evidence.kind == "split_gap"
    details = finding.evidence.details
    assert details["scope"] == "entity"
    assert details["entity"] == "A"
    assert details["train_time"] == "2024-01-01T11:00:00"
    assert details["test_time"] == "2024-01-01T12:00:00"
    assert details["measured_gap"] == "1:00:00"
    assert details["required_gap"] == "3:00:00"
    assert details["required_steps"] == 3
    assert details["horizon"] == 3
    assert details["depth"] == 0
    assert details["depth_measured"] is False
    assert details["step"] == "1:00:00"
    assert details["train_rows"] == 12
    assert details["test_rows"] == 12
    assert details["violations"] == 1
    assert finding.message is not None
    assert "not measured" in finding.message
    assert report.scope["depth_measured"] is False


@pytest.mark.parametrize("backend", BACKENDS)
def test_gap_equal_to_horizon_is_clear(backend: str) -> None:
    frame = _frame(backend, _hours(24), ["A"] * 24)
    split = SplitIndices.from_positions(range(12), range(14, 24))
    report = _audit(frame, split)

    assert report.overall is Verdict.CLEAR
    finding = report.findings[0]
    assert finding.code == "LK202"
    assert finding.evidence is None
    assert finding.message is not None
    assert "checked 1 scope(s)" in finding.message
    assert "3:00:00" in finding.message
    assert "not measured" in finding.message
    assert report.scope["depth_measured"] is False


@pytest.mark.parametrize("backend", BACKENDS)
def test_gap_greater_than_horizon_is_clear(backend: str) -> None:
    frame = _frame(backend, _hours(24), ["A"] * 24)
    split = SplitIndices.from_positions(range(12), range(15, 24))
    report = _audit(frame, split, horizon=2)

    assert report.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_depth_from_evidence_increases_required_gap(backend: str) -> None:
    frame = _frame(backend, _hours(24), ["A"] * 24)
    split = SplitIndices.from_positions(range(12), range(14, 24))
    # Gap 3h, horizon 1, measured depth 3 -> required 4h -> leak.
    finding = GapDetector().run(_ctx(frame, horizon=1, split=split, depth=3))

    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["measured_gap"] == "3:00:00"
    assert details["required_gap"] == "4:00:00"
    assert details["required_steps"] == 4
    assert details["horizon"] == 1
    assert details["depth"] == 3
    assert details["depth_measured"] is True
    assert finding.message is not None
    assert "depth 3" in finding.message
    assert "not measured" not in finding.message


def test_depth_from_evidence_with_sufficient_gap_is_clear() -> None:
    frame = _frame("pandas", _hours(28), ["A"] * 28)
    split = SplitIndices.from_positions(range(12), range(16, 28))
    # Gap 4h, horizon 1 + depth 3 = 4h -> equality is clear.
    finding = GapDetector().run(_ctx(frame, horizon=1, split=split, depth=3))

    assert finding.verdict is Verdict.CLEAR
    assert finding.message is not None
    assert "look-ahead depth 3 measured" in finding.message


@pytest.mark.parametrize("backend", BACKENDS)
def test_global_scope_when_entity_is_absent(backend: str) -> None:
    times = _hours(24)
    frame = _frame(backend, times, ["A" if index % 2 == 0 else "B" for index in range(24)])
    split = SplitIndices.from_positions(range(12), range(12, 24))
    report = _audit(frame, split, entity=None)

    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["scope"] == "global"
    assert "entity" not in finding.evidence.details


@pytest.mark.parametrize("backend", BACKENDS)
def test_new_entities_compares_globally(backend: str) -> None:
    times = _hours(12)
    entities = ["A" if index % 2 == 0 else "B" for index in range(12)]
    frame = _frame(backend, times, entities)

    leak = _audit(
        frame,
        SplitIndices.from_positions((0, 2, 4, 6), (7, 9, 11)),
        horizon=2,
        goal="new_entities",
    )
    assert leak.overall is Verdict.LEAK
    assert leak.findings[0].evidence is not None
    assert leak.findings[0].evidence.details["scope"] == "global"

    control = _audit(
        frame,
        SplitIndices.from_positions((0, 2, 4), (7, 9, 11)),
        horizon=3,
        goal="new_entities",
    )
    assert control.overall is Verdict.CLEAR


@pytest.mark.parametrize("backend", BACKENDS)
def test_per_entity_scope_uses_each_entity_gap(backend: str) -> None:
    times = _hours(6) + _hours(6)
    entities = ["A"] * 6 + ["B"] * 6
    frame = _frame(backend, times, entities)
    # Entity A: train 00-01, test 04-05 -> gap 3h (clear for horizon 3).
    # Entity B: train 00-01, test 03-05 -> gap 2h (leak).
    split = SplitIndices.from_positions((0, 1, 6, 7), (4, 5, 9, 11))
    finding = GapDetector().run(_ctx(frame, horizon=3, split=split))

    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["scope"] == "entity"
    assert details["entity"] == "B"
    assert details["measured_gap"] == "2:00:00"
    assert details["required_gap"] == "3:00:00"
    assert details["violations"] == 1


@pytest.mark.parametrize("backend", BACKENDS)
def test_gap_zero_at_equal_timestamp_leaks(backend: str) -> None:
    times = [
        START,
        START + timedelta(hours=1),
        START + timedelta(hours=1),
        START + timedelta(hours=2),
    ]
    frame = _frame(backend, times, ["A"] * 4)
    split = SplitIndices.from_positions((0, 1), (2, 3))
    report = _audit(frame, split, horizon=1)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["measured_gap"] == "0:00:00"
    assert finding.evidence.details["required_gap"] == "1:00:00"


@pytest.mark.parametrize("backend", BACKENDS)
def test_test_only_entity_is_undetermined(backend: str) -> None:
    # Include an unassigned observation so A meets the two-step horizon.
    offsets = [0, 1, 4, 5, 4, 5, 2]
    times = [START + timedelta(hours=value) for value in offsets]
    frame = _frame(backend, times, ["A", "A", "A", "A", "B", "B", "A"])
    split = SplitIndices.from_positions((0, 1), (2, 3, 4, 5))
    report = _audit(frame, split, split_scope="entity", horizon=2)

    assert report.overall is Verdict.UNDETERMINED
    finding = report.findings[0]
    assert finding.reason is Reason.MISSING_CONTEXT
    assert finding.message is not None
    assert "B" in finding.message


@pytest.mark.parametrize("backend", BACKENDS)
def test_train_only_entity_is_ignored(backend: str) -> None:
    offsets = [0, 1, 5, 6, 0, 1]
    times = [START + timedelta(hours=value) for value in offsets]
    frame = _frame(backend, times, ["A", "A", "A", "A", "B", "B"])
    split = SplitIndices.from_positions((0, 1, 4, 5), (2, 3))
    report = _audit(frame, split, horizon=1)

    assert report.overall is Verdict.CLEAR
    finding = report.findings[0]
    assert finding.message is not None
    assert "checked 1 scope(s)" in finding.message


@pytest.mark.parametrize("backend", BACKENDS)
def test_numeric_time_is_supported(backend: str) -> None:
    frame = _frame(backend, [0, 1, 2, 3, 4], ["A"] * 5)
    split = SplitIndices.from_positions((0, 1), (3, 4))

    leak = _audit(frame, split, horizon=3)
    assert leak.overall is Verdict.LEAK
    finding = leak.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["measured_gap"] == 2
    assert finding.evidence.details["required_gap"] == 3
    assert finding.evidence.details["step"] == 1

    control = _audit(frame, split, horizon=2)
    assert control.overall is Verdict.CLEAR


def test_frame_cadence_is_used_even_when_split_skips_rows() -> None:
    frame = _frame("pandas", _hours(10), ["A"] * 10)
    # Train 00:00, 02:00; test 04:00, 06:00. The full frame is hourly, so a
    # horizon of 2 is 2h and the 2h gap is clear. Using only split rows would
    # have inferred a 2h step and falsely demanded 4h.
    split = SplitIndices.from_positions((0, 2), (4, 6))
    report = _audit(frame, split, horizon=2)

    assert report.overall is Verdict.CLEAR


def test_duplicate_timestamps_do_not_shrink_the_step_to_zero() -> None:
    times = [
        START,
        START,
        START + timedelta(hours=1),
        START + timedelta(hours=2),
        START + timedelta(hours=3),
        START + timedelta(hours=4),
    ]
    frame = _frame("pandas", times, ["A"] * 6)
    split = SplitIndices.from_positions((0, 1, 2), (4, 5))
    report = _audit(frame, split, horizon=2)

    assert report.overall is Verdict.CLEAR


def test_missing_split_is_undetermined() -> None:
    report = chrona.audit(
        pandas_frame(),
        target="y",
        time="t",
        entity="entity",
        detectors=["LK202"],
    )
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.MISSING_CONTEXT
    assert report.scope["detectors_skipped"] == ["LK202"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_timestamp_is_undetermined(backend: str) -> None:
    missing = pd.NaT if backend == "pandas" else None
    times = _hours(6)
    times[4] = missing
    frame = _frame(backend, times, ["A"] * 6)
    split = SplitIndices.from_positions((0, 1, 2), (3, 4, 5))
    report = _audit(frame, split, horizon=1)

    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.TIES_UNORDERABLE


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
            return [START, "not-a-time", START + timedelta(hours=2), START + timedelta(hours=3)]

    split = SplitIndices.from_positions((0, 1), (2, 3))
    finding = GapDetector().run(_ctx(IncomparableFrame(), entity=None, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.TIES_UNORDERABLE


def test_cannot_infer_step_is_undetermined() -> None:
    frame = _frame("pandas", [START] * 4, ["A"] * 4)
    split = SplitIndices.from_positions((0, 1), (2, 3))
    report = _audit(frame, split, horizon=1)

    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.MISSING_CONTEXT
    assert report.findings[0].message is not None
    assert "time step" in report.findings[0].message


@pytest.mark.parametrize("backend", BACKENDS)
def test_proven_leak_wins_over_an_undecidable_scope(backend: str) -> None:
    missing = pd.NaT if backend == "pandas" else None
    times = _hours(8)
    times[0] = missing
    frame = _frame(backend, times, ["A", "A", "A", "A", "B", "B", "B", "B"])
    # Entity A has a missing timestamp. Entity B's earliest test (05:00) is
    # before its latest train (06:00), so the proof still wins.
    split = SplitIndices.from_positions((0, 2, 4, 6), (1, 3, 5, 7))
    report = _audit(frame, split, split_scope="entity", horizon=1)

    assert report.overall is Verdict.LEAK
    finding = report.findings[0]
    assert finding.evidence is not None
    assert finding.evidence.details["entity"] == "B"


def test_detector_is_deterministic() -> None:
    frame = _frame("pandas", _hours(24), ["A"] * 24)
    leak_split = SplitIndices.from_positions(range(12), range(12, 24))
    control_split = SplitIndices.from_positions(range(12), range(14, 24))
    assert _audit(frame, leak_split).to_json() == _audit(frame, leak_split).to_json()
    assert _audit(frame, control_split).to_json() == _audit(frame, control_split).to_json()


def test_defensive_missing_time_column() -> None:
    finding = GapDetector().run(_ctx(pandas_frame(), time="nope"))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_TIME_COLUMN


def test_defensive_missing_split() -> None:
    finding = GapDetector().run(_ctx(pandas_frame()))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.SPLIT_NOT_GIVEN


def test_defensive_missing_entity_column() -> None:
    split = SplitIndices.from_positions((0,), (1,))
    finding = GapDetector().run(_ctx(pandas_frame(), entity="nope", split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.NO_ENTITY_COLUMN


def test_defensive_non_orderable_time() -> None:
    frame = pandas_frame()
    frame["t"] = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l"]
    split = SplitIndices.from_positions((0,), (1,))
    finding = GapDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.TIME_NOT_ORDERABLE


def test_defensive_empty_frame() -> None:
    frame = pandas_frame().iloc[0:0]
    split = SplitIndices.from_positions((0,), (1,))
    finding = GapDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.EMPTY_FRAME


def test_defensive_out_of_range_split() -> None:
    frame = pandas_frame()
    split = SplitIndices.from_positions((0,), (99,))
    finding = GapDetector().run(_ctx(frame, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.SPLIT_INVALID


def test_defensive_invalid_horizon() -> None:
    frame = pandas_frame()
    split = SplitIndices.from_positions((0,), (1,))
    finding = GapDetector().run(_ctx(frame, horizon=0, split=split))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.HORIZON_INVALID


def test_defensive_invalid_stored_depth() -> None:
    frame = pandas_frame()
    split = SplitIndices.from_positions((0,), (1,))
    finding = GapDetector().run(_ctx(frame, split=split, depth="deep"))
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT
