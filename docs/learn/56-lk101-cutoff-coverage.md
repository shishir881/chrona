# 56 — LK101 cutoff coverage

**Stage:** 3 · **Micro-step:** 56 · **Date:** 2026-12-31
**Status:** done (green) · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Catch the conditional lead recipes with deterministic, bounded coverage and
make the CLEAR claim reflect the completed trial plan.

## What changed

- Kept the original quantiles and added final usable, unusual-observation
  and seeded gap cutoffs. Published boundary and trial coverage in scope.
- Added supplemental flip and noise, plus missing fallback. Accelerated
  finite Float64 alterations with exact scalar-path equivalence tests.
- Updated the public claim, ADR-037 and performance coverage assertion.

## What I learned

Ranking numerical departures chooses candidate boundaries; only a repeated
effective perturbation establishes a leak. A sampled result must disclose
how many eligible boundaries were compared. The first expanded performance
check exceeded 30 seconds. Batched numeric alterations and reuse of guarded
positions restored the cap. A second reproduction showed that flipping an
unrelated nonzero column could leave a zero-valued future source untouched.
Both flip and noise now run at supplemental boundaries.

## Evidence

```text
Conditional benchmark: 12 observations, recall=1.000
Panel: 12 observations, max_s=28.825
21 targeted tests passed; 7 alteration/fallback tests passed
LK101 pandas 20000 x 50: 18.948s
LK101 polars 20000 x 50: 28.234s
Repeat: pandas 19.205s; polars 15.693s
1073 passed in 211.75s
Total coverage: 92.31%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.493
observations=64 minimum=64
GATE PASSED: lint, types, tests, benchmark
```

Both runtime runs passed. The first Polars run triggered the 25-second review
flag. The pooled-panel split blocker remains open.

## Next micro-step

57 — add pooled-panel LK201/LK202 red recipes and independent-model controls.
