# 57 — Panel scope red recipes and expanded review

**Stage:** 3 · **Micro-step:** 57 · **Date:** 2026-12-31
**Status:** done (red) · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Verify the expanded external review and establish red cases for pooled
versus independent temporal splits.

## What changed

- Added six paired panel-scope recipes and exact geometry tests.
- Recorded the conservative split scope contract in ADR-038.
- Added direct assertions for conflicting undeclared panel scopes.
- Queued newly verified defects in the progress tracker.

## What I learned

The same staggered split can leak for one pooled model and be honest for
independent entity models. A declared global scope must compare all train
and test timestamps. The undeclared, conflicting case should report
UNDETERMINED. Positive but insufficient global separation also matters
for LK202, independently of reversed temporal order.

Independent review probes confirmed sparse missing-value look-ahead,
unavailable target aliases, business-day gap conversion, NumPy
split rejection and eager panel-budget overruns. Supervised LK102 steps
currently lack the target during refit. The exact duplicate check and
strict horizon-only rule already have scoped contracts. Benchmark control
OUT_OF_SCOPE can escape the existing gate, so its handling needs review.
The named external archive was unavailable locally; direct reconstructions,
reports and logs are retained under `local-results/review-step57/`.

## Evidence

```text
35 passed in 2.84s
Undeclared split scope: 4 failed in 1.05s
observations=12 minimum=12
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000 max_s=0.311
GATE FAILED:
  - recall 0.000 < 0.950
  - undetermined 1.000 > 0.050
  - determinism 0.000 < 1.000
All checks passed!
105 files already formatted
Success: no issues found in 32 source files
```

Red is expected because the explicit scope argument is pending
implementation. The undeclared case currently returns CLEAR.

## Next micro-step

58 — implement the declared scope contract and restore the green gate.
