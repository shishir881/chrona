# Progress

Live state for the micro-step workflow. `AGENTS.md` holds the hard rules; this
file is the single live tracker.

**Stage:** 1 — hardening
**Micro-step:** H1 — complete (red expected)
**Branch:** `stage-1/hardening`
**Last gate:** green at step 16 (`make gate`): 386 tests, coverage 92.80%,
benchmark recall 1.000, parity 1.000, determinism 1.000, max_s 2.031.
Dedicated 20k × 50: pandas 19.701 s, polars 16.193 s.
**Next turn:** say **next** for H2.

## Resume here

The revised Chrona Agent build playbook (section 11, pages 31–34) requires
Stage 1 hardening before LK102. Execute H2 only: declare detector dependencies
and order selected detectors so LK101 runs before LK202 regardless of the
caller-supplied order. Check the H2 regression on both backends. The H3 and H4
regressions intentionally remain red until their respective steps.
The Stage 2 recipe commit `e825daa` remains on `stage-2/declared-context`.
After H8, integrate this branch into Stage 2 and resume micro-step 18.

## Stage map

| Stage | Scope | Gate 1/2/3 | Status |
|---|---|---|---|
| 0 | foundation, fake LK000 | green | complete |
| 1 | LK101, LK201, LK202 | initial gate green; hardening pending | in progress |
| 2 | LK102, LK103, LK203, LK204, LK205 | LK102 recipes red | paused |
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
| 06 | LK202 detector + unit tests (depth absent ⇒ +0) | done | this commit | [06](docs/learn/06-lk202-detector.md) |
| 07 | LK202 torture fixtures + docs + benchmark | done | this commit | [07](docs/learn/07-lk202-torture-docs.md) |
| 08 | Cutoff selection (per-entity quantiles) | done | this commit | [08](docs/learn/08-cutoff-selection.md) |
| 09 | Output alignment + comparison | done | this commit | [09](docs/learn/09-comparison.md) |
| 10 | Alteration orchestration (noise/flip/missing) | done | this commit | [10](docs/learn/10-alteration.md) |
| 11 | Budget-aware depth search | done | this commit | [11](docs/learn/11-depth-search.md) |
| 12 | LK101 recipe pairs 1–3 | done (red) | this commit | [12](docs/learn/12-lk101-recipes.md) |
| 13 | LK101 detector core | done | this commit | [13](docs/learn/13-lk101-detector.md) |
| 14 | LK101 depth measurement + evidence store | done | this commit | [14](docs/learn/14-lk101-depth.md) |
| 15 | LK101 torture fixtures, docs, performance cap | done | this commit | [15](docs/learn/15-lk101-torture-docs.md) |
| 16 | LK202 × LK101 integration; Stage 1 gate | done | this commit | [16](docs/learn/16-stage-1-gate.md) |

## Stage 1 hardening micro-steps

| # | Micro-step | State | Commit | Note |
|---|---|---|---|---|
| H1 | Regression tests for three correctness bugs on both backends | done (red) | this commit | [H1](docs/learn/H1-stage-1-regressions.md) |
| H2 | Dependency-ordered detector execution | pending | — | — |
| H3 | LK101 output keys and nonempty comparison, n_compared | pending | — | — |
| H4 | Panel depth maximum, incomplete depth and LK202 semantics | pending | — | — |
| H5 | Reproduce triggering altered trial before LEAK | pending | — | — |
| H6 | Retire LK000 from product dispatch | pending | — | — |
| H7 | Full regime grid, seeds, observation count and minimum | pending | — | — |
| H8 | Gate, clean-install and nightly verification, CI performance timing (flag >25 s), Gate 1 report v2 | pending | — | — |

H4 also qualifies horizon-only CLEAR when LK101 did not run. Review the
monotonicity and witness coverage assumptions in depth search during H4;
report incomplete depth conservatively whenever an exact maximum cannot be
established. H7 retains all existing thresholds and controls. H8 records any
unverified external CI evidence.

## Stage 2 micro-steps

| # | Micro-step | State | Commit | Note |
|---|---|---|---|---|
| 17 | LK102 red recipes: train-only and all-data fit | done (red, Stage 2 branch) | e825daa | Stage 2 branch |
| 18 | LK102 isolated three-way comparison and core tests | paused | — | — |
| 19 | LK102 torture fixtures, first differing step evidence, docs and benchmark | pending | — | — |

## Outstanding release work

