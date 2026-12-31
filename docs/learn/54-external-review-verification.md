# 54 — External review verification

**Stage:** 3 · **Micro-step:** 54 · **Date:** 2026-12-31
**Status:** expected red · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Independently verify the review's allegations against the prepared 0.1.1
candidate before authorizing publication.

## What changed

- Saved independent reproductions and canonical reports locally.
- Recorded confirmed release blockers and follow-up micro-steps.

## What I learned

The three quantile boundaries on a 100-row series are 29, 49 and 79.
A conditional lead beginning at row 80 or occurring only at row 41
can escape every comparison. Modifying the exact next input row
independently proved that its earlier output changed. The existing
report already gives cutoff counts, but public claims need to match
finite perturbation coverage.

LK201 clears the staggered panel split when each entity is ordered.
For a shared model, February predictions would use April training
data. Separate models could legitimately train independently, so the
scope must be declared. LK202 shares the per-entity split scope.
Dropping nulls after a lag returns an explicit alignment refusal.
Hypothesis properties promised by the plan are absent.

The current full benchmark covers 26 recipes across regimes. Native
publication precision is fixed, the benchmark report is refreshed,
and PyPI 0.1.0 is published. Hosted runs for the patch are pending.

## Evidence

```text
Conditional and pooled-panel assertions: 8 failed in 4.67s
LK103 precision: 10 passed, 46 deselected in 3.74s
LK101 timing plan: 2 passed, 47 deselected in 2.68s
Current revision workflow runs: 0
```

The red outcome is expected and blocks publication.

## Next micro-step

55 — add conditional-leak benchmark recipes and honest controls.
