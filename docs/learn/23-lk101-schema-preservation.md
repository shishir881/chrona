# 23 — Schema-preserving look-ahead

**Stage:** 2 · **Micro-step:** 23 · **Date:** 2026-12-21
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Prevent an unrelated change in input representation from becoming a look-ahead
proof. Require actual future value changes and apply the same rule to depth.

## What changed

- The backend adapters validate proposed alterations against native dtypes
  and outside-window values, restoring rejected columns from the source.
- LK101 records effective columns and requires an effective trial for every
  sampled nonempty window. A failed depth probe retains the original proof
  and leaves the depth incomplete.
- Regression fixtures cover integer dtype features, true integer leads,
  unalterable windows and ineffective depth probes on both backends.

## What I learned

A causal transform can inspect its input schema. Pandas missing-value
perturbations can promote integer columns to floating point and thereby
change earlier outputs. Restoring the invalid column preserves interventions
on other columns. An unchanged trial provides no evidence about future
dependency. If all modes fail in a nonempty window, the verdict is
UNDETERMINED. Depth probes require effective changes to witness columns,
because ineffective probes could suggest a falsely precise boundary.
Native numeric buffers make these checks efficient. Polars physical category
codes also preserve the original scalar representation.

## Evidence

```text
Initial regression: 3 failed, 1 passed
Targeted regression: 6 passed
561 passed in 93.38s
Total coverage: 92.22%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=6.608
observations=36 minimum=36
GATE PASSED: lint, types, tests, benchmark
LK101 targeted: 12 observations, max_s=6.511, GATE PASSED
Panel: 24 expected verdicts, parity=1.000 determinism=1.000 max_s=12.558
LK101 pandas 20000 x 50: 23.370s
LK101 polars 20000 x 50: 18.482s
```

## Next micro-step

Write the LK203 entity-overlap leak recipe and honest control, and verify
the expected red benchmark.
