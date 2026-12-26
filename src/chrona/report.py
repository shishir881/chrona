"""Verdicts, findings, and the canonical audit report."""

from __future__ import annotations

import json
import math
from enum import Enum
from typing import Any, Final, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from chrona._version import __version__

SCHEMA_VERSION: Final = "1"


class Verdict(str, Enum):
    LEAK = "LEAK"
    CLEAR = "CLEAR"
    UNDETERMINED = "UNDETERMINED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class Reason(str, Enum):
    NONDETERMINISTIC_CODE = "nondeterministic_code"
    CODE_CRASHED = "code_crashed"
    CODE_TIMEOUT = "code_timeout"
    ROWS_NOT_ALIGNABLE = "rows_not_alignable"
    NO_TIME_COLUMN = "no_time_column"
    NO_ENTITY_COLUMN = "no_entity_column"
    GOAL_NOT_GIVEN = "goal_not_given"
    LAG_UNRESOLVABLE = "lag_unresolvable"
    DEPTH_INCOMPLETE = "depth_incomplete"
    FIT_SUBSET_UNKNOWN = "fit_subset_unknown"
    UNHASHABLE_COLUMN = "unhashable_column"
    TIES_UNORDERABLE = "ties_unorderable"
    BACKEND_UNSUPPORTED = "backend_unsupported"

    # Additive extensions, see docs/decisions.md ADR-001.
    SPLIT_NOT_GIVEN = "split_not_given"
    NO_TRANSFORM_FN = "no_transform_fn"
    NO_PIPELINE = "no_pipeline"
    PIPELINE_UNSUPPORTED = "pipeline_unsupported"
    TARGET_MISSING = "target_missing"
    TIME_NOT_ORDERABLE = "time_not_orderable"
    HORIZON_INVALID = "horizon_invalid"
    SPLIT_INVALID = "split_invalid"
    INVALID_ROW_SEMANTICS = "invalid_row_semantics"
    EMPTY_FRAME = "empty_frame"
    MISSING_CONTEXT = "missing_context"
    INTERNAL_ERROR = "internal_error"
    NOT_APPLICABLE = "not_applicable"


_VERDICT_RANK: Final[dict[Verdict, int]] = {
    Verdict.LEAK: 0,
    Verdict.UNDETERMINED: 1,
    Verdict.OUT_OF_SCOPE: 2,
    Verdict.CLEAR: 3,
}
_REASON_REQUIRED: Final = {Verdict.UNDETERMINED, Verdict.OUT_OF_SCOPE}


class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str = Field(min_length=1)
    details: dict[str, JsonValue] = Field(default_factory=dict)
    seed: int = 0


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(pattern=r"^LK\d{3}$")
    verdict: Verdict
    title: str = Field(min_length=1)
    reason: Reason | None = None
    evidence: Evidence | None = None
    fix: str | None = None
    columns: tuple[str, ...] = ()
    message: str | None = None

    @model_validator(mode="after")
    def _check_contract(self) -> Self:
        if self.verdict in _REASON_REQUIRED and self.reason is None:
            raise ValueError(f"{self.code}: {self.verdict.value} requires a reason")
        if self.verdict is Verdict.LEAK and self.evidence is None:
            raise ValueError(f"{self.code}: LEAK requires evidence")
        if self.verdict is Verdict.LEAK and self.reason is not None:
            raise ValueError(f"{self.code}: LEAK cannot carry an UNDETERMINED reason")
        return self


class AuditReport(BaseModel):
    """Canonical report. Construction sorts findings and derives ``overall``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SCHEMA_VERSION
    chrona_version: str = Field(default=__version__)
    findings: tuple[Finding, ...]
    overall: Verdict
    scope: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _canonicalise(self) -> Self:
        ordered = tuple(
            sorted(
                self.findings,
                key=lambda finding: (
                    _VERDICT_RANK[finding.verdict],
                    finding.code,
                    finding.title,
                ),
            )
        )
        overall = (
            min((finding.verdict for finding in ordered), key=_VERDICT_RANK.__getitem__)
            if ordered
            else Verdict.CLEAR
        )
        object.__setattr__(self, "findings", ordered)
        object.__setattr__(self, "overall", overall)
        return self

    @classmethod
    def build(
        cls, findings: list[Finding], scope: dict[str, JsonValue] | None = None
    ) -> AuditReport:
        return cls(
            findings=tuple(findings),
            overall=Verdict.CLEAR,
            scope=scope or {},
        )

    def to_json(self) -> str:
        payload = _canonical(self.model_dump(mode="json"))
        return json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    def to_text(self) -> str:
        verdicts = (
            Verdict.LEAK,
            Verdict.UNDETERMINED,
            Verdict.OUT_OF_SCOPE,
            Verdict.CLEAR,
        )
        counts = {
            verdict: sum(finding.verdict is verdict for finding in self.findings)
            for verdict in verdicts
        }
        lines = [
            "Chrona audit report",
            f"schema: {self.schema_version}   chrona: {self.chrona_version}",
            f"overall: {self.overall.value}",
            "summary: " + ", ".join(f"{verdict.value}={counts[verdict]}" for verdict in verdicts),
            "",
        ]
        for verdict in verdicts:
            group = [finding for finding in self.findings if finding.verdict is verdict]
            lines.append(f"{verdict.value} ({len(group)})")
            for finding in group:
                lines.append(f"  {finding.code}  {finding.title}")
                if finding.reason is not None:
                    lines.append(f"    reason: {finding.reason.value}")
                if finding.message:
                    lines.append(f"    detail: {finding.message}")
                if finding.columns:
                    lines.append(f"    columns: {', '.join(finding.columns)}")
                if finding.evidence is not None:
                    details = json.dumps(
                        _canonical(finding.evidence.details),
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                        allow_nan=False,
                    )
                    lines.append(f"    evidence[{finding.evidence.kind}]: {details}")
                if finding.fix:
                    lines.append(f"    fix: {finding.fix}")
            lines.append("")
        scope = json.dumps(
            _canonical(self.scope),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        lines.append(f"scope: {scope}")
        return "\n".join(lines)

    def exit_code(self, strict: bool = False) -> int:
        if self.overall is Verdict.LEAK:
            return 1
        if strict and (
            self.overall is not Verdict.CLEAR or self.scope.get("depth_measured") is False
        ):
            return 2
        return 0


def _canonical(value: Any) -> Any:
    """Normalise a JSON-like tree for byte-stable serialisation (ADR-008)."""

    if value is None or isinstance(value, str | bool | int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError("non-finite float is not allowed in a canonical report")
        return 0.0 if value == 0.0 else value
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _canonical(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_canonical(item) for item in value]
    raise TypeError(f"not JSON-serialisable: {type(value).__name__}")


__all__ = [
    "SCHEMA_VERSION",
    "AuditReport",
    "Evidence",
    "Finding",
    "Reason",
    "Verdict",
]
