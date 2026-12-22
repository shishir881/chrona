# 26 — LK203 torture fixtures and documentation

**Stage:** 2 · **Micro-step:** 26 · **Date:** 2026-12-22
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Verify that entity-overlap evidence remains correct for unusual identifiers
and split layouts, then document the exact contract.

## What changed

- Added thirty torture cases covering categorical labels, unsigned IDs,
  closely spaced floats, infinity, missing keys, mixed types and temporal
  identifiers.
- Checked unsorted row positions, repeated IDs, duplicate timestamps,
  bounded evidence, invalid splits and deterministic reports.
- Added and indexed the LK203 detector page, including reason codes,
  worked examples and declared limits.

## What I learned

Entity identifiers must be compared exactly. A numeric tolerance can merge
different identities, especially large integers or adjacent floating-point
values. Categorical columns contain labels whose physical codes can vary
between backends, so the proof uses the original labels. Null and NaN
values cannot identify an entity, whereas strings that resemble missing
sentinels are valid identifiers. Nanosecond temporal values may lose
precision during conversion, which makes an overlap claim unsafe.
The test for unsorted split positions also confirms that evidence is based
on original row positions, independent of pandas index labels or timestamp
ordering. The complete overlap count remains available even when only ten
IDs are displayed. The existing identity contract passed all fixtures.

## Evidence

```text
30 torture tests passed
88 targeted tests passed
LK203 fast: 4 observations, max_s=0.717, GATE PASSED
LK203 full: 144 observations, max_s=0.411, GATE PASSED
645 passed in 102.66s
Total coverage: 92.47%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.021
observations=40 minimum=40
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

27 — write LK204 exact-duplicate leakage and honest-control benchmark
recipes.
