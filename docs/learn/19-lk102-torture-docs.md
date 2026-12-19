# 19 — LK102 imputer, step attribution and torture fixtures

**Stage:** 2 · **Micro-step:** 19 · **Date:** 2026-12-19
**Status:** green · **Branch:** `stage-2/declared-context`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Complete LK102's promised recipes, multi-step evidence and awkward-input tests.

## What changed

- Added the mean-imputer leak/control pair in all declared regimes.
- Implemented independent fitted-prefix comparisons for proven pipeline leaks.
- Added 39 torture and worker-contract tests, including sparse categorical
  outputs, missing values, unsorted rows, one test row and seeded randomness.
- Added `docs/detectors/lk102.md` and ADR-017.

## What I learned

The first differing step is an observed output divergence along the fitted
pipeline. It is possible for imputers to learn the same mean but scalers to
learn different variances, so the scaler is the first differing step. It is
also possible for an early user prefix to match neither reference while the
complete pipeline matches the all-data output. Evidence records whether the
prefix itself matches that reference. The complete three-way comparison remains
the verdict rule. An intermediate output with unsupported scalar values leaves
attribution unknown, while the reproducible complete output proof stays valid.
Direct worker-contract tests exercise normalization and independent clones
under coverage in addition to the isolated audit tests.

## Evidence

```text
$ make gate
459 passed in 33.05s
Total coverage: 92.90%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=3.310
observations=28 minimum=28
GATE PASSED: lint, types, tests, benchmark
$ full benchmark --filter lk102
observations=288 minimum=288
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=3.143
GATE PASSED
```

## Next micro-step

20 — add LK103 publication-lag red recipes for origin and target row semantics.
