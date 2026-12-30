# 48 — Full-series audit performance

**Stage:** 3 · **Micro-step:** 48 · **Date:** 2026-12-30
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Reduce realistic LK101 audit runtime while preserving the proof, budget
semantics and release thresholds.

## What changed

- Profiled a 20,000-row river slice. Repeated key alignment and canonical
  encoding dominated the leaking audit.
- Added native comparison paths for Float64 and compatible naive datetimes,
  checking the full key array and uniqueness, symmetric tolerances, missing
  values and row-major evidence. Exact repeated arrays bypass hashing;
  other representations retain scalar fallbacks. Reused global time masks.
- Added regression tests for precision fallback, duplicate keys, reordered
  rows, comparison semantics, and equality of seeded native/scalar trials.

## What I learned

Validating every row need not require Python scalar conversion each time.
The optimized station-594 integrated runs completed within the default
60-second budget, retaining the full earlier evidence and depth 102. The
372,111-row station-665 grid also completed a causal check and deliberate
future-row proof within that budget. Runtime remains input-dependent.
The precision fallback inspection reproduced an existing false CLEAR for
a one-nanosecond timestamp rewrite, including on the baseline commit.
Step 49 tracks exact time-key fidelity as a release blocker.

## Evidence

```text
179499 rows: pandas linear 35.021/31.163s; polars 27.745/25.879s
pandas causal 13.369/13.512s; polars 10.554/11.263s
372111 rows: all four runs completed under 60s
12 schema-valid reports; identical repeat pairs and prior evidence
977 passed in 166.00s; coverage 92.04%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.517
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Performance: pandas 22.993s; polars 22.006s
```

## Next micro-step

49 — correct the reproduced sub-microsecond time-key fidelity defect.
