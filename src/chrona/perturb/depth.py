"""Budget-aware look-ahead depth search for confirmed leaks.

The probe callable is injected so this module stays pure and tests need no
clock or worker timing. ``probe(k)`` must be monotone: it returns ``True`` while
altering rows from shift ``k`` still changes the target output, and ``False``
once the shift is beyond the leak's depth. The exact depth is the largest
positive shift that returns ``True``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from chrona.backends._common import FrameError


class DepthProbeError(FrameError):
    """A depth probe raised or returned something other than a boolean."""


@dataclass(frozen=True, slots=True)
class DepthResult:
    """Exact depth, or a confirmed lower bound when sampling/budget stops."""

    depth: int
    sampled: bool
    probes: int

    @property
    def exact(self) -> bool:
        """Whether ``depth`` is the fully bracketed exact value."""

        return not self.sampled

    @property
    def depth_lower_bound(self) -> int | None:
        """The confirmed lower bound when the result was sampled."""

        return self.depth if self.sampled else None


def _validate_caps(max_depth: object, max_probes: object) -> tuple[int, int]:
    if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
        raise ValueError("max_depth must be a positive integer")
    if isinstance(max_probes, bool) or not isinstance(max_probes, int) or max_probes < 0:
        raise ValueError("max_probes must be a non-negative integer")
    return max_depth, max_probes


def _call_probe(probe: Callable[[int], bool], shift: int) -> bool:
    try:
        outcome = probe(shift)
    except Exception as exc:
        raise DepthProbeError(
            f"depth probe at shift {shift} failed: {type(exc).__name__}: {exc}"
        ) from exc
    if not isinstance(outcome, bool):
        raise DepthProbeError(
            f"depth probe at shift {shift} returned {type(outcome).__name__}, expected bool"
        )
    return outcome


def measure_depth(
    probe: Callable[[int], bool],
    *,
    max_depth: int,
    max_probes: int,
) -> DepthResult:
    """Find the largest positive shift whose probe is ``True``.

    An exponential search finds a failing upper shift, then binary search finds
    the exact boundary between the longest true prefix and the false suffix.
    Every probe consumes one unit of ``max_probes``. If the budget runs out or
    all shifts through ``max_depth`` are true, the result reports the confirmed
    lower bound with ``sampled=True`` instead of claiming an exact depth.
    """

    max_depth, max_probes = _validate_caps(max_depth, max_probes)
    probes = 0
    if max_probes == 0:
        return DepthResult(depth=0, sampled=True, probes=0)

    first = _call_probe(probe, 1)
    probes += 1
    if not first:
        return DepthResult(depth=0, sampled=False, probes=probes)

    low = 1
    if max_depth == 1:
        return DepthResult(depth=low, sampled=True, probes=probes)

    shift = 2
    while True:
        if probes >= max_probes:
            return DepthResult(depth=low, sampled=True, probes=probes)
        outcome = _call_probe(probe, shift)
        probes += 1
        if not outcome:
            high = shift
            break
        low = shift
        if shift == max_depth:
            return DepthResult(depth=low, sampled=True, probes=probes)
        shift = min(shift * 2, max_depth)

    while high - low > 1:
        if probes >= max_probes:
            return DepthResult(depth=low, sampled=True, probes=probes)
        middle = (low + high) // 2
        outcome = _call_probe(probe, middle)
        probes += 1
        if outcome:
            low = middle
        else:
            high = middle

    return DepthResult(depth=low, sampled=False, probes=probes)


__all__ = ["DepthProbeError", "DepthResult", "measure_depth"]
