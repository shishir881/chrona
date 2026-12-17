"""Budget-aware depth search: boundaries, caps, budgets, and probe failures."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from chrona.perturb import DepthProbeError, DepthResult, measure_depth


def _prefix_probe(depth: int, calls: list[int] | None = None) -> Any:
    def probe(shift: int) -> bool:
        if calls is not None:
            calls.append(shift)
        return shift <= depth

    return probe


def test_exact_boundary_has_deterministic_probe_order() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(5, calls),
        max_depth=10,
        max_probes=20,
    )
    assert calls == [1, 2, 4, 8, 6, 5]
    assert result == DepthResult(depth=5, sampled=False, probes=6)
    assert result.exact
    assert result.depth_lower_bound is None


def test_immediate_depth_one() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(1, calls),
        max_depth=10,
        max_probes=10,
    )
    assert calls == [1, 2]
    assert result == DepthResult(depth=1, sampled=False, probes=2)


def test_zero_depth_when_first_probe_is_false() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(0, calls),
        max_depth=10,
        max_probes=10,
    )
    assert calls == [1]
    assert result == DepthResult(depth=0, sampled=False, probes=1)
    assert result.exact


def test_depth_reaching_max_depth_is_a_sampled_lower_bound() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(4, calls),
        max_depth=4,
        max_probes=20,
    )
    assert calls == [1, 2, 4]
    assert result == DepthResult(depth=4, sampled=True, probes=3)
    assert not result.exact
    assert result.depth_lower_bound == 4


def test_all_true_bounded_search_returns_lower_bound() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(100, calls),
        max_depth=5,
        max_probes=20,
    )
    assert calls == [1, 2, 4, 5]
    assert result == DepthResult(depth=5, sampled=True, probes=4)


def test_max_depth_one_with_true_probe_is_sampled() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(1, calls),
        max_depth=1,
        max_probes=10,
    )
    assert calls == [1]
    assert result == DepthResult(depth=1, sampled=True, probes=1)


@pytest.mark.parametrize(
    ("max_probes", "expected_depth", "expected_probes"),
    [
        (0, 0, 0),
        (1, 1, 1),
        (2, 2, 2),
        (3, 4, 3),
        (4, 4, 4),
    ],
)
def test_budget_exhaustion_returns_confirmed_lower_bound(
    max_probes: int,
    expected_depth: int,
    expected_probes: int,
) -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(5, calls),
        max_depth=10,
        max_probes=max_probes,
    )
    assert len(calls) == expected_probes
    assert result == DepthResult(
        depth=expected_depth,
        sampled=True,
        probes=expected_probes,
    )
    assert result.depth_lower_bound == expected_depth


def test_exact_boundary_uses_exactly_available_budget() -> None:
    calls: list[int] = []
    result = measure_depth(
        _prefix_probe(3, calls),
        max_depth=10,
        max_probes=4,
    )
    assert calls == [1, 2, 4, 3]
    assert result == DepthResult(depth=3, sampled=False, probes=4)


@pytest.mark.parametrize("max_depth", [0, -1, 1.5, True, None])
def test_invalid_max_depth_is_rejected(max_depth: Any) -> None:
    with pytest.raises(ValueError, match="max_depth must be a positive integer"):
        measure_depth(
            _prefix_probe(1),
            max_depth=max_depth,  # type: ignore[arg-type]
            max_probes=10,
        )


@pytest.mark.parametrize("max_probes", [-1, 1.5, True, None])
def test_invalid_max_probes_is_rejected(max_probes: Any) -> None:
    with pytest.raises(ValueError, match="max_probes must be a non-negative integer"):
        measure_depth(
            _prefix_probe(1),
            max_depth=10,
            max_probes=max_probes,  # type: ignore[arg-type]
        )


def test_probe_exception_is_wrapped_explicitly() -> None:
    def probe(shift: int) -> bool:
        if shift == 2:
            raise RuntimeError("boom")
        return True

    with pytest.raises(DepthProbeError, match="shift 2 failed: RuntimeError: boom") as info:
        measure_depth(probe, max_depth=10, max_probes=10)
    assert isinstance(info.value.__cause__, RuntimeError)


def test_probe_non_boolean_is_rejected_explicitly() -> None:
    def probe(shift: int) -> bool:
        return 1  # type: ignore[return-value]

    with pytest.raises(DepthProbeError, match="shift 1 returned int, expected bool"):
        measure_depth(probe, max_depth=10, max_probes=10)


def test_result_is_frozen() -> None:
    result = measure_depth(_prefix_probe(1), max_depth=10, max_probes=10)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.depth = 2  # type: ignore[misc]
