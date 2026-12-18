# 17 — LK102 red recipes

**Stage:** 2 · **Micro-step:** 17 · **Date:** 2026-12-18
**Status:** red (expected) · **Branch:** `stage-2/declared-context`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Isolate fit-order leakage in a stateful transformer and establish the failing
benchmark before implementing LK102.

## What changed

- Added `benchmarks/recipes/lk102.py` with a fitted scikit-learn pipeline
  containing a `StandardScaler`.
- Both cases use 24 hourly rows, one numeric feature `x`, and the same 12/12
  chronological split. The control fits on the first 12 rows and the leak
  fits on all 24 rows.
- Registered both cases and updated `PROGRESS.md`.

## What I learned

A scaler learns its mean and variance during `fit`. Even when the split is
chronological, fitting on all rows makes training features depend on the test
period. Here the training mean is 5.5 while the full-data mean is 11.5 on both
backends. The fitted objects are passed directly to `audit` so the next step
can compare their actual outputs with independently cloned and refitted
references. The three-way comparison is essential because different reference
outputs alone establish sensitivity to fit order, without proving which rows
were used to fit the supplied estimator.

## Evidence

```text
$ .venv/bin/python -m benchmarks.run --filter lk102
GATE FAILED:
  - recall 0.000 < 0.950
  - undetermined 1.000 > 0.050
  - determinism 0.000 < 1.000
case                             backend expected     verdict            sec   det
lk102-all-data-fit-leak          pandas  LEAK         UNDETERMINED     0.000 False
lk102-all-data-fit-leak          polars  LEAK         UNDETERMINED     0.000 False
lk102-train-only-control         pandas  CLEAR        UNDETERMINED     0.000 False
lk102-train-only-control         polars  CLEAR        UNDETERMINED     0.000 False

false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.000
```

Every observation records `ValueError: unknown detector code(s): LK102`.
Red is expected until the detector is registered.

## Next micro-step

18 — implement the isolated LK102 three-way comparison and core tests.
