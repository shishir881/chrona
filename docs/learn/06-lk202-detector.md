# 06 — LK202 detector

**Stage:** 1 · **Micro-step:** 06 · **Date:** 2026-12-16
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Implement LK202 so the no-gap recipe becomes `LEAK` and the horizon-gap control
stays `CLEAR`, using `horizon + 0` when LK101 has not measured depth.

## What changed

- Added `src/chrona/detectors/lk202_gap.py` and registered it with
  `requires={"split", "time"}`.
- Extracted shared split validation, scope selection, and JSON helpers into
  `detectors/_split_common.py`; LK201 now imports them.
- Added 41 unit tests for leaks, controls, equality, measured depth, scopes,
  cadence inference, defensive checks, and determinism.
- Recorded the time-step rule in ADR-012.

## What I learned

`horizon` counts steps, but the measured gap is a duration. LK202 therefore
infers the step from each scope's timestamp axis: the smallest positive spacing
between distinct values, falling back to the whole frame. Taking the smallest
spacing is conservative: an irregular axis yields a smaller required gap and
fewer false leaks. If no positive spacing exists, the verdict is
`UNDETERMINED`, never `CLEAR`.

Required gap is `step * (horizon + depth)`, where depth comes from the evidence
store. When absent, zero is assumed and the finding records
`depth_measured=false`. `LEAK` requires measured < required; equality is clear.
Scope selection reuses LK201's rule: shared entities per entity, disjoint
panels globally. One surprise: pandas timedeltas stringify differently from
Python timedeltas, so gaps are normalised before evidence encoding to keep
backend reports identical.

## Evidence

```text
$ uv run python -m benchmarks.run --filter lk202
lk202-no-gap-leak      pandas  LEAK  -> LEAK
lk202-gap-h-control    pandas  CLEAR -> CLEAR
false_alarms=0 recall=1.000 parity=1.000 determinism=1.000

$ make gate
245 passed, total coverage 92.56%
GATE PASSED
```

## Next micro-step

07 — add LK202 torture fixtures and `docs/detectors/lk202.md`, then rerun the
gate.
