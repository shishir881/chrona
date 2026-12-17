# 11 — Budget-aware depth search

**Stage:** 1 · **Micro-step:** 11 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Find the largest look-ahead shift for a confirmed leak under a probe budget,
returning a lower bound when the exact boundary is unknown.

## What changed

- Added `src/chrona/perturb/depth.py` with frozen `DepthResult`, `measure_depth`,
  and `DepthProbeError`.
- `probe(k)` reports whether altering rows from shift `k` still changes the
  target. The helper finds the last true shift of this prefix via exponential
  then binary search.
- `DepthResult` reports `depth`, `sampled`, and `probes`, with `exact` and
  `depth_lower_bound` properties.
- Added 24 unit tests covering exact boundaries, immediate/zero depths, probe
  order, budget exhaustion, depth caps, invalid inputs, probe failures, and
  frozen results.
- Exported the helper and result from `src/chrona/perturb/__init__.py`.

## What I learned

Depth search preserves two facts: the best proven lower bound and whether the
proof is complete. A true probe at shift `k` proves depth is at least `k`. Only
a false probe above it brackets the boundary; binary search then finds the
largest true shift. If budget or `max_depth` stops first, `sampled=True` keeps
`depth` an explicit lower bound, enforcing ADR-003.

Probe failures raise `DepthProbeError` naming the shift for exceptions or
non-booleans; budget exhaustion never raises. With zero budget the helper makes
no calls and returns lower bound zero with `sampled=True`.

Injected probes keep this unit deterministic and fast: no sleeps, workers, or
wall-clock assertions. LK101 can translate its time budget into `max_probes`
and publish the sampled lower bound to LK202.

## Evidence

```text
$ uv run pytest -q tests/unit/test_depth.py
24 passed

$ make gate
347 passed, total coverage 93.98%
GATE PASSED
```

## Next micro-step

12 — add LK101 red leak recipes for recipe pairs 1–3.
