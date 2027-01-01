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


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("case", [*lk201.PANEL_CASES, *lk202.PANEL_CASES], ids=lambda c: c.id)
def test_scope_declaration_and_witness(backend, case) -> None:
    inputs = case.build(0, backend)
    report = chrona.audit(inputs.data, detectors=[case.detector], **inputs.kwargs)
    assert report.scope["split_scope"] == inputs.kwargs["split_scope"]
    assert report.overall is case.expected
    if case.expected is Verdict.LEAK:
        details = report.findings[0].evidence.details
        assert details["scope"] == "global"
        assert details["train_time"] and details["test_time"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"split_scope": "typo"},
        {"split_scope": "entity", "entity": None},
        {"split_scope": "entity", "goal": "new_entities"},
    ],
)
def test_invalid_declaration_is_refused(overrides) -> None:
    inputs = lk201.PANEL_CASES[0].build(0, "pandas")
    report = chrona.audit(inputs.data, detectors=["LK201"], **(inputs.kwargs | overrides))
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert report.findings[0].reason is Reason.SPLIT_INVALID


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("code", ["LK201", "LK202"])
def test_missing_identity_requires_context_only_for_entity_comparison(backend, code) -> None:
    import pandas as pd
    import polars as pl

    columns = {"e": ["A", None, "A", None], "t": [0, 1, 2, 3], "y": [0] * 4}
    frame = (pd.DataFrame if backend == "pandas" else pl.DataFrame)(columns)
    options = dict(target="y", time="t", entity="e", split=([0, 1], [2, 3]), detectors=[code])
    for scope in (None, "entity"):
        report = chrona.audit(frame, split_scope=scope, **options)
        assert report.findings[0].reason is Reason.MISSING_CONTEXT
    assert chrona.audit(frame, split_scope="global", **options).overall is Verdict.CLEAR
