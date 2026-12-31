# 51 — Exact publication windows

**Stage:** 3 · **Micro-step:** 51 · **Date:** 2026-12-31
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Make LK103 use the native timestamp precision when constructing publication
windows and proving the reproducibility of an affected feature.

## What changed

- Exact native datetimes retain their phase when subtracting publication
  delays and the target horizon. The open lower endpoint still excludes
  observations published precisely at the prediction origin.
- Declared durations use exact decimal conversion into whole microseconds.
  Target cadence retains the existing whole-microsecond contract.
- Guard precise temporal source alterations against outside-window changes.
  Repeated outputs and temporal witness values retain exact precision.

## What I learned

A timestamp's fractional phase and the elapsed duration between timestamps
are different properties. An hourly cadence can be regular even when each
origin is offset by one nanosecond. At an irregular boundary, a source only
999 ns old is unpublished under a one-microsecond delay. Rounding either
the window or the declared lag can hide a real dependency. An alteration
which changes already-published temporal values cannot establish the proof;
an ineffective window is explicitly inconclusive. The real station panel
and bin timing reports retain their previous evidence.

## Evidence

```text
Initial red: 14 failed, 2 passed in 3.34s
Source rebuild: 1 failed in 2.41s
Final targeted suite: 176 passed in 29.22s
1030 passed in 182.78s; coverage 92.13%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.151
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Performance: pandas 19.237s; polars 19.278s
32 real-data reports, 24 byte-identical originals and eight phase-offset controls
```

## Next micro-step

52 — validate the candidate using the full benchmark grid, isolated backend
installations and the saved real-data reports.
