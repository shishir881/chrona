# H7 — Actual full benchmark grid

**Stage:** 1 · **Micro-step:** H7 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Make the full release benchmark exercise all declared regimes and report the number of observed cases.

## What changed

- `benchmarks/base.py` supports explicit regime builders; existing two-argument recipe calls remain valid.
- LK101 uses per-entity feature operations, LK201 interleaves per-entity splits, and LK202 varies actual cadence and gap by horizon.
- `benchmarks/run.py` records regime and seed, computes parity within each matching group, publishes detector metrics and enforces minimum counts.

## What I learned

Previously fast and full modes ran the same twelve recipes. Removing the fake pair leaves ten real cases. Three horizons, two frequencies, two panel sizes, two backends and three seeds yield 720 full observations. A ten-entity panel really has ten separate time axes. For horizon one the gap leak needs equal train/test boundary timestamps, so both the leak and control share a duplicate boundary and choose different test rows. No existing numeric threshold changes. Seed and regime must be part of the parity key, otherwise later observations can hide an earlier backend disagreement. A test exercises the full enumeration with cheap observations and proves the gate fails when cases are removed.

## Evidence

```text
15 passed in 10.61s
observations=20 minimum=20
GATE PASSED
```

The initial full run revealed 18 pandas-only false alarms in the trailing
rolling panel control. An exact feature-value check showed misaligned keys in
the grouped rolling recipe, so both rolling transforms were corrected to sort
by entity and time before rolling. See ADR-015 and H8 for revalidation.

## Next micro-step

H8 — run the local gate, full benchmark, clean installs and performance check.
