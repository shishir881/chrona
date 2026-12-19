# H8 — Stage 1 gate v2

**Stage:** 1 · **Micro-step:** H8 · **Date:** 2026-12-19
**Status:** green locally · **Branch:** `stage-1/proof-core`
**Commit:** this commit

## Goal

Revalidate the hardened detectors with the expanded grid, standalone timing,
and clean wheel installations.

## What changed

- CI and nightly run the dedicated 20k × 50 audit and flag timings above 25 s.
- Clean-install CI asserts the other backend is absent and requires real CLEAR
  verdicts from the three Stage 1 detectors.
- The initial full run exposed 18 pandas trailing rolling panel control
  failures. Direct expected-value comparison established misassociated output
  keys. Sorted both rolling recipes by entity/time and added an exact feature
  regression. See ADR-015.

## What I learned

A smaller gate missed a faulty benchmark control. The expanded panel tests
revealed that grouped rolling values were associated with incorrect timestamps
on interleaved pandas data. The intended centered and trailing windows remain
five rows wide. We reran the entire affected pair, retaining the 576 unchanged
observations. The combined full-grid report contains 720 unique actual
observations and records its provenance alongside the original red report.

## Evidence

```text
400 passed in 42.16s
Total coverage: 92.73%
GATE PASSED: lint, types, tests, benchmark
Revalidated full grid: 576 unchanged observations + 144 rerun observations
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=17.751
observations=720 minimum=720
GATE PASSED (revalidated full grid)
LK101 pandas 20000 x 50: 23.980s
LK101 polars 20000 x 50: 22.339s
0.0.0 pandas CLEAR
0.0.0 polars CLEAR
```

Hosted GitHub Actions returned HTTP 404. Clean installs passed locally on
Python 3.12; hosted clean-install, nightly, and CI timings remain unverified.

## Next micro-step

Integrate verified hardening into the existing Stage 2 branch, then resume
18 — LK102 isolated three-way comparison. Adapt its recipe to full regimes.
