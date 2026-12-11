"""Isolated execution of user callables (fault isolation, not a sandbox)."""

from __future__ import annotations

import copy
import time
from dataclasses import dataclass
from typing import Any, Literal

from joblib import Parallel, delayed

from chrona.backends._common import canonical_fingerprint
from chrona.report import Reason

RunStatus = Literal["ok", "crash", "timeout", "nondeterministic"]


@dataclass(frozen=True, slots=True)
class RunResult:
    status: RunStatus
    value: Any = None
    message: str = ""
    duration_s: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def reason(self) -> Reason | None:
        return {
            "ok": None,
            "crash": Reason.CODE_CRASHED,
            "timeout": Reason.CODE_TIMEOUT,
            "nondeterministic": Reason.NONDETERMINISTIC_CODE,
        }[self.status]


def _invoke(fn: Any, payload: Any) -> Any:
    return fn(payload)


def _is_timeout(exc: BaseException) -> bool:
    return isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()


def run_once(fn: Any, payload: Any, *, timeout_s: float) -> RunResult:
    """Run ``fn(payload)`` in a loky worker, returning a status instead of raising."""

    if timeout_s <= 0:
        return RunResult("timeout", message="time budget exhausted")
    started = time.perf_counter()
    try:
        # n_jobs=1 selects joblib's SequentialBackend, which silently ignores
        # ``timeout``. Two workers (only one task is submitted) keeps the loky
        # backend and its timeout/termination behaviour.
        values = Parallel(n_jobs=2, backend="loky", timeout=timeout_s)(
            [delayed(_invoke)(fn, copy.deepcopy(payload))]
        )
    except Exception as exc:  # noqa: BLE001 - user code may raise anything
        duration = time.perf_counter() - started
        if _is_timeout(exc):
            return RunResult("timeout", message=f"exceeded {timeout_s:.3f}s", duration_s=duration)
        return RunResult(
            "crash",
            message=f"{type(exc).__name__}: {exc}",
            duration_s=duration,
        )
    duration = time.perf_counter() - started
    return RunResult("ok", value=values[0], duration_s=duration)


def run_deterministic(fn: Any, payload: Any, *, timeout_s: float) -> RunResult:
    """Run twice on identical copies; differing fingerprints are UNDETERMINED."""

    first = run_once(fn, payload, timeout_s=timeout_s)
    if not first.ok:
        return first
    second = run_once(fn, payload, timeout_s=timeout_s)
    if not second.ok:
        return second
    if canonical_fingerprint(first.value) != canonical_fingerprint(second.value):
        return RunResult(
            "nondeterministic",
            message="two runs on identical input produced different outputs",
            duration_s=first.duration_s + second.duration_s,
        )
    return first
