# 32 — LK205 torture fixtures and documentation

**Stage:** 2 · **Micro-step:** 32 · **Date:** 2026-12-25
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Validate cross-entity perturbation proofs on awkward panels and document the
exact LK205 contract.

## What changed

- Added 37 both-backend torture tests for irregular/unsorted panels, disjoint
  ranges, singleton entities, missing keys, mixed and categorical IDs,
  one-row holdout splits, schema-preserving changes, nanosecond alignment,
  unsupported cells, isolated failures, shifted keys, sampled coverage and
  invalid splits.
- Added and indexed `docs/detectors/lk205.md`; ADR-028 records
  mixed-identity, unsupported-cell and future-time time-axis choices.
- No detector source changed: the existing contract passed every fixture.

## What I learned

Mixed numeric entity IDs such as `True` and `1` are not merged; choosing one
ordering could invent a source pair, so LK205 returns `UNDETERMINED`. Distinct
string labels remain exact. Unsupported input columns cannot produce `CLEAR`,
but they must not erase a `LEAK` already proved through supported columns. A
one-row holdout test still exposes its entire held-out entity, because
training could see rows outside the split. One sampled source entity can cover
several affected entities, while `sampled=True` limits `CLEAR` to reported
coverage. Native nanosecond keys preserve cutoffs and align reordered outputs
even when JSON timestamps differ between backends.

## Evidence

```text
37 new LK205 torture tests passed
129 targeted tests passed in 69.06s
LK205 fast: 8 observations, max_s=7.279, GATE PASSED
LK205 full: 288 observations, max_s=7.213, GATE PASSED
860 passed in 193.61s
Total coverage: 91.86%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=6.403
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Stage 2 is complete; begin Stage 3 with CLI, docs and release 0.1.0 once a
micro-step 33 scope is recorded.
