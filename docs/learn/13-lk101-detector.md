# 13 — LK101 detector core

**Stage:** 1 · **Micro-step:** 13 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Implement LK101 so feature code that reads future rows is proven by a
perturbation difference, while honest controls are `CLEAR` and failed checks are
`UNDETERMINED`.

## What changed

- Added `src/chrona/detectors/lk101_lookahead.py`, registering `LK101` with
  `requires={"transform_fn", "time"}` and `can_leak=True`, imported from
  `detectors/__init__.py`.
- Context checks cover missing/non-callable `transform_fn`, missing or
  non-orderable time, missing entity, and empty input. The original transform
  runs through `run_deterministic`; crashes, timeouts, and non-determinism map
  to `UNDETERMINED`.
- Each trial reuses `select_cutoffs`, `alter_at_cutoffs`, and `run_once` within
  the remaining budget. Outputs are sliced at or before the cutoff for the
  affected entity and compared with `compare_outputs`.
- Any difference yields `LEAK` with the first timestamp, entity, column,
  cutoff, quantile, mode, seed, and trial counts; alignment or output contract
  failures yield `UNDETERMINED(rows_not_alignable)`; no difference yields
  `CLEAR`.
- Added 22 tests in `tests/detectors/test_lk101.py` and gave two integration
  controls an identity transform so default audits include LK101.

## What I learned

Assembling the detector from tested primitives keeps the proof loop small.
Registering a detector with requirements changes default audits: an audit
without `transform_fn` now honestly reports `UNDETERMINED` because LK101 could
not run. Depth measurement is deferred to the next step.

## Evidence

```text
uv run pytest tests/detectors/test_lk101.py -q
22 passed in 4.20s

make gate
369 passed, coverage 93.69%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=1.160
GATE PASSED
```

## Next micro-step

14 — measure look-ahead depth after a proven leak and record it in the evidence
store for LK202.
