# H1 — Stage 1 correctness regressions

**Stage:** 1 · **Micro-step:** H1 · **Date:** 2026-12-18
**Status:** red (expected) · **Branch:** `stage-1/hardening`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Reproduce all three correctness defects identified by section 11 of the revised
build playbook before changing detector behavior.

## What changed

- Added `tests/integration/test_stage1_hardening.py` with three public audit
  regressions, each exercised on pandas and polars.
- Updated `PROGRESS.md` with H1–H8 and paused Stage 2.
- Recorded the branch and integration decision in `docs/decisions.md`.

## What I learned

Shifting every output timestamp by 30 days leaves no rows before the cutoffs.
Comparing two empty slices currently passes, so LK101 can report CLEAR without
checking a single feature value. Next, requesting LK202 before LK101 currently
makes the gap check use depth zero, even when a later check proves a lead.
Finally, a panel with one-step and three-step leads demonstrates why stopping
at the first affected entity misses deeper leakage. The panel's three-step gap
satisfies horizon one plus depth one, but fails the required four-step gap.

## Evidence

```text
$ .venv/bin/pytest -q tests/integration/test_stage1_hardening.py
FFFFFF [100%]
# Both backends, excerpt of failed assertions:
assert <Verdict.CLEAR: 'CLEAR'> is <Verdict.UNDETERMINED: 'UNDETERMINED'>
assert <Verdict.CLEAR: 'CLEAR'> is <Verdict.LEAK: 'LEAK'>
assert (1, <Verdict.CLEAR: 'CLEAR'>) == (3, <Verdict.LEAK: 'LEAK'>)
6 failed in 8.46s
```

All six failures are expected. Each assertion describes the intended behavior;
H2–H4 will fix the corresponding defects.

## Next micro-step

H2 — enforce dependency-ordered detector execution regardless of caller order.
