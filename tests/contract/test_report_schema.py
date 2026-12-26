"""Published report-v1 JSON Schema contract tests."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from chrona.report import AuditReport, Evidence, Finding, Reason, Verdict

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "docs" / "schema" / "report-v1.json"


def _validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _valid_payload() -> dict[str, Any]:
    report = AuditReport.build(
        [
            Finding(
                code="LK101",
                verdict=Verdict.LEAK,
                title="leak",
                evidence=Evidence(
                    kind="perturbation",
                    details={
                        "column": "x",
                        "cutoff": "2024-01-01T00:00:00",
                        "k": 1,
                        "nested": [True, None, 1.5],
                    },
                    seed=7,
                ),
                fix="shift the feature",
                message="detail",
                columns=("x",),
            ),
            Finding(
                code="LK202",
                verdict=Verdict.UNDETERMINED,
                title="undetermined",
                reason=Reason.NO_TIME_COLUMN,
            ),
            Finding(
                code="LK999",
                verdict=Verdict.OUT_OF_SCOPE,
                title="out of scope",
                reason=Reason.SPLIT_INVALID,
            ),
            Finding(
                code="LK201",
                verdict=Verdict.CLEAR,
                title="clear",
            ),
        ],
        {"backend": "pandas", "nested": {"items": [1, None, False]}},
    )
    return json.loads(report.to_json())


def test_schema_is_valid_draft_2020_12() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


def test_schema_enums_cover_every_model_verdict_and_reason() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert set(schema["$defs"]["verdict"]["enum"]) == {verdict.value for verdict in Verdict}
    assert set(schema["$defs"]["reason"]["enum"]) == {reason.value for reason in Reason}


def test_schema_accepts_rich_and_empty_reports() -> None:
    validator = _validator()
    validator.validate(_valid_payload())
    validator.validate(json.loads(AuditReport.build([]).to_json()))


def _mutate(
    payload: dict[str, Any],
    action: str,
) -> dict[str, Any]:
    data = copy.deepcopy(payload)
    finding = data["findings"][0]
    if action == "schema_version":
        data["schema_version"] = "2"
    elif action == "extra_root":
        data["extra"] = True
    elif action == "bad_overall":
        data["overall"] = "UNKNOWN"
    elif action == "finding_extra":
        finding["extra"] = 1
    elif action == "bad_code":
        finding["code"] = "LK1"
    elif action == "empty_title":
        finding["title"] = ""
    elif action == "bad_columns":
        finding["columns"] = "x"
    elif action == "bad_seed":
        finding["evidence"]["seed"] = True
    elif action == "evidence_extra":
        finding["evidence"]["extra"] = 1
    elif action == "evidence_missing_details":
        del finding["evidence"]["details"]
    elif action == "leak_without_evidence":
        finding["evidence"] = None
    elif action == "leak_with_reason":
        finding["reason"] = "missing_context"
    elif action == "unknown_reason":
        data["findings"][1]["reason"] = "not_a_reason"
    elif action == "undetermined_without_reason":
        data["findings"][1]["reason"] = None
    elif action == "out_of_scope_without_reason":
        data["findings"][2]["reason"] = None
    elif action == "bad_scope":
        data["scope"] = []
    else:  # pragma: no cover - defensive
        raise AssertionError(f"unknown mutation {action!r}")
    return data


@pytest.mark.parametrize(
    "action",
    [
        "schema_version",
        "extra_root",
        "bad_overall",
        "finding_extra",
        "bad_code",
        "empty_title",
        "bad_columns",
        "bad_seed",
        "evidence_extra",
        "evidence_missing_details",
        "leak_without_evidence",
        "leak_with_reason",
        "unknown_reason",
        "undetermined_without_reason",
        "out_of_scope_without_reason",
        "bad_scope",
    ],
)
def test_schema_rejects_invalid_reports(action: str) -> None:
    with pytest.raises(ValidationError):
        _validator().validate(_mutate(_valid_payload(), action))