- Expand the declared benchmark regime grid. Both current modes run the same
  12 recipes on two backends (24 observations), so the Stage 1 local gate
  does not establish full horizon/frequency/panel coverage.
- Retire LK000 from production dispatch while preserving foundation checks.
- Propagate sampled LK101 depth qualification into LK202 findings and review
  witness-specific depth limits against the documented contract.
- Verify ADR-004 strict exit handling in the CLI release stage.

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

### 06 — LK202 detector (2026-12-16)

- Added `lk202_gap.py`: required gap is `step * (horizon + depth)`, with depth
  from the evidence store (0 and `depth_measured=false` when absent). Measured
  gap is earliest test minus latest train per scope; `LEAK` only when measured
  < required, equality is `CLEAR`.
- The time step is inferred from each scope's frame axis as the smallest
  positive spacing between distinct timestamps, falling back to the whole frame;
  no positive spacing ⇒ `UNDETERMINED(missing_context)`. Recorded as ADR-012.
- Extracted shared split validation, scope selection, and JSON helpers into
  `detectors/_split_common.py`; LK201 now imports them.
- Added 41 tests in `tests/detectors/test_lk202.py` covering leaks, controls,
  equality, depth present/absent, scopes, cadence inference, defensive checks,
  and determinism. Normalised timedeltas before evidence encoding so pandas and
  polars reports match.
- `make gate` green: 245 tests, coverage 92.56%, LK202 recall 1.000, parity
  1.000, determinism 1.000.

### 07 — LK202 torture fixtures and docs (2026-12-17)

- Added `test_lk202_torture.py` (12 tests): `+05:45` timezone, reversed row
  order, ten entities with different ranges, NaN plus categorical columns,
  duplicate timestamps, and a one-row test set, on both backends. All fixtures
  passed without changing the detector.
- Added `docs/detectors/lk202.md` and linked it from the detector index: claim,
  scope rules, inferred time step (ADR-012), depth consumption (ADR-004),
  evidence fields, `UNDETERMINED`/`OUT_OF_SCOPE`, worked example, and limits.
- `make gate` green: 257 tests, coverage 92.56%, LK202 recall 1.000, parity
  1.000, determinism 1.000.

### 08 — Cutoff selection (2026-12-17)

- Added `perturb/cutoffs.py` with frozen `CutoffSpec`, `DEFAULT_QUANTILES`
  (`0.3, 0.5, 0.8`), and `select_cutoffs`.
- Per-entity cutoffs use each entity's own sorted time axis; without an entity
  the selector uses the global axis. Order is quantile ascending, then
  first-seen entity. Duplicate `(entity, cutoff)` pairs are collapsed so tiny
  groups do not repeat identical perturbations.
- Added 16 unit tests covering quantiles, reversed rows, missing timestamps,
  single-row entities, custom quantiles, invalid input, determinism, and
  pandas/polars parity.
- `make gate` green: 273 tests, coverage 92.78%, benchmark recall 1.000,
  parity 1.000, determinism 1.000.

### 09 — Output alignment and comparison (2026-12-17)

- Added `perturb/compare.py` with frozen `ComparisonResult`, `compare_outputs`,
  default tolerances `1e-9`/`1e-12`, and canonical `Reason.ROWS_NOT_ALIGNABLE`
  results. The helper coerces pandas/polars/numpy outputs, aligns by keys with
  `Frame.key_align`, and compares all or selected columns with
  `Frame.equal_rows`.
- Strict default schema matching and explicit subset validation prevent silent
  common-column comparisons; empty selections and missing/NaN values behave as
  documented.
- Added 26 unit tests and 8 pandas/polars parity tests covering reordering,
  changed values, tolerance, missing/NaN, empty selections, schema mismatch,
  duplicate/missing keys, unsupported outputs, and frozen results.
- `make gate` green: 307 tests, coverage 93.33%, benchmark recall 1.000,
  parity 1.000, determinism 1.000.

### 10 — Alteration orchestration (2026-12-17)

- Added `perturb/alter.py` with frozen `AlterationTrial`, `AlterMode`,
  `DEFAULT_MODES`, and `alter_at_cutoffs`.
- Trials iterate cutoffs in selector order and modes in canonical playbook
  order (`noise`, `flip`, `missing`), deduplicating requested modes and
  deriving `seed = base_seed + trial_index`. Each trial calls
  `Frame.alter_after` on the original frame and records cutoff, entity,
  quantile, mode, and seed.
