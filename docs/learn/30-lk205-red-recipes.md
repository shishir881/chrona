# 30 — LK205 cross-entity red recipes

**Stage:** 2 · **Micro-step:** 30 · **Date:** 2026-12-23
**Status:** red (expected) · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Establish cross-entity future-time and unseen-entity holdout leak/control
pairs before implementing LK205.

## What changed

- Added four recipes with full regime support and increased the benchmark
  observation minima to 52 fast and 1872 full.
- Verified exact feature values, source interventions, key alignment, split
  membership and temporal gaps on both backends.
- ADR-026 records the two-entity minimal regime and holdout scope.

## What I learned

A feature can depend on another entity's future observations even while
its own entity's future values are irrelevant. The future-time leak
averages other entities at the next timestamp, while the control uses
contemporaneous peers. Holdout leakage has a different boundary: training
features must remain independent of held-out entity values. Both holdout
transforms use a first-timestamp snapshot, so they are time-causal.
The leak uses held-out entities and the control uses training entities.
The held-out snapshot occurs before the selected test rows, which tests
entity membership across the full input rather than just test positions.
The feature tests intervene on individual source observations to establish
these dependencies directly, while the honest split retains a sufficient
temporal gap.

## Evidence

```text
58 passed
lk205-future-time-leak pandas LEAK UNDETERMINED 0.485 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.485
observations=8 minimum=8
GATE FAILED
ValueError: unknown detector code(s): LK205
```

Expected red on all eight fast and 288 full observations. Ruff and mypy passed.

## Next micro-step

31 — implement isolated cross-entity perturbation proofs and deterministic
pair sampling for both declared goals.
