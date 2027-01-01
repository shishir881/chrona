"""Regression cases for the three Stage 1 correctness findings."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import narwhals as nw
import pytest
from benchmarks.base import synth_frame
from benchmarks.recipes.lk101 import lead_shift
from benchmarks.recipes.lk202 import CONTROL

import chrona
from chrona.report import Reason, Verdict


@pytest.fixture(params=["pandas", "polars"])
def backend(request: pytest.FixtureRequest) -> str:
    return request.param


def shifted_keys(data: Any) -> Any:
    return nw.from_native(data).with_columns(nw.col("t") + timedelta(days=30)).to_native()


def mixed_depths(data: Any) -> Any:
    frame = nw.from_native(data)
    x = nw.col("x")
    feature = (
        nw.when(nw.col("entity") == "A")
        .then(x.shift(-1).over("entity"))
        .otherwise(x.shift(-3).over("entity"))
    )
    return frame.select("entity", "t", feature.alias("feature")).to_native()


def test_lk101_rejects_shifted_output_keys(backend: str) -> None:
    report = chrona.audit(
        synth_frame(backend),
        target="y",
        time="t",
        entity="entity",
        transform_fn=shifted_keys,
        detectors=["LK101"],
    )
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.ROWS_NOT_ALIGNABLE


def test_lk202_runs_after_lk101_regardless_of_requested_order(backend: str) -> None:
    inputs = CONTROL.build(0, backend)
    forward = chrona.audit(
        inputs.data, **inputs.kwargs, transform_fn=lead_shift, detectors=["LK101", "LK202"]
    )
    reverse = chrona.audit(
        inputs.data, **inputs.kwargs, transform_fn=lead_shift, detectors=["LK202", "LK101"]
    )
    forward_gap = next(f for f in forward.findings if f.code == "LK202")
    reverse_gap = next(f for f in reverse.findings if f.code == "LK202")
    assert forward_gap.verdict is Verdict.LEAK
    assert reverse_gap.verdict is Verdict.LEAK
    assert reverse.scope["detectors_run"] == ["LK101", "LK202"]


def test_lk202_uses_maximum_depth_across_leaking_entities(backend: str) -> None:
    # Interleaved hourly rows make each entity's cadence two hours. Train ends
    # at entity step 5 and test begins at step 8, for a gap of three steps.
    # Horizon 1 plus A's depth 1 fits, but B's depth 3 requires four steps.
    frame = synth_frame(backend, rows=24, entities=("A", "B"))
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        split=(list(range(12)), list(range(16, 24))),
        split_scope="entity",
        transform_fn=mixed_depths,
        detectors=["LK101", "LK202"],
    )
    findings = {finding.code: finding for finding in report.findings}
    assert findings["LK101"].verdict is Verdict.LEAK
    assert (report.scope["lookahead_depth"], findings["LK202"].verdict) == (3, Verdict.LEAK)


def altered_only_randomness(data: Any) -> Any:
    import time

    frame = nw.from_native(data)
    x = frame.get_column("x").to_list()
    offset = 0 if x == list(map(float, range(len(x)))) else time.time_ns()
    return frame.select("entity", "t", (nw.col("x") + offset).alias("feature")).to_native()


def test_lk101_rejects_nondeterministic_altered_output(backend: str) -> None:
    report = chrona.audit(
        synth_frame(backend),
        target="y",
        time="t",
        entity="entity",
        transform_fn=altered_only_randomness,
        detectors=["LK101"],
    )
    assert report.overall is Verdict.UNDETERMINED
    assert report.findings[0].reason is Reason.NONDETERMINISTIC_CODE


def test_lk202_cannot_clear_when_only_a_depth_lower_bound_is_known(backend: str) -> None:
    data = synth_frame(backend)
    report = chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        split=(range(12), range(20, 24)),
        transform_fn=lead_shift,
        detectors=["LK101", "LK202"],
    )
    findings = {finding.code: finding for finding in report.findings}
    assert findings["LK101"].verdict is Verdict.LEAK
    assert findings["LK202"].verdict is Verdict.UNDETERMINED
    assert findings["LK202"].reason is Reason.DEPTH_INCOMPLETE
    assert report.scope["depth_is_lower_bound"] is True
    evidence = findings["LK101"].evidence
    assert evidence is not None
    assert evidence.details["n_compared"] > 0
    assert evidence.details["depth_is_lower_bound"] is True


def test_pooled_gap_respects_entity_measured_depth(backend: str) -> None:
    # LK101 counts future observations inside each entity. B's last training
    # row is 11 and its third future observation is 17, beyond test start 16.
    frame = synth_frame(backend, rows=24, entities=("A", "B"))
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        split_scope="global",
        split=(range(12), range(16, 24)),
        transform_fn=mixed_depths,
        detectors=["LK101", "LK202"],
    )
    assert report.scope["lookahead_depth"] == 3
    gap = next(finding for finding in report.findings if finding.code == "LK202")
    assert gap.verdict is Verdict.LEAK, gap
    assert gap.evidence is not None
    details = gap.evidence.details
    assert details["depth_entity"] == "B"
    assert details["depth"] == 3
    assert details["observed_steps"] == 5
    assert details["steps_after_depth"] == -1


def test_pooled_depth_with_enough_observations_remains_inconclusive(backend: str) -> None:
    frame = synth_frame(backend, rows=24, entities=("A", "B"))
    # B ends training at row 5, so its depth 3 reaches row 11. A ends at
    # row 12, with depth 1 reaching 14. The pooled horizon is met at 15.
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        split_scope="global",
        split=([0, 1, 2, 3, 4, 5, 6, 8, 10, 12], range(15, 24)),
        transform_fn=mixed_depths,
        detectors=["LK101", "LK202"],
    )
    gap = next(finding for finding in report.findings if finding.code == "LK202")
    assert report.scope["lookahead_depth"] == 3
    assert gap.verdict is Verdict.UNDETERMINED
    assert gap.reason is Reason.DEPTH_INCOMPLETE
