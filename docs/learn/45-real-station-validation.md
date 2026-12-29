# 45 — Real station validation

**Stage:** 3 · **Micro-step:** 45 · **Date:** 2026-12-29
**Status:** done (full-scale limitations recorded) · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Reproduce station-594 preprocessing and inspect Chrona CSV and JSON findings.

## What changed

- Added `examples/river_validation.py` to export both gap fills, chunk and
  partition assignments, scaled levels and eligible forecast origins.
- Audited the reconstructed scaler and split against leaking controls.
- Saved local JSON, text, plots and a perturbation witness. Audit reports
  passed schema validation and canonical serialization round-trip.

## What I learned

The notebook yields 52 training chunks and six test chunks, with
117,024 and 52,731 forecast origins. The 7-hour 20-minute
split gap passes the horizon-only check. Linear interpolation with limit
six can fill the beginning of a long outage using a distant future reading.
A full-series Polars retry proved a 102-step depth lower bound, or 17 hours.
The pandas full-series interpolation also proved leakage but timed out
measuring depth. Pandas forward fill remained inconclusive after retry;
its selected-window control and the full Polars control completed as CLEAR.
A held-out test window also proved interpolation leakage at 2024-11-13
07:00 on both backends. Real-scale repeatability and integrated gap
measurement remain open.

## Evidence

```text
179499 bins; 7934 missing before fill; 6589 after either fill
22 valid audit reports; selected gaps: LEAK/CLEAR both backends
Full Polars interpolation 180s budget: LEAK, depth_k=102
Full pandas forward fill: UNDETERMINED (code_timeout)
Initial gate: 961 passed; parity=0.962 determinism=0.981 (FAIL)
Retry: 961 passed in 193.42s; coverage 92.19%; 52 observations
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.294
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

46 — investigate full-series runtime, incomplete depth and repeatability;
replay LK101 and LK202 together on the notebook split.
