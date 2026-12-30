# 49 — Exact native time keys

**Stage:** 3 · **Micro-step:** 49 · **Date:** 2026-12-30
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Preserve the full native precision of LK101 time keys, so perturbation
proofs compare the actual prediction origins on pandas and Polars.

## What changed

- The frame adapter aligns native datetime and duration keys losslessly,
  including reordered rows, and compares temporal features and repeated
  outputs at their original precision.
- Cutoff selection, future-window alterations, affected-row lookups and
  depth probes retain exact ticks where microsecond scalars would lose
  information. The ordinary timestamp fast path remains available.
- Regression cases cover rewritten keys, distinct nanosecond origins,
  timezone-aware panels, duration axes and temporal feature differences.

## What I learned

Python datetime conversion can discard nanoseconds even when the original
dataframe distinguishes every timestamp. That makes distinct keys appear
identical and can conceal a changed output timestamp. Comparing exact
native keys verifies the transform's row identity before comparing values.
The same precise cutoff must govern both the altered window and the output
prefix. Exact timestamps in evidence make the proof reproducible. A
separate ordered split exposed nanosecond precision loss in LK201 and
LK202. Those detectors need their own correction before release.

## Evidence

```text
Red: 6 failed, 37 deselected in 6.09s
Green: 6 passed, 37 deselected in 5.94s
Targeted suite: 158 passed in 24.63s
991 passed in 206.32s; coverage 92.01%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.356
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Performance: pandas 21.192s; polars 18.894s
179499 real rows: four schema-valid, byte-identical reports under 60s
```

## Next micro-step

50 — correct native timestamp ordering and gap measurements in LK201 and
LK202, starting with the reproduced eight-row split.
