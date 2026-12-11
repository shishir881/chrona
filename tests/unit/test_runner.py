"""Runner tests: ok, crash, timeout, nondeterminism."""

from __future__ import annotations

import time

from chrona.perturb.runner import RunResult, run_deterministic, run_once
from chrona.report import Reason


def test_run_once_ok() -> None:
    result = run_once(lambda value: value * 2, 21, timeout_s=10)
    assert result.status == "ok"
    assert result.value == 42
    assert result.ok
    assert result.reason() is None


def test_run_once_crash() -> None:
    def explode(value: int) -> int:
        raise RuntimeError(f"boom {value}")

    result = run_once(explode, 1, timeout_s=10)
    assert result.status == "crash"
    assert "RuntimeError" in result.message
    assert result.reason() is Reason.CODE_CRASHED


def test_run_once_timeout() -> None:
    def slow(value: int) -> int:
        time.sleep(2)
        return value

    result = run_once(slow, 1, timeout_s=0.2)
    assert result.status == "timeout"
    assert result.reason() is Reason.CODE_TIMEOUT


def test_run_once_exhausted_budget() -> None:
    result = run_once(lambda value: value, 1, timeout_s=0)
    assert result.status == "timeout"


def test_run_deterministic_detects_change() -> None:
    def now(_: int) -> float:
        return time.time_ns()

    result = run_deterministic(now, 0, timeout_s=10)
    assert result.status == "nondeterministic"
    assert result.reason() is Reason.NONDETERMINISTIC_CODE


def test_run_deterministic_accepts_pure_function() -> None:
    result = run_deterministic(lambda value: value + 1, 1, timeout_s=10)
    assert result.status == "ok"
    assert result.value == 2


def test_run_deterministic_propagates_crash() -> None:
    def explode(_: int) -> int:
        raise ValueError("no")

    result = run_deterministic(explode, 0, timeout_s=10)
    assert result.status == "crash"


def test_run_result_reason_table() -> None:
    assert RunResult("ok").reason() is None
    assert RunResult("crash").reason() is Reason.CODE_CRASHED
    assert RunResult("timeout").reason() is Reason.CODE_TIMEOUT
    assert RunResult("nondeterministic").reason() is Reason.NONDETERMINISTIC_CODE
