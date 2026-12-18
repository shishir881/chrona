# 16 — LK101 to LK202 integration and Stage 1 gate

**Stage:** 1 · **Micro-step:** 16 · **Date:** 2026-12-18
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see git log)

## Goal

Verify LK101 depth transfer to LK202 through the public API on both backends.

## What changed

- Reused the hourly gap control and feature lead/lag recipe transforms.
- Checked that the horizon-only gap verdict is CLEAR with depth unmeasured.
- Exercised default dispatch and asserted detector order, chronological order,
  exact depth one, and LK202's own gap evidence for a three-hour split.
- Compared repeated seeded report JSON and checked the causal control.

## What I learned

A three-hour gap meets horizon three alone. The lead reads one future hour,
so the required gap grows to four hours. Checking the overall LEAK would
miss a broken evidence transfer because LK101 already proves a leak. The
integration assertion must inspect LK202 itself and confirm the measured
and required gaps. The lag control succeeds on the same split.

Fast and full modes currently run the same 24 recipe/backend observations.
The horizon, frequency and panel grid remains pending.

## Evidence

```text
Targeted integration: 15 passed in 7.53s
make bench-full
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=2.587
GATE PASSED
uv run python -m benchmarks.performance
LK101 pandas 20000 x 50: 19.701s
LK101 polars 20000 x 50: 16.193s
```

```text
make gate
386 passed in 23.85s; coverage 92.80%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=2.031
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Stage 2 — begin LK102 with red recipes and honest controls, following ADR-011.
