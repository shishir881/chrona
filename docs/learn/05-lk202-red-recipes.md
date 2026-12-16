# 05 — LK202 red recipes

**Stage:** 1 · **Micro-step:** 05 · **Date:** 2026-12-16
**Status:** red (expected) · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Add playbook pair 8: a no-gap split (leak) and a gap-equal-to-horizon control.
The leak must be red because LK202 does not exist yet.

## What changed

- Added `benchmarks/recipes/lk202.py`: 24 hourly rows, one entity,
  `horizon=3`.
- **Leak:** train 00:00–11:00, test starts 12:00 (gap 1h).
- **Control:** same train, test starts 14:00 (gap 3h).
- Registered both in the recipe index.

## What I learned

A gap is a difference in time, not a count of rows. With a target at `t+h`, the
first test feature must sit at least `h` after the last train feature, or labels
overlap features. LK101 has not run, so required = `horizon + 0 = 3h`. The
leak's 1h is smaller, so it fails; the control's 3h is equal, and LK202 fails
only when measured is **less than** required.

That equality separates LK202 from LK201: strict order vs at least `h` of
separation. The control leaves 12:00–13:00 unused; only the first test time
moves.

Red is expected: LK202 is unregistered, so both cases are `UNDETERMINED` with
`unknown detector code(s): LK202`. Nothing is silently `CLEAR`.

## Evidence

```text
$ uv run python -m benchmarks.run --filter lk202
lk202-no-gap-leak      pandas LEAK  -> UNDETERMINED  0.000 False
lk202-no-gap-leak      polars LEAK  -> UNDETERMINED  0.000 False
lk202-gap-h-control    pandas CLEAR -> UNDETERMINED  0.000 False
lk202-gap-h-control    polars CLEAR -> UNDETERMINED  0.000 False
false_alarms=0 recall=0.000 undetermined=1.000 parity=1.000 determinism=0.000
reason: ValueError: unknown detector code(s): LK202
```

`make lint` and `pytest` (204 passed) are green.

## Next micro-step

06 — implement LK202 with `horizon + 0` when depth is absent, so the leak turns
`LEAK` and the control stays `CLEAR`.
