# 15 — LK101 torture fixtures, docs and performance

**Stage:** 1 · **Micro-step:** 15 · **Date:** 2026-12-18
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see git log)

## Goal

Verify LK101 on awkward inputs and the published performance limit on both backends.

## What changed

- Added lead and lag controls on an unsorted timezone-aware panel with differing entity ranges,
  missing values and categories.
- Added duplicate key, missing and non-time column, and singleton entity
  fixtures. Duplicate keys are inconclusive; invalid declarations are refused.
- Added the dedicated 20,000 by 50 performance benchmark requiring CLEAR, nine trials and under thirty seconds.
- Cached key columns during alignment and avoided unused unique value scans
  and scale computations during alteration.
- Documented LK101 proof, evidence, reasons and depth limits.

## What I learned

Repeatedly materializing whole key columns for each row makes alignment
quadratic. Numeric flips and missing trials also computed unused statistics.
Removing that overhead preserves seeded perturbations and comparison semantics.
Sorting inside the transform makes leads and lags meaningful on unsorted input.
Singleton panels have no future rows within each entity, limiting CLEAR coverage.

## Evidence

```text
Initial performance: pandas 46.755s, polars 48.395s (UNDETERMINED).
Targeted LK101 + frame/alter parity: 74 passed in 34.25s
uv run python -m benchmarks.performance
LK101 pandas 20000 x 50: 9.616s
LK101 polars 20000 x 50: 7.509s
make bench
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=3.281
GATE PASSED
```

Coverage tracing exceeded the cap; benchmark runs independently.
```text
make gate
384 passed in 12.07s; coverage 92.80%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=1.187
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

16 — verify LK101 depth transfer into LK202 and run the Stage 1 gate.
