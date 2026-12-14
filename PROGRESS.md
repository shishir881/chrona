# Progress

Live state for the micro-step workflow. `docs/process.md` explains the loop;
this file says exactly where we are.

**Stage:** 1 — proof core
**Micro-step:** 02 of 16 — complete (red, expected)
**Branch:** `stage-1/proof-core`
**Last gate:** not green at step 02 by design: targeted LK201 benchmark is red
(`UNDETERMINED`, unknown detector). Last full green gate: step 01, commit
`252940f`.
**Next turn:** say **next** to run micro-step 03.

## Resume here

Read `docs/process.md`, then execute micro-step **03 — LK201 detector + unit
tests**:

1. Add `src/chrona/detectors/lk201_split_order.py`: every test timestamp must be
   later than the latest train timestamp in its scope; evidence is the offending
   pair. Missing time ⇒ `UNDETERMINED`; unorderable ties ⇒
   `UNDETERMINED(ties_unorderable)`.
2. Register it in `src/chrona/detectors/__init__.py`.
3. Add `tests/detectors/test_lk201.py` (leak, control, missing time, ties).
4. Run `uv run python -m benchmarks.run --filter lk201` and `make gate`; both
   must be green.
5. Write `docs/learn/03-lk201-detector.md`, update this file, commit, stop.

## Stage map

| Stage | Scope | Gate 1/2/3 | Status |
|---|---|---|---|
| 0 | foundation, fake LK000 | green | complete |
| 1 | LK101, LK201, LK202 | not run | in progress |
| 2 | LK102, LK103, LK203, LK204, LK205 | not run | not started |
| 3 | CLI, docs, release 0.1.0 | not run | not started |

## Stage 1 workflow

The stage runs in five connected phases. The table below is the authoritative
step list; each row is one turn.

1. **LK201 — split order (02–04).** Recipes first (red), then the detector
   (green), then torture fixtures and docs.
2. **LK202 — gap / embargo (05–07).** Same red-green-docs rhythm; it uses
   LK101's depth when available and `+0` when LK101 did not run.
3. **LK101 primitives (08–11).** Cutoffs, comparison, alteration, depth. Each is
   a separate module with unit tests, so the detector is assembled from tested
   parts.
4. **LK101 — look-ahead (12–15).** Recipes red, detector green, depth evidence,
   then torture fixtures, docs, and the performance cap.
5. **Integration and gate (16).** LK202 consumes LK101's measured depth; run the
   full Stage 1 gate.

## Stage 1 micro-steps

| # | Micro-step | State | Commit | Note |
|---|---|---|---|---|
| 01 | Adopt micro-step workflow; harness runs only the case's detector | done | this commit | [01](docs/learn/01-stage-1-readiness.md) |
| 02 | LK201 shuffled-split leak + chronological control | done (red) | this commit | [02](docs/learn/02-lk201-red-recipes.md) |
| 03 | LK201 detector + unit tests | pending | — | — |
| 04 | LK201 torture fixtures + docs + benchmark | pending | — | — |
| 05 | LK202 no-gap leak + gap-h control | pending | — | — |
| 06 | LK202 detector + unit tests (depth absent ⇒ +0) | pending | — | — |
| 07 | LK202 torture fixtures + docs + benchmark | pending | — | — |
| 08 | Cutoff selection (per-entity quantiles) | pending | — | — |
| 09 | Output alignment + comparison | pending | — | — |
| 10 | Alteration orchestration (noise/flip/missing) | pending | — | — |
| 11 | Budget-aware depth search | pending | — | — |
| 12 | LK101 recipe pairs 1–3 | pending | — | — |
| 13 | LK101 detector core | pending | — | — |
| 14 | LK101 depth measurement + evidence store | pending | — | — |
| 15 | LK101 torture fixtures, docs, performance cap | pending | — | — |
| 16 | LK202 × LK101 integration; Stage 1 gate | pending | — | — |

## Log

### 01 — Stage 1 readiness (2026-12-13)

- Added the micro-step loop, this progress file, and the fixed learning-note
  template (`docs/learn/000-template.md`).
- Appended the permanent protocol to `AGENTS.md` and recorded ADR-011.
- Benchmark cases now pass `detectors=[case.detector]`, so a not-yet-implemented
  detector fails as `UNDETERMINED` instead of hiding behind `LK000`'s `CLEAR`.
- `make gate` green; see the note for the exact output.

### 02 — LK201 red recipes (2026-12-14)

- Added `benchmarks/recipes/lk201.py` (playbook pair 7): an interleaved 12/12
  split (leak) and a chronological 12/12 split (control) on one frame.
- Registered it in `benchmarks/recipes/__init__.py`.
- Targeted run is red as intended: both cases are `UNDETERMINED` because
  `LK201` is not registered (`unknown detector code(s): LK201`). False alarms 0,
  parity 1.000; recall 0.000 and determinism 0.000 are the expected red signal.
- `tests/docs` green after the note; `ruff`/`mypy` green.

## Glossary

| Term | Meaning in Chrona |
|---|---|
| **Verdict** | `LEAK`, `CLEAR`, `UNDETERMINED`, or `OUT_OF_SCOPE`; see `docs/scope.md`. |
| **Finding** | One detector's result: code, verdict, title, optional reason/evidence. |
| **Evidence** | The reproducible proof attached to a `LEAK`; never optional. |
| **Reason** | Machine-readable cause on `UNDETERMINED`/`OUT_OF_SCOPE`. |
| **Detector** | Pure check with `code`, `requires`, `can_leak`, and `run(ctx)`. |
| **AuditContext** | Frozen input a detector may read: frame, keys, split, seed, budget. |
| **EvidenceStore** | Shared measurements between detectors (for example LK101 depth). |
| **Scope** | One entity's time series, or the global series when no entity is given. |
| **Split** | Row positions for train and test, validated disjoint and in range. |
| **Cutoff** | Per-entity time boundary; only rows strictly after it are altered. |
| **Perturbation** | Replacing future values to see whether earlier outputs change. |
| **Mode** | How a future value is altered: `noise`, `flip`, or `missing`. |
| **Oracle** | The original `transform_fn` output, cached before perturbation. |
| **Depth (k)** | Smallest shift such that altering rows from `t+k` changes row `t`. |
| **Required gap** | `horizon + depth`; LK202 compares it with the measured split gap. |
| **Measured gap** | Earliest test time minus latest train time, per scope. |
| **Row semantics** | `origin` (feature timestamp) or `target` (label timestamp). |
| **Goal** | `future_time` (same entities) or `new_entities` (holdout entities). |
| **Red / green** | Expected failing / passing state of the targeted benchmark. |
| **Micro-step** | One small committed change with tests, a note, and a progress row. |
