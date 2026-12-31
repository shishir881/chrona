# 55 — Conditional LK101 red recipes

**Stage:** 3 · **Micro-step:** 55 · **Date:** 2026-12-31
**Status:** done (red) · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Turn the conditional look-ahead review findings into reproducible
benchmark pairs and independently verify each recipe before changing LK101.

## What changed

- Registered late, tail and rare-event lead/lag recipes.
- Added exact feature-value tests on both backends across all regimes.
- Raised the benchmark observation minima to 64 fast and 2304 full.

## What I learned

Three fixed quantiles miss a dependency active after the last selected
boundary or at an isolated position between boundaries. Each pair uses
100 observations per entity and differs only in the shift direction.
The late and tail features activate at zero-based origins 80 and 98.
The rare feature activates at origin 41, where x equals 1000. Independent
recipe calculations caught a panel fixture issue: globally increasing
synthetic x values would activate additional threshold events. The rare
recipe now assigns per-entity ordinal values, ensuring exactly one
activation per entity. The expanded benchmark rejects the current
detector while all honest controls remain CLEAR.

## Evidence

```text
35 passed in 7.59s
All checks passed!
102 files already formatted
Success: no issues found in 32 source files
Targeted: six LEAK expected -> CLEAR; six controls CLEAR
false_alarms=0 recall=0.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=5.658
observations=12 minimum=12
GATE FAILED: recall 0.000 < 0.950
Expanded: observations=64 minimum=64
false_alarms=0 recall=0.812 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.586
LK101 recall=0.500
```

Red is expected. The release remains blocked until the green correction.

## Next micro-step

56 — correct cutoff coverage, document its finite limits and validate runtime.
