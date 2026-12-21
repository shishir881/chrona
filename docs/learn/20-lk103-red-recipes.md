# 20 — LK103 publication-lag red recipes

**Stage:** 2 · **Micro-step:** 20 · **Date:** 2026-12-19
**Status:** red (expected) · **Branch:** `stage-2/declared-context`
**Commit:** `2f26dd8`

## Goal

Establish publication-delay leak and honest-control pairs for both timestamp
semantics before implementing LK103.

## What changed

- Added `benchmarks/recipes/lk103.py` with four cases and full-regime builders.
- Registered LK103 recipes and increased minimum observation counts for the
  expanded registry.
- Added direct publication-time checks on both backends across all regimes.
  ADR-018 records the daily cadence boundary and frame length.

## What I learned

A measured value can be unavailable at prediction time even if its timestamp
is in the past. With a six-hour publication lag, origin rows must read a value
at least six hours old. Target rows represent predictions made a horizon
earlier, so their required shift is six hours plus the horizon. The target
leak deliberately accounts for the publication delay alone, isolating the
missing horizon. Daily data rounds six hours up to one observation step.
Using 64 rows per entity leaves meaningful values even for the longest control
shift of 30 hourly steps. The recipe test checks each nonmissing value's actual
source timestamp and whether its publication precedes the prediction origin.

## Evidence

```text
30 passed in 1.53s
$ python -m benchmarks.run --filter lk103
lk103-origin-short-lag-leak      pandas  LEAK  UNDETERMINED  0.221 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.221
observations=8 minimum=8
GATE FAILED
ValueError: unknown detector code(s): LK103
```

Expected red: all eight fast and all 288 full observations report the unknown
detector error. Ruff and mypy passed.

## Next micro-step

21 — implement LK103's isolated unpublished-window perturbation comparison and
its core tests.
