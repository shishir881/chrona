# 52 — Release candidate validation

**Stage:** 3 · **Micro-step:** 52 · **Date:** 2026-12-31
**Status:** done locally · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Revalidate the candidate after the native timestamp fixes using the complete
benchmark, independently installed wheels, and saved real-data audits.

## What changed

- Recorded the full benchmark, dependency versions, wheel checksum and gate
  logs under `local-results/release-step52/`.
- Verified both backend-only installations and 148 saved real-data reports.

## What I learned

The full grid varies
forecast horizon, frequency, panel size, seed and backend. The clean
candidate revision `decf7da` passed every observation, each with two
schema-validated, byte-identical audit reports. The wheel was built at
version 0.1.0. Offline installation failed because the cache lacked
compatible packages, so fresh online installations were used. Each
installation passed the CLI smoke test and all 26 baseline recipes,
including all eight detectors. Saved real-data reports round-tripped
canonically and matched expected verdicts on both backends. The
performance cap passed even while the full benchmark was running.
Current-revision hosted validation remains pending.

## Evidence

```text
Full: observations=1872 minimum=1872
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=13.314
GATE PASSED
0.1.0 pandas: LEAK, CLEAR, CLI CLEAR, strict exit 2
0.1.0 polars: LEAK, CLEAR, CLI CLEAR, strict exit 2
pandas 26 passed
polars 26 passed
All checks passed!
101 files already formatted
Success: no issues found in 32 source files
1030 passed in 198.67s (0:03:18)
Total coverage: 92.17%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.761
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
LK101 pandas 20000 x 50: 17.081s
LK101 polars 20000 x 50: 16.257s
```

## Next micro-step

53 — prepare the patch release and verify hosted validation before publication.
