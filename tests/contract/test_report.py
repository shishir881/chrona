"""Canonical report contract tests."""

from __future__ import annotations

import json
import math

import pytest
from pydantic import ValidationError

from chrona import __version__
from chrona.report import AuditReport, Evidence, Finding, Reason, Verdict


def _finding(verdict: Verdict, code: str = "LK101") -> Finding:
    if verdict is Verdict.LEAK:
        return Finding(
            code=code,
            verdict=verdict,
            title="leak",
            evidence=Evidence(kind="perturbation", details={"k": 1}, seed=7),
        )
    if verdict is Verdict.CLEAR:
        return Finding(code=code, verdict=verdict, title="clear")
    return Finding(
        code=code,
        verdict=verdict,
        title=verdict.value.lower(),
        reason=Reason.NO_TIME_COLUMN,
    )


def test_finding_requires_reason_for_undetermined() -> None:
    with pytest.raises(ValidationError):
        Finding(code="LK101", verdict=Verdict.UNDETERMINED, title="x")


def test_finding_requires_evidence_for_leak() -> None:
    with pytest.raises(ValidationError):
        Finding(code="LK101", verdict=Verdict.LEAK, title="x")


def test_finding_rejects_reason_on_leak() -> None:
    with pytest.raises(ValidationError):
        Finding(
            code="LK101",
            verdict=Verdict.LEAK,
            title="x",
            reason=Reason.NO_TIME_COLUMN,
            evidence=Evidence(kind="perturbation", details={}, seed=0),
        )


def test_finding_code_pattern() -> None:
    with pytest.raises(ValidationError):
        Finding(code="LK1", verdict=Verdict.CLEAR, title="x")


def test_report_sorts_and_derives_overall() -> None:
    report = AuditReport.build(
        [
            _finding(Verdict.CLEAR, "LK204"),
            _finding(Verdict.OUT_OF_SCOPE, "LK203"),
            _finding(Verdict.UNDETERMINED, "LK202"),
            _finding(Verdict.LEAK, "LK101"),
        ],
        {"backend": "pandas"},
    )
    assert [finding.verdict for finding in report.findings] == [
        Verdict.LEAK,
        Verdict.UNDETERMINED,
        Verdict.OUT_OF_SCOPE,
        Verdict.CLEAR,
    ]
    assert report.overall is Verdict.LEAK


def test_empty_report_is_clear() -> None:
    report = AuditReport.build([])
    assert report.overall is Verdict.CLEAR
    assert report.exit_code() == 0


def test_canonical_json_is_stable_and_sorted() -> None:
    report = AuditReport.build([_finding(Verdict.LEAK)], {"b": 2, "a": 1})
    first = report.to_json()
    second = report.to_json()
    assert first == second
    assert first == json.dumps(json.loads(first), sort_keys=True, separators=(",", ":"))
    assert '"a":1' in first


def test_canonical_json_normalises_negative_zero() -> None:
    report = AuditReport.build(
        [
            Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="leak",
                evidence=Evidence(kind="perturbation", details={"value": -0.0}, seed=0),
            )
        ],
        {"x": -0.0},
    )
    assert "-0.0" not in report.to_json()
    assert "0.0" in report.to_json()


def test_canonical_json_rejects_non_finite() -> None:
    report = AuditReport.build(
        [
            Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="leak",
                evidence=Evidence(kind="perturbation", details={"value": math.nan}, seed=0),
            )
        ]
    )
    with pytest.raises(ValueError):
        report.to_json()


def test_exit_codes() -> None:
    assert AuditReport.build([]).exit_code() == 0
    assert AuditReport.build([_finding(Verdict.CLEAR)]).exit_code() == 0
    assert AuditReport.build([_finding(Verdict.UNDETERMINED)]).exit_code() == 0
    assert AuditReport.build([_finding(Verdict.UNDETERMINED)]).exit_code(strict=True) == 2
    assert AuditReport.build([_finding(Verdict.LEAK)]).exit_code() == 1
    assert AuditReport.build([_finding(Verdict.LEAK)]).exit_code(strict=True) == 1


def test_strict_exit_code_for_out_of_scope_and_unmeasured_depth() -> None:
    out_of_scope = AuditReport.build([_finding(Verdict.OUT_OF_SCOPE)])
    assert out_of_scope.exit_code() == 0
    assert out_of_scope.exit_code(strict=True) == 2
    unmeasured = AuditReport.build([_finding(Verdict.CLEAR)], {"depth_measured": False})
    assert unmeasured.exit_code() == 0
    assert unmeasured.exit_code(strict=True) == 2
    measured = AuditReport.build([_finding(Verdict.CLEAR)], {"depth_measured": True})
    assert measured.exit_code(strict=True) == 0


def test_text_renderer_mentions_every_verdict() -> None:
    report = AuditReport.build(
        [
            _finding(Verdict.LEAK),
            _finding(Verdict.UNDETERMINED),
            _finding(Verdict.OUT_OF_SCOPE),
            _finding(Verdict.CLEAR),
        ]
    )
    text = report.to_text()
    for verdict in Verdict:
        assert verdict.value in text
    assert "summary: LEAK=1, UNDETERMINED=1, OUT_OF_SCOPE=1, CLEAR=1" in text
    assert "scope:" in text


def test_text_renderer_keeps_evidence_and_scope_on_single_lines() -> None:
    report = AuditReport.build(
        [
            Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="leak",
                evidence=Evidence(
                    kind="perturbation",
                    details={"message": "line one\nline two", "nested": {"a": 1}},
                    seed=3,
                ),
            )
        ],
        {"backend": "pandas", "nested": {"a": [1, 2]}},
    )
    lines = report.to_text().splitlines()
    evidence_lines = [line for line in lines if "evidence[" in line]
    scope_lines = [line for line in lines if line.startswith("scope:")]
    assert evidence_lines == [
        '    evidence[perturbation]: {"message":"line one\\nline two","nested":{"a":1}}'
    ]
    assert scope_lines == ['scope: {"backend":"pandas","nested":{"a":[1,2]}}']
    assert "summary: LEAK=1, UNDETERMINED=0, OUT_OF_SCOPE=0, CLEAR=0" in lines


def test_chrona_version_is_embedded() -> None:
    report = AuditReport.build([])
    assert report.chrona_version == __version__
    assert report.schema_version == "1"


def test_text_renderer_includes_message_and_fix() -> None:
    report = AuditReport.build(
        [
            Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="leak",
                evidence=Evidence(kind="perturbation", details={"k": 1}, seed=0),
                fix="shift the feature",
                message="detail",
                columns=("x",),
            )
        ]
    )
    text = report.to_text()
    assert "fix: shift the feature" in text
    assert "detail: detail" in text
    assert "columns: x" in text


def test_canonical_serialises_enums() -> None:
    report = AuditReport.build([], {"verdict": Verdict.CLEAR})
    assert '"verdict":"CLEAR"' in report.to_json()


def test_canonical_rejects_unknown_types() -> None:
    from chrona.report import _canonical

    with pytest.raises(TypeError):
        _canonical(object())