- Empty columns/modes/cutoffs return no trials; unknown modes raise
  `ValueError` even with empty columns. Added 13 unit and 3 pandas/polars
  parity tests covering all modes, multiple entities/cutoffs, global cutoffs,
  seeds, determinism, unchanged prefixes, metadata, arrays, and immutability.
- `make gate` green: 323 tests, coverage 93.73%, benchmark recall 1.000,
  parity 1.000, determinism 1.000.

### 11 — Budget-aware depth search (2026-12-17)

- Added `perturb/depth.py` with frozen `DepthResult`, `DepthProbeError`, and
  `measure_depth`. A monotone `probe(k)` reports whether altering rows from
  shift `k` onward still changes the target; the exact depth is the largest
  true shift, found with exponential search and then binary search.
- `max_depth` and `max_probes` are validated; probe exceptions and non-boolean
  returns become `DepthProbeError`. Budget exhaustion or reaching `max_depth`
  returns the confirmed lower bound with `sampled=True`; zero probes returns
  depth 0 sampled with no calls. Added 24 unit tests.
- `make gate` green: 347 tests, coverage 93.98%, benchmark recall 1.000,
  parity 1.000, determinism 1.000.

### 12 — LK101 red recipes (2026-12-17)

- Added `benchmarks/recipes/lk101.py`: three leak/control pairs on the same
  24-row hourly frame, spanning `shift(-1)` vs `shift(1)`, centered vs trailing
  rolling means, and whole-series vs causal expanding means. Shared top-level
  Narwhals transforms return keys plus `feature` on both backends.
- Registered all six cases in `benchmarks/recipes/__init__.py`.
- Targeted run is red as intended: all six cases are `UNDETERMINED` because
  `LK101` is not registered (`unknown detector code(s): LK101`). Recall 0.000
  and determinism 0.000 are the expected red signal.
- `ruff`, `mypy src`, benchmark-harness tests, and docs tests green.

### 13 — LK101 detector core (2026-12-17)

- Added `lk101_lookahead.py`: context checks return `UNDETERMINED` with the
  matching `Reason`; the original transform runs through `run_deterministic`;
  per-entity/global cutoffs drive `alter_at_cutoffs` trials inside the remaining
  budget; outputs are sliced at or before each cutoff and compared with
  `compare_outputs`.
- A difference returns `LEAK` with first timestamp, entity, column, cutoff,
  quantile, mode, seed, and trial counts. Output contract/alignment failures
  return `UNDETERMINED(rows_not_alignable)`; crashes, timeouts, and
  non-determinism map to their own reasons; no differences across all trials
  return `CLEAR`.
- Added 22 LK101 tests, including all three recipe leaks and controls,
  per-entity cutoffs, alignment failures, defensiveness, and determinism.
  Updated two integration controls to pass an identity transform so default
  audits exercise LK101 and remain `CLEAR`.
- `make gate` green: 369 tests, coverage 93.69%, benchmark recall 1.000,
  parity 1.000, determinism 1.000, max seconds 1.160.

### 14 — LK101 depth measurement (2026-12-18)

- After a perturbation proves `LEAK`, LK101 now measures look-ahead depth by
  advancing the cutoff through the affected entity's future timestamps and
  checking whether the affected output cell still changes. The first probe uses
  the affected row's timestamp; later probes advance one distinct future
  timestamp at a time.
- Depth is measured with `measure_depth` under the remaining time budget. Exact
  results and sampled lower bounds are distinguished; a probe failure records
  `depth_error` without downgrading the proven `LEAK`.
- LEAK evidence now carries `depth_k`, `depth_sampled`, `depth_probes`, and
  `depth_lower_bound` when sampled. The depth is stored in the evidence store
  as `lookahead_depth` for LK202.
- Added depth assertions for lead, centered-window, global-mean, and per-entity
  leaks, plus sampled, failed-probe, and zero-future tests. The initial
  off-by-one cutoff was fixed so depth 1 means one future step.
- `make gate` green: 372 tests, coverage 92.71%, benchmark recall 1.000,
  parity 1.000, determinism 1.000, max seconds 2.013.

### 15 — LK101 torture fixtures, docs and performance (2026-12-18)

- Added 12 fixtures on pandas and polars covering awkward time axes, entity
  ranges, categoricals, NaN, duplicate keys, invalid time and singleton panels.
