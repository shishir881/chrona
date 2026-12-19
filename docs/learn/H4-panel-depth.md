# H4 — Panel depth and incomplete depth

**Stage:** 1 · **Micro-step:** H4 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Pass the largest witnessed entity depth to LK202 and prevent incomplete depth from certifying a gap.

## What changed

- `lk101_lookahead.py` collects a reproducible witness for each leaking entity and publishes the largest measured depth.
- `lk202_gap.py` consumes the lower-bound flag and distinguishes insufficient gaps from inconclusive ones.
- Added `Reason.DEPTH_INCOMPLETE` and documented the conservative rule in ADR-014.

## What I learned

A lead of one step on entity A cannot certify the required gap for entity B, which reads three steps ahead. The panel regression uses horizon one and a gap of three steps; depth three makes the required gap four. A finite perturbation search can still miss a deeper dependency on other rows, output columns or modes. The maximum measured witness is therefore a lower bound even if the individual search was bracketed. If a gap is shorter than that bound, leakage is proven. If it meets the bound, the full requirement remains unknown and LK202 returns UNDETERMINED. When LK101 was omitted, the gap CLEAR explicitly states horizon-only scope.

## Evidence

```text
118 passed in 18.09s
15 passed in 10.61s (expanded regression and harness suite)
```

See the H8 note for the full gate and final verification.

## Next micro-step

H5 — reproduce the triggering altered output.
