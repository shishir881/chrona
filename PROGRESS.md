# Progress

Live state for the micro-step workflow. `AGENTS.md` holds the hard rules; this
file is the single live tracker.

**Stage:** 1 — proof core
**Micro-step:** 05 of 16 — complete (red, expected)
**Branch:** `stage-1/proof-core`
**Last gate:** not green at step 05 by design: the targeted LK202 benchmark is
red (`UNDETERMINED`, unknown detector). Last full green gate: step 04, commit
`dfef70e`.
**Next turn:** say **next** to run micro-step 06.

## Resume here

Read `AGENTS.md` and this file, then execute micro-step **06 — LK202 detector +
unit tests (depth absent ⇒ +0)**:

1. Add `src/chrona/detectors/lk202_gap.py`: `requires={"split","time"}`.
   Required gap = `horizon + depth`, where `depth` comes from
   `ctx.evidence.get("lookahead_depth", 0)`; if absent, use 0 and record that
   depth was not measured.
2. Measured gap = earliest test time minus latest train time per scope. Reuse
   LK201's scope rule (per-entity when entities overlap, global otherwise); if
   duplication grows, extract a small shared helper.
3. `LEAK` only when measured < required, with both numbers and the scope in
   evidence. Equality is `CLEAR`. Missing/unorderable time ⇒ `UNDETERMINED`.
4. Register it in `src/chrona/detectors/__init__.py`; add
   `tests/detectors/test_lk202.py` (leak, control, equality, depth absent/present,
   scopes, missing split, determinism).
5. Run `uv run python -m benchmarks.run --filter lk202` and `make gate`; both
   must be green. Write `docs/learn/06-lk202-detector.md`, update this file,
   commit, stop.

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
| 03 | LK201 detector + unit tests | done | this commit | [03](docs/learn/03-lk201-detector.md) |
| 04 | LK201 torture fixtures + docs + benchmark | done | this commit | [04](docs/learn/04-lk201-torture-docs.md) |
| 05 | LK202 no-gap leak + gap-h control | done (red) | this commit | [05](docs/learn/05-lk202-red-recipes.md) |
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

### 03 — LK201 detector (2026-12-15)

- Added `lk201_split_order.py`: per-entity scope when train/test share entities,
  global scope otherwise (including `new_entities`); `LEAK` when
  `min(test) <= max(train)`.
- Evidence is the offending pair (`train_time`, `test_time`), the scope label,
  row counts, and the number of violating scopes.
- Missing/incomparable times ⇒ `UNDETERMINED(ties_unorderable)`; test-only
  entities ⇒ `UNDETERMINED(missing_context)`; a proven leak still wins.
- Added `tests/detectors/test_lk201.py` (27 tests). Repaired three integration
  tests to pass a chronological split now that default audits include LK201.
- `make gate` green: 192 tests, coverage 92.56%, LK201 recall 1.000, parity
  1.000, determinism 1.000.

### 04 — LK201 torture fixtures and docs (2026-12-15)

- Added `test_lk201_torture.py`: `+05:45` timezone, reversed row order, ten
  entities with different ranges, duplicate timestamps, one-row test set, and
  NaN in non-time columns, on both backends. All 12 fixtures passed without
  changing the detector.
- Added `docs/detectors/lk201.md` and linked it from the detector index:
  claim, scope rules, evidence, `UNDETERMINED`/`OUT_OF_SCOPE`, worked example,
  and limits.
- `make gate` green: 204 tests, coverage 92.56%, LK201 recall 1.000, parity
  1.000, determinism 1.000.

### 05 — LK202 red recipes (2026-12-16)

- Added `benchmarks/recipes/lk202.py` (playbook pair 8): same 24 hourly rows and
  `horizon=3`; the leak's test starts 1h after train, the control's starts 3h
  after train.
- Registered the pair in `benchmarks/recipes/__init__.py`.
- Targeted run is red as intended: both cases are `UNDETERMINED` because `LK202`
  is not registered (`unknown detector code(s): LK202`). False alarms 0, parity
  1.000; recall 0.000 and determinism 0.000 are the expected red signal.
- `make lint` and `pytest` (204 passed) are green; no other detector changed.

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
| **Embargo** | The deliberate time separation between train and test; LK202 checks it is at least the required gap. |
| **Offending pair** | LK201 evidence: the latest train timestamp and the earliest test timestamp that is not later than it. |
| **Row semantics** | `origin` (feature timestamp) or `target` (label timestamp). |
| **Goal** | `future_time` (same entities) or `new_entities` (holdout entities). |
| **Red / green** | Expected failing / passing state of the targeted benchmark. |
| **Torture fixture** | An awkward but in-scope input that must not change the verdict or crash the detector. |
| **Micro-step** | One small committed change with tests, a note, and a progress row. |
