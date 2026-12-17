# 07 — LK202 torture fixtures and docs

**Stage:** 1 · **Micro-step:** 07 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Harden LK202 against awkward but in-scope inputs, publish its detector page,
and confirm the benchmark stays green without changing the detector.

## What changed

- Added `tests/detectors/test_lk202_torture.py` (12 tests): `+05:45`
  timestamps, reversed row order, ten entities, NaN plus categorical columns,
  duplicate timestamps, and a one-row test set on both backends.
- Added `docs/detectors/lk202.md` and linked it from the detector index,
  covering the claim, scope rules, inferred time step (ADR-012), depth
  consumption (ADR-004), evidence, `UNDETERMINED` reasons, worked example, and
  limits.
- No detector code changed.

## What I learned

The fixtures exercise boundaries the unit tests did not. Timezone-aware
subtraction still yields a comparable duration; reversed rows do not affect the
split; duplicate timestamps contribute zero spacing and must not collapse the
inferred step; a one-row test set is still a complete scope. Ten entities
confirmed per-entity scopes ignore global row order.

Writing the page made two claims explicit. A negative measured gap is a leak,
and a test-only entity is `UNDETERMINED`, not `CLEAR`. If no positive spacing
exists, LK202 cannot convert `horizon` steps into a duration and refuses to
guess. Missing LK101 depth means a `CLEAR` proves only the horizon-only gap, so
the report states `depth_measured=false`. Normalising pandas timedeltas before
evidence encoding keeps pandas and polars results identical.

## Evidence

```text
$ uv run python -m benchmarks.run --filter lk202
lk202-no-gap-leak      pandas  LEAK  -> LEAK
lk202-gap-h-control    pandas  CLEAR -> CLEAR
false_alarms=0 recall=1.000 parity=1.000 determinism=1.000

$ make gate
257 passed, total coverage 92.56%
GATE PASSED
```

## Next micro-step

08 — implement per-entity quantile cutoff selection for LK101, with unit tests.
