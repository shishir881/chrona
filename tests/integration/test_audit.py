"""End-to-end audit tests on both backends plus NumPy."""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
import pytest
from benchmarks.recipes.lk101 import lag_shift, lead_shift
from benchmarks.recipes.lk202 import CONTROL
from tests.conftest import (
    pandas_frame,
    pandas_marker_frame,
    polars_frame,
    polars_marker_frame,
)

import chrona
from chrona.report import Verdict


def identity(data: object) -> object:
    """Deterministic transform with no look-ahead, for end-to-end controls."""

    return data


@pytest.mark.parametrize(
    ("frame", "backend"),
    [
        (pandas_marker_frame(True), "pandas"),
        (polars_marker_frame(True), "polars"),
    ],
)
def test_leak_marker_is_detected(frame: object, backend: str, fake_detector: None) -> None:
    report = chrona.audit(frame, target="y", time="t", entity="entity")
    assert report.overall is Verdict.LEAK
    assert report.scope["backend"] == backend
    finding = report.findings[0]
    assert finding.code == "LK000"
    assert finding.evidence is not None
    assert finding.evidence.kind == "fixture"
    assert report.exit_code() == 1


@pytest.mark.parametrize(
    ("frame", "backend"),
    [
        (pandas_marker_frame(False), "pandas"),
        (polars_marker_frame(False), "polars"),
    ],
)
def test_control_is_clear(frame: object, backend: str) -> None:
    split = chrona.SplitIndices.from_positions(train=range(6), test=range(6, 12))
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        split=split,
        transform_fn=identity,
        detectors=["LK101", "LK201", "LK202"],
    )
    assert report.overall is Verdict.CLEAR
    assert report.scope["backend"] == backend
    assert report.exit_code() == 0


def test_pandas_and_polars_verdict_parity() -> None:
    leak = chrona.audit(pandas_marker_frame(True), target="y", time="t", entity="entity")
    leak_polars = chrona.audit(polars_marker_frame(True), target="y", time="t", entity="entity")
    assert leak.overall is leak_polars.overall
    control = chrona.audit(pandas_marker_frame(False), target="y", time="t", entity="entity")
    control_polars = chrona.audit(polars_marker_frame(False), target="y", time="t", entity="entity")
    assert control.overall is control_polars.overall


def test_json_is_byte_identical_across_runs() -> None:
    frame = pandas_marker_frame(True)
    first = chrona.audit(frame, target="y", time="t", entity="entity", seed=11)
    second = chrona.audit(frame, target="y", time="t", entity="entity", seed=11)
    assert first.to_json() == second.to_json()


def test_seed_is_recorded() -> None:
    report = chrona.audit(pandas_frame(), target="y", time="t", entity="entity", seed=99)
    assert report.scope["seed"] == 99


def test_split_is_recorded() -> None:
    split = chrona.SplitIndices.from_positions(train=[0, 1, 2, 3], test=[8, 9, 10, 11])
    report = chrona.audit(pandas_frame(), target="y", time="t", entity="entity", split=split)
    assert report.scope["split"] == {"train_rows": 4, "test_rows": 4}


def test_detector_subset(fake_detector: None) -> None:
    report = chrona.audit(
        pandas_frame(),
        target="y",
        time="t",
        entity="entity",
        detectors=["LK000"],
    )
    assert report.scope["detectors"] == ["LK000"]


def test_numpy_input_is_audited() -> None:
    times = np.array(
        [(datetime(2024, 1, 1) + timedelta(hours=index)).timestamp() for index in range(6)]
    )
    values = np.column_stack([times, np.arange(6, dtype=float)])
    split = chrona.SplitIndices.from_positions(train=range(3), test=range(3, 6))
    report = chrona.audit(
        values,
        target="c1",
        time="c0",
        split=split,
        transform_fn=identity,
        detectors=["LK101", "LK201", "LK202"],
    )
    assert report.scope["backend"] == "numpy"
    assert report.overall is Verdict.CLEAR


def test_usage_error_for_unknown_detector() -> None:
    with pytest.raises(ValueError):
        chrona.audit(
            pandas_frame(),
            target="y",
            time="t",
            detectors=["LK123"],
        )


