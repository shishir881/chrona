"""Target publication witnesses, honest boundaries and downstream depth."""

import narwhals as nw
import pytest
from benchmarks.recipes.lk101 import TARGET_CASES

import chrona
from chrona.report import Reason, Verdict


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("semantics", ["origin", "target"])
def test_label_witness_and_gap_are_separate(backend, semantics):
    case = TARGET_CASES[1].build(0, backend)
    options = dict(case.kwargs, row_semantics=semantics, split=(range(3), range(9, 16)))
    transform = options["transform_fn"]
    options["transform_fn"] = (
        lambda data: nw.from_native(transform(data)).sort("t", descending=True).to_native()
    )
    report = chrona.audit(case.data, detectors=["LK101", "LK202"], **options)
    label, gap = report.findings
    assert label.verdict is Verdict.LEAK and label.evidence.kind == "target_availability"
    info = label.evidence.details
    assert info["available_position"] - info["origin_position"] == 6
    assert info["feature_time"] != info["label_time"]
    assert info["entity"] == "A"
    assert info["column"] == "feature"
    assert info["target"] == "y"
    assert gap.verdict is Verdict.CLEAR
    assert "lookahead_depth" not in report.scope
    assert not report.scope["depth_measured"]
    assert (
        report.to_json()
        == chrona.audit(case.data, detectors=["LK101", "LK202"], **options).to_json()
    )


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_transformed_named_label_is_inconclusive(backend):
    case = TARGET_CASES[-1].build(0, backend)
    options = dict(
        case.kwargs,
        transform_fn=lambda data: nw.from_native(data)
        .select("entity", "t", (nw.col("y") + 2).alias("y"), "x")
        .to_native(),
    )
    result = chrona.audit(case.data, detectors=["LK101"], **options)
    assert result.overall is Verdict.UNDETERMINED
    assert result.findings[0].reason is Reason.MISSING_CONTEXT


def test_numpy_label_alias_is_detected():
    import numpy as np

    data = np.column_stack([np.arange(8), np.arange(8) * 2])
    report = chrona.audit(
        data,
        target="c1",
        time="c0",
        horizon=2,
        transform_fn=lambda x: np.column_stack([x, x[:, 1]]),
        detectors=["LK101"],
    )
    assert report.overall is Verdict.LEAK
    assert report.findings[0].evidence.details["column"] == "c2"
