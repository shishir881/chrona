"""Isolated execution of user callables (fault isolation, not a sandbox)."""

from __future__ import annotations

import copy
import os
import time
from dataclasses import dataclass
from threading import local
from typing import Any, Literal

from joblib.externals.loky import ProcessPoolExecutor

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


class _WorkerState(local):
    # Each calling thread owns its worker, so timing out one audit cannot kill
    # a concurrent audit or another library's shared joblib executor.
    executor: Any = None
    pid: int | None = None


_worker = _WorkerState()


def _get_worker() -> Any:
    pid = os.getpid()
    if _worker.executor is None or _worker.pid != pid:
        # A direct loky executor with one worker still runs in a child process.
        # Reuse it across trials and reap idle workers after five minutes.
        _worker.executor = ProcessPoolExecutor(max_workers=1, timeout=300)
        _worker.pid = pid
    return _worker.executor


def _is_timeout(exc: BaseException) -> bool:
    return isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower()


def run_once(fn: Any, payload: Any, *, timeout_s: float) -> RunResult:
    """Run ``fn(payload)`` in a loky worker, returning a status instead of raising."""

    if timeout_s <= 0:
        return RunResult("timeout", message="time budget exhausted")
    started = time.perf_counter()
    executor = None
    try:
        executor = _get_worker()
        isolated_payload = copy.deepcopy(payload)
        elapsed = time.perf_counter() - started
        if elapsed >= timeout_s:
            return RunResult(
                "timeout", message="time budget exhausted before submission", duration_s=elapsed
            )
        future = executor.submit(fn, isolated_payload)
        # Future.result uses an elapsed-time condition wait. Parallel's
        # callback timeout uses the adjustable calendar clock instead.
        remaining = timeout_s - (time.perf_counter() - started)
        value = future.result(timeout=max(0.0, remaining))
    except Exception as exc:
        if executor is not None:
            _worker.executor = None
            executor.shutdown(wait=True, kill_workers=True)
        duration = time.perf_counter() - started
        if _is_timeout(exc):
            return RunResult("timeout", message=f"exceeded {timeout_s:.3f}s", duration_s=duration)
        return RunResult(
            "crash",
            message=f"{type(exc).__name__}: {exc}",
            duration_s=duration,
        )
    duration = time.perf_counter() - started
    return RunResult("ok", value=value, duration_s=duration)


def run_deterministic(fn: Any, payload: Any, *, timeout_s: float) -> RunResult:
    """Run twice on identical copies; differing fingerprints are UNDETERMINED."""

    first = run_once(fn, payload, timeout_s=timeout_s)
    if not first.ok:
        return first
    second = run_once(fn, payload, timeout_s=timeout_s - first.duration_s)
    if not second.ok:
        return second
    if canonical_fingerprint(first.value) != canonical_fingerprint(second.value):
        return RunResult(
            "nondeterministic",
            message="two runs on identical input produced different outputs",
            duration_s=first.duration_s + second.duration_s,
        )
    return first