- Added the LK101 detector page and index link.
- Discovered both backends exceeded the 30 s cap (46.755 s and 48.395 s).
  Cached key columns for alignment and skipped unused alteration statistics.
- Moved the dedicated performance check to `benchmarks/performance.py` after
  coverage tracing exceeded the wall-clock cap. Run with
  `uv run python -m benchmarks.performance`: pandas 9.616 s, polars 7.509 s,
  both CLEAR after nine trials. Gate thresholds unchanged.
- Targeted LK101 and parity checks: 74 passed including the original two
  performance fixtures. Final `make gate`: 384 passed, coverage 92.80%,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 1.187.

### 16 — LK101 × LK202 integration and Stage 1 gate (2026-12-18)

- Reused the hourly gap control and lead/lag transforms in the public audit.
  Horizon 3 with a gap of 3 hours is CLEAR for LK202 alone; the lead proves
  depth 1 and LK202 independently reports LEAK (required gap 4 hours).
  Both backends verify order, evidence, causal control and same-seed JSON.
- Targeted integration: 15 passed in 7.53 s.
- `make bench-full`: zero false alarms, recall 1.000, undetermined 0.000,
  parity 1.000, determinism 1.000, max_s 2.587. Same 24 observations as fast
  mode; full regime expansion remains outstanding.
- Dedicated performance: pandas 19.701 s, polars 16.193 s.
- `make gate`: 386 passed, coverage 92.80%, zero false alarms, recall 1.000,
  undetermined 0.000, parity 1.000, determinism 1.000, max_s 2.031.
- Stage 1 micro-step sequence complete; Stage 2 starts with LK102 red recipes.

### H1 — Stage 1 correctness regressions (2026-12-18)

- Reviewed the revised playbook and reproduced every specified correctness
  bug on pandas and polars. Six failures in 8.46 s, expected red.
- Shifted output keys yield CLEAR; reversed dispatch yields LK202 CLEAR;
  mixed-depth panel reports depth 1 and LK202 CLEAR instead of depth 3 and LEAK.
- Added H1–H8 to the tracker and recorded the branch decision in ADR-013.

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
| **Alignment** | Aligning two outputs by key columns before comparing values; failure yields `rows_not_alignable`. |
| **Cutoff** | Per-entity time boundary; only rows strictly after it are altered. |
| **Alteration trial** | One altered frame copy produced by a cutoff × mode pair, carrying its entity, quantile, mode, and derived seed. |
| **Perturbation** | Replacing future values to see whether earlier outputs change. |
| **Affected row** | The first output row at or before a cutoff whose value differs after perturbation; recorded in LK101 evidence. |
| **Mode** | How a future value is altered: `noise`, `flip`, or `missing`. |
| **Oracle** | The original `transform_fn` output, cached before perturbation. |
| **Depth (k)** | Largest shift such that altering rows from `t+k` onward still changes row `t`; the max lead a feature reads. |
| **Depth probe** | One isolated rerun that advances the cutoff to test whether a larger future shift still changes the affected output row. |
| **Sampled depth** | A confirmed depth lower bound when the probe budget ends before an exact boundary is bracketed; tagged `sampled=True`. |
| **Required gap** | `step * (horizon + depth)`; LK202 compares it with the measured split gap. |
| **Measured gap** | Earliest test time minus latest train time, per scope. |
| **Time step** | Smallest positive spacing between distinct timestamps in a scope, falling back to the whole frame; converts `horizon` steps to a duration. |
| **Embargo** | The deliberate time separation between train and test; LK202 checks it is at least the required gap. |
| **Offending pair** | LK201 evidence: the latest train timestamp and the earliest test timestamp that is not later than it. |
| **Row semantics** | `origin` (feature timestamp) or `target` (label timestamp). |
| **Goal** | `future_time` (same entities) or `new_entities` (holdout entities). |
| **Red / green** | Expected failing / passing state of the targeted benchmark. |
| **Recipe pair** | A leak case and its honest control using the same data and differing only in the leaking step. |
| **Torture fixture** | An awkward but in-scope input that must not change the verdict or crash the detector. |
| **Performance cap** | Dedicated uninstrumented 20k × 50 LK101 audit, all nine trials completed in less than 30 s per backend. |
| **Integration check** | A public audit proving the actual LK101 measurement changes LK202’s required gap and finding. |
| **Micro-step** | One small committed change with tests, a note, and a progress row. |
| **Vacuous CLEAR** | A CLEAR verdict reached without comparing any relevant rows. |
