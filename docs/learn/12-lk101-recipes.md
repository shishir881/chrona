# 12 — LK101 red recipes

**Stage:** 1 · **Micro-step:** 12 · **Date:** 2026-12-17
**Status:** red (expected) · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Add playbook pairs 1–3 for feature-code look-ahead and show every leak case is
red because LK101 is not implemented yet.

## What changed

- Added `benchmarks/recipes/lk101.py` with pairs 1–3 on identical 24-row hourly
  frames:
  1. `shift(-1)` leak vs `shift(1)` control.
  2. Centered rolling mean leak vs trailing rolling mean control.
  3. Whole-series mean leak vs causal expanding-mean control.
- Shared top-level Narwhals transforms return keys plus `feature` for alignment
  on both backends; only the feature step differs.
- Registered all six cases in `benchmarks/recipes/__init__.py`.

## What I learned

Each pair isolates one leakage shape: a one-row lead, a centered window reading
two future rows, and a global aggregate mixing future values into every row.
Controls use only current and past data, so they can be `CLEAR`. Top-level,
backend-neutral transforms keep recipes deterministic and picklable. Red is
expected: `LK101` is unregistered, so all six cases are `UNDETERMINED` with
`unknown detector code(s): LK101`.

## Evidence

```text
$ uv run python -m benchmarks.run --filter lk101
lk101-shift-neg1-leak          pandas  LEAK   UNDETERMINED  0.000 False
lk101-shift-neg1-leak          polars  LEAK   UNDETERMINED  0.000 False
lk101-centered-rolling-leak    pandas  LEAK   UNDETERMINED  0.000 False
lk101-centered-rolling-leak    polars  LEAK   UNDETERMINED  0.000 False
lk101-global-mean-leak         pandas  LEAK   UNDETERMINED  0.000 False
lk101-global-mean-leak         polars  LEAK   UNDETERMINED  0.000 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000
GATE FAILED: recall 0.000 < 0.950; undetermined 1.000 > 0.050; determinism 0.000 < 1.000
```

## Next micro-step

13 — implement the LK101 detector core and unit tests so leaks fail and
controls pass.
