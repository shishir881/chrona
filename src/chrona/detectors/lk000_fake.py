"""Stage 0 fake detector.

LK000 exercises the full pipeline: contract gate, context, registry, evidence,
report assembly, benchmark harness, and both backends. It performs no real
detection and must be removed once Stage 1 lands.
"""

from __future__ import annotations

from typing import ClassVar

from chrona.context import AuditContext
from chrona.detectors.registry import register
from chrona.report import Evidence, Finding, Verdict


@register
class FakeDetector:
    code: ClassVar[str] = "LK000"
    requires: ClassVar[frozenset[str]] = frozenset()
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        columns = ctx.frame.columns()
        if "leak_marker" in columns:
            marker = ctx.frame.column("leak_marker")
            if marker and all(bool(value) for value in marker):
                return Finding(
                    code=self.code,
                    verdict=Verdict.LEAK,
                    title="Fake leak marker present",
                    evidence=Evidence(
                        kind="fixture",
                        details={"rows": len(marker), "marker": "leak_marker"},
                        seed=ctx.seed,
                    ),
                    fix="Remove the leak_marker column; it exists only to test the pipeline.",
                    columns=("leak_marker",),
                )
        return Finding(
            code=self.code,
            verdict=Verdict.CLEAR,
            title="No fake leak marker",
            message="Stage 0 pipeline check only.",
        )
