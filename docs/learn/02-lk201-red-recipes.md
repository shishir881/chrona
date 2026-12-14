# 02 — LK201 red recipes

**Stage:** 1 · **Micro-step:** 02 · **Date:** 2026-12-14
**Status:** red (expected) · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Add the LK201 leak/control pair to the benchmark and show the leak case is not
`LEAK` yet.

## What changed

- Added `benchmarks/recipes/lk201.py` with pair 7: a shuffled split (leak) and a
  chronological split (control) on one 24-row frame.
- Both use 12/12 sizes, so only membership changes; the leak interleaves odd/even
  rows, so early test rows precede the latest train row.
- Registered the recipes in `benchmarks/recipes/__init__.py`.

## What I learned

A leak recipe must fail for the right reason. The harness runs only
`detectors=["LK201"]`, so the unknown detector raises `ValueError` and the case
records `UNDETERMINED` with `unknown detector code(s): LK201`. Nothing is
silently `CLEAR`, and the control fails the same way.

Pair 7 also proves the split is the only difference: only `SplitIndices`
changes; frame, row count, entity set, and sizes are identical. If the shuffled
case later turns green while the control does too, the detector is not reading
order.

## Evidence

```text
$ uv run python -m benchmarks.run --filter lk201
case                             backend expected     verdict            sec   det
lk201-shuffled-split-leak        pandas  LEAK         UNDETERMINED     0.000 False
lk201-shuffled-split-leak        polars  LEAK         UNDETERMINED     0.000 False
lk201-chronological-control      pandas  CLEAR        UNDETERMINED     0.000 False
lk201-chronological-control      polars  CLEAR        UNDETERMINED     0.000 False

false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000
GATE FAILED: recall 0.000 < 0.950; undetermined 1.000 > 0.050; determinism 0.000 < 1.000
reason: ValueError: unknown detector code(s): LK201
```

Red is expected: LK201 lands in micro-step 03.

## Next micro-step

03 — implement LK201 plus unit tests so the shuffled case is `LEAK` and the
control `CLEAR`.
