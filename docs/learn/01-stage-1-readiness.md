# 01 — Stage 1 readiness

**Stage:** 1 · **Micro-step:** 01 · **Date:** 2026-12-13
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Adopt the micro-step workflow and make the benchmark harness report a detector
that is not implemented yet as `UNDETERMINED`, not as a misleading `CLEAR`.

## What changed

- Added `docs/process.md`, `PROGRESS.md`, and the `docs/learn/` note template.
- Appended the permanent micro-step protocol to `AGENTS.md`.
- Recorded the workflow in `docs/decisions.md` as ADR-011.
- Benchmark cases now run only their own detector (`detectors=[case.detector]`),
  unless the case explicitly lists several.
- Added a test for the missing-detector path.

## What I learned

The Stage 0 gate was green, but it did not prove each case exercised the
detector it named. `chrona.audit` raises on an unknown detector; the old harness
caught that exception but still read the overall verdict from whatever detectors
did run. A not-yet-written leak detector could therefore hide behind `LK000`'s
`CLEAR` and look like a quiet false negative rather than an honest red recipe.

Passing `detectors=[case.detector]` isolates the case. A detector that does not
exist now fails visibly as `UNDETERMINED` with the unknown-code message. That is
what makes the next step honest: LK201 must be red before it is implemented, and
the red must name LK201. Multi-detector cases (LK202 consuming LK101's depth)
must list both codes explicitly, which keeps the dependency visible.

## Evidence

```text
$ make gate
ruff: All checks passed
mypy src: Success, 17 files
pytest: 165 passed; coverage 93%
bench: false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
GATE PASSED
```

## Next micro-step

02 — add the LK201 shuffled-split leak and chronological control, run the
targeted benchmark, and confirm the leak case is red.
