# H5 — Reproduce the triggering perturbation

**Stage:** 1 · **Micro-step:** H5 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Ensure a difference caused by randomness on altered data cannot become a false LEAK.

## What changed

- `lk101_lookahead.py` repeats a triggering alteration on the same input copy and compares canonical fingerprints.
- `perturb/runner.py` shares the timeout between deterministic repetitions.
- Added an altered-only randomness regression on both backends.

## What I learned

The baseline can look deterministic even when the transform branches on a changed feature and uses randomness only on that branch. A single altered trial would compare unequal and might look like proof. Running the same alteration again and requiring identical output detects this failure. The regression adds a changing clock value only when the input feature differs from its original sequence; the baseline remains stable. The repeated alteration must return UNDETERMINED with `nondeterministic_code`. Depth probes also repeat their output to avoid deriving a depth measurement from a stochastic observation. A previously reproduced independent witness remains valid if later checks fail, with incomplete depth marked.

## Evidence

```text
118 passed in 18.09s
15 passed in 10.61s (expanded regression and harness suite)
```

See the H8 note for the full gate and final verification.

## Next micro-step

H6 — remove the fake detector from production registration.
