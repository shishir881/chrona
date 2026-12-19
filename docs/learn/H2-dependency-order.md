# H2 — Detector dependency order

**Stage:** 1 · **Micro-step:** H2 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Ensure the user-supplied detector sequence cannot change the result of the gap check.

## What changed

- `engine.py` builds a dependency graph for selected detectors and uses the standard-library topological sorter.
- `lk202_gap.py` declares LK101 as an optional dependency. The engine orders selected detectors without automatically adding omitted detectors.

## What I learned

LK202 consumes a measurement from LK101. The caller may request either sequence, but the consumer must run after its producer whenever both are selected. In the regression, horizon three and a three-hour gap pass a horizon-only comparison. LK101 observes a one-step lead, requiring four hours. Both selection orders must produce the same gap LEAK. The selected detector codes now have a canonical execution order, which also makes report metadata consistent across requests. If LK101 is absent, the gap detector still checks the horizon under ADR-004.

## Evidence

```text
118 passed in 18.09s
```

See the H8 note for the full gate and final verification.

## Next micro-step

H3 — validate full output keys and nonempty prefixes.
