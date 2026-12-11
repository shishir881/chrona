"""Chrona: proof-based leakage auditing for time-series machine learning."""

from __future__ import annotations

from chrona._version import __version__
from chrona.api import audit
from chrona.context import AuditContext, EvidenceStore, SplitIndices
from chrona.report import AuditReport, Evidence, Finding, Reason, Verdict

__all__ = [
    "AuditContext",
    "AuditReport",
    "Evidence",
    "EvidenceStore",
    "Finding",
    "Reason",
    "SplitIndices",
    "Verdict",
    "__version__",
    "audit",
]
