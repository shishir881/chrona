# 04 — LK201 torture fixtures and docs

**Stage:** 1 · **Micro-step:** 04 · **Date:** 2026-12-15
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Harden LK201 against awkward but in-scope inputs, document exactly what it
proves and when it refuses, and confirm the full gate.

## What changed

- Added `tests/detectors/test_lk201_torture.py` (12 tests, both backends):
  `+05:45` timezone, reversed rows, ten entities, duplicate timestamps, one-row
  test, NaN features.
- Added `docs/detectors/lk201.md` and linked it from the detectors README:
  claim, scopes, evidence, reasons, worked example, limits.

## What I learned

Torture fixtures test properties, not examples. Reversing row order changes
nothing because LK201 uses `min`/`max`, which are order statistics. A `+05:45`
offset works because timestamps are normalised to instants. Duplicates inside a
split are harmless; duplicates spanning the boundary are equality, and equality
is a leak. A one-row test set must not crash the range logic.

The ten-entity fixture is strongest: ten scopes with different ranges, and the
leak variant asserts `violations == 10`, so stopping after the first entity
fails. NaN in features is irrelevant; only time participates. If time itself is
missing, the honest result is `UNDETERMINED`.

The fixtures passed without detector changes, confirming the design. The docs
also record the engine/detector split: a missing split is `missing_context`, a
missing time column is `OUT_OF_SCOPE`.

## Evidence

```text
$ make gate
ruff: All checks passed
mypy src: Success, 18 files
pytest: 204 passed; coverage 92.56%
lk201-shuffled-split-leak    pandas LEAK  -> LEAK   True
lk201-shuffled-split-leak    polars LEAK  -> LEAK   True
lk201-chronological-control  pandas CLEAR -> CLEAR  True
lk201-chronological-control  polars CLEAR -> CLEAR  True
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000
GATE PASSED
```

## Next micro-step

05 — add the LK202 no-gap leak and gap-`horizon` control recipes; confirm the
leak is red before implementing LK202.
