# 14 — LK101 depth measurement

**Stage:** 1 · **Micro-step:** 14 · **Date:** 2026-12-18
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

After LK101 proves a leak, measure how many future time steps the feature reads
and publish that depth for LK202 through the evidence store.

## What changed

- LK101 now measures depth only after a perturbation difference proves `LEAK`.
  The probe advances the cutoff through the affected entity's future
  timestamps, reruns the transform in isolation, and checks whether the
  affected output row and column still change.
- `measure_depth` receives `max_depth = future_count + 1` and a probe budget
  derived from the remaining time and observed run duration. Exact results and
  budget-limited lower bounds are distinguished.
- The finding records `depth_k`, `depth_sampled`, `depth_probes`, and
  `depth_lower_bound` when sampled. The confirmed depth is stored as
  `lookahead_depth` for LK202. A probe failure
  records `depth_error` but never downgrades the proven `LEAK`.
- Added depth assertions for the lead, centered-window, global-mean, and
  per-entity cases, plus sampled, failed-probe, and zero-future tests.

## What I learned

Depth is relative to the first affected row, so the first probe's cutoff must be
that row's timestamp, not the next future timestamp. The off-by-one initially
under-reported every depth. Measuring only after a proof keeps controls cheap,
and a sampled lower bound must stay labelled rather than being presented as
exact.

## Evidence

```text
uv run pytest tests/detectors/test_lk101.py -q
25 passed in 9.96s

uv run python -m benchmarks.run --filter lk101
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=2.067
GATE PASSED

make gate
372 passed, coverage 92.71%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=2.013
GATE PASSED
```

## Next micro-step

15 — add LK101 torture fixtures, the detector docs page, and the performance
cap.
