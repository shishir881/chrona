# 10 — Alteration orchestration

**Stage:** 1 · **Micro-step:** 10 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Build ordered, deterministic altered-frame trials from cutoffs, columns, and
modes for LK101 without mutating the source frame.

## What changed

- Added `src/chrona/perturb/alter.py` with frozen `AlterationTrial`,
  `AlterMode`, `DEFAULT_MODES`, and `alter_at_cutoffs`.
- Trials carry the altered frame, cutoff, entity, quantile, mode, and derived
  seed. Each trial calls `Frame.alter_after` on the original frame.
- Modes validate and deduplicate into playbook order (`noise`, `flip`,
  `missing`); seeds are `base_seed + trial_index`.
- Added 13 unit and 3 pandas/polars parity tests.
- Exported the helper and constants from `src/chrona/perturb/__init__.py`.

## What I learned

Alteration is a cross-product of cutoffs, modes, and columns, and its ordering
must be stable before any evidence is recorded. Iterating cutoffs in the order
returned by `select_cutoffs`, then modes in canonical order, keeps the trial
index and derived seed reproducible regardless of caller mode order. Passing
each cutoff as its own entity mapping also keeps one entity's boundary from
affecting another.

Edge cases are explicit. Empty columns, modes, or cutoffs yield no trials,
but an unknown mode still raises `ValueError` before work begins. A cutoff at
the last timestamp still produces valid unchanged trials. Every trial receives
a fresh wrapper from `alter_after`; the original frame's hashes stay identical
across all modes.

Parity tests show pandas and polars produce the same trial metadata and altered
rows for noise, flip, and missing modes, including categorical and missing
values. These trials are ready for LK101's runner and depth search.

## Evidence

```text
$ uv run pytest -q tests/unit/test_alter.py tests/parity/test_alter_parity.py
16 passed

$ make gate
323 passed, total coverage 93.73%
GATE PASSED
```

## Next micro-step

11 — add budget-aware look-ahead depth search for confirmed LK101 leaks.
