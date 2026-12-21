# 24 — LK203 entity-overlap red recipes

**Stage:** 2 · **Micro-step:** 24 · **Date:** 2026-12-21
**Status:** red (expected) · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Establish a shared-entity leak and a genuinely unseen-entity control before
implementing the detector for the declared new-entity prediction goal.

## What changed

- Added LK203's paired recipes and registered both in the benchmark harness.
- Supported the full horizon, cadence, panel and seed grid, using two
  entities for the minimal holdout regime. ADR-022 explains this choice.
- Increased the minimum observation counts to 40 fast and 1440 full.
- Added tests that inspect actual entity membership, timestamps, split
  sizes, disjoint row positions and identical source frames across backends.

## What I learned

An evaluation of unseen entities can have disjoint train and test row
positions and still reuse the same entities. The two recipes hold the
training partition fixed and change precisely which entities supply the
test rows. Both select early training observations and later test
observations with a 33-step gap, satisfying the temporal separation for
every tested horizon. An honest unseen-entity control needs at least two
entities, so the smallest grid regime uses a pair. The larger regime uses
ten entities and holds out five. Chrona's result must depend on the
declared generalization goal, since predicting future observations for
known entities permits entity overlap.

## Evidence

```text
32 passed
lk203-entity-overlap-leak pandas LEAK UNDETERMINED 0.423 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.423
observations=4 minimum=4
GATE FAILED
ValueError: unknown detector code(s): LK203
```

Expected red on all 4 fast and 144 full observations. Ruff and mypy passed.

## Next micro-step

25 — implement LK203 and test both declared evaluation goals.