def test_polars_lazyframe_is_accepted() -> None:
    report = chrona.audit(polars_frame().lazy(), target="y", time="t", entity="entity")
    assert report.scope["backend"] == "polars"


def test_evidence_measurements_are_exposed(monkeypatch: pytest.MonkeyPatch) -> None:
    from chrona import engine
    from chrona.context import AuditContext
    from chrona.report import Finding

    class Depth:
        code = "LK559"
        requires: frozenset[str] = frozenset()
        can_leak = True

        def run(self, ctx: AuditContext) -> Finding:
            ctx.evidence.set("lookahead_depth", 3)
            return Finding(code="LK559", verdict=Verdict.CLEAR, title="clear")

    monkeypatch.setattr(engine, "all_detectors", lambda: (Depth,))
    report = chrona.audit(pandas_frame(), target="y", time="t")
    assert report.scope["lookahead_depth"] == 3
    assert report.scope["depth_measured"] is True


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_measured_lookahead_depth_increases_required_gap(backend: str) -> None:
    inputs = CONTROL.build(0, backend)
    kwargs = inputs.kwargs

    gap_only = chrona.audit(inputs.data, **kwargs, detectors=["LK202"])
    assert gap_only.overall is Verdict.CLEAR
    assert gap_only.scope["depth_measured"] is False
    assert gap_only.findings[0].code == "LK202"
    assert "assumed 0" in (gap_only.findings[0].message or "")

    # Default dispatch must run the depth producer before its consumer.
    report = chrona.audit(inputs.data, **kwargs, transform_fn=lead_shift)
    run_codes = report.scope["detectors_run"]
    assert isinstance(run_codes, list)
    assert set(run_codes) == {"LK101", "LK201", "LK202", "LK203", "LK204", "LK205"}
    assert run_codes.index("LK101") < run_codes.index("LK202")
    assert report.scope["depth_measured"] is True
    assert report.scope["lookahead_depth"] == 1
    findings = {finding.code: finding for finding in report.findings}
    assert findings["LK201"].verdict is Verdict.CLEAR
    assert findings["LK205"].verdict is Verdict.UNDETERMINED
    assert findings["LK204"].verdict is Verdict.CLEAR
    assert findings["LK203"].verdict is Verdict.CLEAR
    assert findings["LK203"].evidence is not None
    assert findings["LK203"].evidence.details["overlap_count"] == 1
    lookahead = findings["LK101"]
    assert lookahead.verdict is Verdict.LEAK
    assert lookahead.evidence is not None
    assert lookahead.evidence.details["depth_k"] == 1
    assert lookahead.evidence.details["depth_sampled"] is False

    gap = findings["LK202"]
    assert gap.verdict is Verdict.LEAK
    assert gap.evidence is not None
    assert gap.evidence.kind == "split_gap"
    assert gap.evidence.details["depth_measured"] is True
    assert gap.evidence.details["depth"] == 1
    assert gap.evidence.details["horizon"] == 3
    assert gap.evidence.details["required_steps"] == 4
    assert gap.evidence.details["step"] == "1:00:00"
    assert gap.evidence.details["measured_gap"] == "3:00:00"
    assert gap.evidence.details["required_gap"] == "4:00:00"
    assert gap.evidence.details["train_time"] == "2024-01-01T11:00:00"
    assert gap.evidence.details["test_time"] == "2024-01-01T14:00:00"
    repeated = chrona.audit(inputs.data, **kwargs, transform_fn=lead_shift)
    assert report.to_json() == repeated.to_json()

    control = chrona.audit(
        inputs.data, **kwargs, transform_fn=lag_shift, detectors=["LK101", "LK201", "LK202"]
    )
    assert control.overall is Verdict.CLEAR
    assert control.scope["depth_measured"] is False
    assert all(finding.verdict is Verdict.CLEAR for finding in control.findings)


def test_default_audit_ignores_fake_leak_marker() -> None:
    report = chrona.audit(
        pandas_marker_frame(True),
        target="y",
        time="t",
        entity="entity",
        split=(range(6), range(6, 12)),
        transform_fn=identity,
        detectors=["LK101", "LK201", "LK202"],
    )
    assert report.overall is Verdict.CLEAR
    assert all(finding.code != "LK000" for finding in report.findings)
