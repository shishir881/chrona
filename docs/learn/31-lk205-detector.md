# 31 — LK205 cross-entity perturbation detector

**Stage:** 2 · **Micro-step:** 31 · **Date:** 2026-12-23
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Prove temporal cross-entity dependencies and training exposure to held-out
entities using isolated, reproducible perturbations.

## What changed

- Registered LK205 with goal-specific windows and seeded source-group
  sampling. Shared source/cutoff windows use one rerun.
- Reused schema-preserving alterations, verified effective changes, and
  added exact output-key alignment and native temporal cutoff ordering.
- Added core tests for both goals, sampled coverage, dtype-only features,
  missing inputs, native timestamp precision and isolated failures.
  ADR-027 describes the sampled scope.

## What I learned

Temporal leakage requires a change to a source entity's future values
to affect another entity's earlier output. Under entity holdout, any
held-out source observation can be forbidden in training features,
including observations outside the selected test rows. Grouping sampled
pairs by source allows one perturbation to check several affected
entities. The evidence records the sampled coverage and the exact
changed output cell. A valid trial preserves the input schema and
untouched values, so dtype conversion cannot serve as a leakage proof.
Exact temporal keys also prevent nanosecond differences from disappearing
during Python datetime conversion. Incomplete or irreproducible checks
remain uncertain.

## Evidence

```text
86 targeted tests passed; 4 precision tests passed
LK205 fast: 8 observations, max_s=7.905, GATE PASSED
LK205 full: 288 observations, max_s=7.774, GATE PASSED
823 passed in 188.21s
Total coverage: 91.61%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.374
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

32 — add LK205 torture fixtures, detector documentation and benchmark
verification.
