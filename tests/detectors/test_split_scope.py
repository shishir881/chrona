"""Regression for the undeclared training scope on a staggered panel."""

from __future__ import annotations

import pytest
from benchmarks.recipes import lk201, lk202

import chrona
from chrona.report import Reason, Verdict


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize(
    "case", [lk201.PANEL_CASES[0], lk202.PANEL_CASES[0]], ids=lambda case: case.detector
)
def test_conflicting_panel_scope_is_inconclusive(backend, case) -> None:
    inputs = case.build(0, backend)
    kwargs = {key: value for key, value in inputs.kwargs.items() if key != "split_scope"}
    report = chrona.audit(inputs.data, detectors=[case.detector], **kwargs)
    assert report.overall is Verdict.UNDETERMINED, report.to_text()
    assert report.findings[0].reason is Reason.MISSING_CONTEXT
