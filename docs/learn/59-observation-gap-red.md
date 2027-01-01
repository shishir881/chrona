# 59 — Observation-step boundary regressions

**Stage:** 3 · **Micro-step:** 59 · **Date:** 2027-01-01
**Status:** expected red · **Branch:** `stage-3/release`

## Goal

Establish whether an elapsed-time comparison can silently accept a split
that falls one observation short of the forecast horizon.

## What changed

Two pairs of LK202 recipes supply a business calendar and an irregular axis.
Each pair shares its data and last training row. The test starts one
observation earlier in the leak case. Geometry tests independently count
distinct timestamps per entity, including observations outside the split.
They cover both backends and every horizon, frequency and panel combination
in the full grid. A separate integration test checks the LK202 finding when
LK101 has measured a depth on interleaved entities.

## What I learned

Friday to Thursday spans six calendar days and four business observations.
A five-observation horizon still needs Friday's observation. On the
interleaved panel, the last B training row is 11 and its third future B
observation is row 17. Testing begins at row 16. The known depth therefore
already crosses the boundary, even though LK101 reports only a lower bound.
Inspecting the overall report would hide LK202's inconclusive finding behind
LK101's leak verdict.

## Evidence

```text
35 passed in 3.49s
false_alarms=0 recall=0.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=0.983
observations=8 minimum=8
2 failed, 10 deselected in 8.49s
```

Red is expected. All four short-gap observations cleared, and both pooled
regressions returned UNDETERMINED.

## Next micro-step

60 — implement observation-step comparisons and verify the exact boundaries.
