# 08 — Cutoff selection

**Stage:** 1 · **Micro-step:** 08 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Select LK101 perturbation cutoffs from each entity's own time axis at quantiles
0.3, 0.5, and 0.8, deterministically and without cutting by row position.

## What changed

- Added `src/chrona/perturb/cutoffs.py` with frozen `CutoffSpec(entity, time,
  quantile)`, `DEFAULT_QUANTILES`, and `select_cutoffs`.
- Exported the helper from `src/chrona/perturb/__init__.py`.
- Added 16 unit tests for per-entity and global cutoffs, reversed rows, missing
  timestamps, single-row entities, duplicate boundaries, custom quantiles,
  empty inputs, invalid quantiles, determinism, and pandas/polars parity.

## What I learned

The backend already knew how to take a quantile of a time axis; this step gives
it a deterministic contract. The selector asks the frame for one quantile at a
time, then flattens the per-entity map into specs ordered by quantile and then
by first-seen entity. That ordering matters for reproducible evidence and
budget accounting.

Per-entity selection is not a detail: using global row positions would let one
entity's time range decide another entity's cutoff. When no entity is supplied,
the same helper correctly produces one global cutoff per quantile.

Small groups forced an explicit duplicate rule. With one or two rows, several
quantiles map to the same timestamp. Repeating an identical perturbation would
only waste the budget, so duplicate `(entity, cutoff)` pairs are collapsed and
the first quantile wins. Missing timestamps are ignored, and an entity with no
valid timestamp is absent rather than given a fabricated cutoff. The tests pin
these edge cases before LK101 consumes them.

## Evidence

```text
$ uv run pytest -q tests/unit/test_cutoffs.py
16 passed

$ make gate
273 passed, total coverage 92.78%
GATE PASSED
```

## Next micro-step

09 — add output alignment and comparison helpers for LK101.
