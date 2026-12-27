# 36 — Executable examples and river case study

**Stage:** 3 · **Micro-step:** 36 · **Date:** 2026-12-27
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Provide runnable examples that demonstrate reproducible leakage proofs on
both backends, including real river preprocessing.

## What changed

- Added a quickstart notebook covering LK101 and LK102 and a two-station
  panel demo covering LK205 and LK203.
- Added a river case study with a synthetic default and optional local
  station CSV. It reproduces the notebook's ten-minute resampling and
  bounded gap fill, comparing linear interpolation with causal forward fill.
- Linked the examples and documented the real-data witness without storing
  the raw measurements.

## What I learned

The Kamala workflow interpolates gaps before constructing LSTM sequences.
Linear interpolation may use a measurement after the prediction origin.
A causal forward fill instead uses an already observed value. On the supplied
station CSV, 176,626 observations became 179,499 ten-minute bins, matching
the notebook's preprocessing. Selecting the first isolated short gap in an
otherwise observed 96-row window makes the intervention interpretable.
The actual LK101 witness is from that window; Chrona's tabular audit cannot
certify the original model training or its three-dimensional sequence inputs.
The synthetic fallback keeps the example independently reproducible.

## Evidence

```text
Notebook cells: LEAK, CLEAR, LEAK, CLEAR (both)
Panel: LEAK, CLEAR, LEAK, CLEAR (both)
Real and synthetic river: LEAK, CLEAR (both)
Real cutoff: 2022-09-20T01:50:00; depth lower bound=1
Strict docs build: 1.82s
957 passed in 102.58s
Total coverage: 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=3.428
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

37 — publish the full benchmark results with the audited commit hash.
