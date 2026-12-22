# 27 — LK204 exact-duplicate red recipes

**Stage:** 2 · **Micro-step:** 27 · **Date:** 2026-12-22
**Status:** red (expected) · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Create a reproducible exact duplicate across otherwise disjoint train and
test row positions, with an honest paired control.

## What changed

- Added and registered the LK204 exact-duplicate and unique-row recipes.
- Supported both backend adapters and every benchmark horizon, cadence,
  panel size and seed. Increased the required observation counts.
- Verified full row tuples independently of Chrona's row hashes, including
  native schemas, train/test positions, control time gap and the single
  copied row. ADR-024 documents the recipe contract.

## What I learned

Duplicated observations can leak across a split even when its row positions
are disjoint. A full-row check includes the timestamp, target, entity and
all feature values. The honest case uses 64 observations per entity with
training on the first 16 timestamps and testing on the final 16. Its
33-step gap meets every benchmark horizon. The leaking case copies the
first training row into the first test position, preserving all other
values and split positions. The timestamp is copied too, so temporal
overlap naturally arises. The targeted recipe runs LK204 alone. Checking
actual row tuples in the fixture establishes the expected answer before
implementing the hashing algorithm.

## Evidence

```text
32 passed
lk204-exact-duplicate-leak pandas LEAK UNDETERMINED 0.493 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.493
observations=4 minimum=4
GATE FAILED
ValueError: unknown detector code(s): LK204
```

Expected red for all four fast and 144 full observations. Ruff and mypy passed.

## Next micro-step

28 — implement exact cross-split duplicate detection and core proof tests.
