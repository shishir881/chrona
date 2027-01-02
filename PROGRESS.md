# Progress

Live state for the micro-step workflow. `AGENTS.md` holds the hard rules; this
file is the single live tracker.

**Stage:** 3 — release and real-data validation
**Micro-step:** 62 — LK101 target-availability witnesses (green)
**Branch:** `stage-3/release`
**Last gate:** Step 62. 1187 tests passed with 91.86% coverage; observations=94 minimum=94; false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=10.758.
**Next turn:** step 63 — sparse missing-origin and panel-budget red regressions.

## Resume here

Step 62 reproduced and resolved the target-label cases from the independent
archive. Both frame backends detect unavailable labels and preserve exact
horizon and passthrough controls. LK202 receives no extra future-row depth
from label delay.

Next (63): add paired sparse missing-origin recipes where current sampling
misses bfill/interpolation, and bound the panel budget regression with a
watchdog. Include an unchanged forward-fill control. Keep this step red
until the following implementation step.

Release remains on hold. The independent archive replay is recorded under
`local-results/archive-verification/`. The full release benchmark, candidate
wheels, and hosted validation remain scheduled after the detector corrections.

## Stage map

| Stage | Scope | Gate 1/2/3 | Status |
|---|---|---|---|
| 0 | foundation, fake LK000 | green | complete |
| 1 | LK101, LK201, LK202 | local fast and revalidated full green; hosted nightly green at `265c46d` | complete locally |
| 2 | LK102, LK103, LK203, LK204, LK205 | LK102, LK103, LK203, LK204, LK101 follow-up and LK205 complete locally; hosted CI unverified | complete locally |
| 3 | CLI, docs, release 0.1.0 | step 42 gate green on 3.11, tests green on 3.13; hosted CI and nightly green at `a716974` | implemented and hosted validated |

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
| H1 | Regression tests for three correctness bugs on both backends | done (red) | 27274f9 | [H1](docs/learn/H1-stage-1-regressions.md) |
| H2 | Dependency-ordered detector execution | done (local) | this commit | [H2](docs/learn/H2-dependency-order.md) |
| H3 | LK101 output keys and nonempty comparison, n_compared | done (local) | this commit | [H3](docs/learn/H3-key-validation.md) |
| H4 | Panel depth maximum, incomplete depth and LK202 semantics | done (local) | this commit | [H4](docs/learn/H4-panel-depth.md) |
| H5 | Reproduce triggering altered trial before LEAK | done (local) | this commit | [H5](docs/learn/H5-repeat-proof.md) |
| H6 | Retire LK000 from product dispatch | done (local) | this commit | [H6](docs/learn/H6-retire-fake.md) |
| H7 | Full regime grid, seeds, observation count and minimum | done (local) | this commit | [H7](docs/learn/H7-full-grid.md) |
| H8 | Gate, clean-install and nightly verification, CI performance timing (flag >25 s), Gate 1 report v2 | done (local; hosted unverified) | this commit | [H8](docs/learn/H8-stage1-gate-v2.md) |

H4 qualifies horizon-only CLEAR when LK101 did not run. Witness-specific
measurements are lower bounds even when their probe search is bracketed; LK202
returns UNDETERMINED when the known lower bound is satisfied. H7 retains all
existing thresholds and real controls. H8 records external CI evidence.

## Stage 2 micro-steps

| # | Micro-step | State | Commit | Note |
|---|---|---|---|---|
| 17 | LK102 red recipes: train-only and all-data fit | done (red) | e825daa | [17](docs/learn/17-lk102-red-recipes.md) |
| 18 | LK102 isolated three-way comparison and core tests | done | b7da604 | [18](docs/learn/18-lk102-detector.md) |
| 19 | LK102 imputer recipe pair, torture fixtures, first differing step evidence, docs and benchmark | done | 8d655ba | [19](docs/learn/19-lk102-torture-docs.md) |
| 20 | LK103 publication-lag red recipes, origin and target semantics | done (red) | 2f26dd8 | [20](docs/learn/20-lk103-red-recipes.md) |
| 21 | LK103 detector and core tests | done | efaba46 | [21](docs/learn/21-lk103-detector.md) |
| 22 | LK103 torture fixtures, documentation and benchmark | done | b50f578 | [22](docs/learn/22-lk103-torture-docs.md) |
| 23 | LK101 schema-preserving perturbation regression and correction | done | 4ee3cb4 | [23](docs/learn/23-lk101-schema-preservation.md) |
| 24 | LK203 entity overlap red recipe and honest control | done (red) | 78c2138 | [24](docs/learn/24-lk203-red-recipes.md) |
| 25 | LK203 detector and core tests | done | fdf8f7e | [25](docs/learn/25-lk203-detector.md) |
| 26 | LK203 torture fixtures, documentation and benchmark | done | d16d6ee | [26](docs/learn/26-lk203-torture-docs.md) |
| 27 | LK204 exact-duplicate red recipe and honest control | done (red) | c23f9e2 | [27](docs/learn/27-lk204-red-recipes.md) |
| 28 | LK204 detector and core tests | done | 7e6805b | [28](docs/learn/28-lk204-detector.md) |
| 29 | LK204 torture fixtures, documentation and benchmark | done | 8e776f1 | [29](docs/learn/29-lk204-torture-docs.md) |
| 30 | LK205 cross-entity and holdout red recipes | done (red) | bd2bbe8 | [30](docs/learn/30-lk205-red-recipes.md) |
| 31 | LK205 detector and core tests | done | this commit | [31](docs/learn/31-lk205-detector.md) |
| 32 | LK205 torture fixtures, documentation and benchmark | done | this commit | [32](docs/learn/32-lk205-torture-docs.md) |

## Stage 3 micro-steps

Stage 3 plan: 33 CLI/config and exit codes; 34 report text polish and
`report-v1` schema validation; 35 MkDocs Material docs site; 36 examples
(quickstart notebook, panel demo, river case study); 37 benchmark publication;
38 packaging 0.1.0, community docs and trusted-publishing workflow (stop before
PyPI); 39 clean-environment wheel checks with pandas-only and polars-only.
Each number is one micro-step and stops for review.

| # | Micro-step | State | Commit | Note |
|---|---|---|---|---|
| 33 | TOML-driven `chrona run`, config/data contract, strict exit codes, tests and docs | done | 6ede6ca | [33](docs/learn/33-cli-config.md) |
| 34 | Report text polish and published `report-v1` JSON Schema with validation | done | daf831a | [34](docs/learn/34-report-schema.md) |
| 35 | MkDocs Material docs site and API/CLI reference | done | 0670aa0 | [35](docs/learn/35-docs-site.md) |
| 36 | Quickstart notebook, panel demo and river case study | done | 9c2fb59 | [36](docs/learn/36-examples.md) |
| 37 | Full benchmark publication and discovered LK101 determinism regression | done | fdea48f + 8389256 | [37](docs/learn/37-benchmark-publication.md) |
| 38 | Version 0.1.0 packaging, community docs and trusted-publishing workflow | done (local) | this commit | [38](docs/learn/38-release-packaging.md) |
| 39 | Clean-environment wheel checks (pandas-only and polars-only) | done (local) | 081d819 | [39](docs/learn/39-clean-wheel-checks.md) |
| 40 | Verify integrated release CI and reproduce a local regression | done (red) | this commit | [40](docs/learn/40-hosted-release-validation.md) |
| 41 | Restore Step 39 note word budget and make CLI help assertions color-independent; rerun gate | done (local) | this commit | [41](docs/learn/41-ci-test-regressions.md) |
| 42 | Explicitly select the requested Python version throughout CI, nightly and release workflows and verify the test matrix | done | a716974 | [42](docs/learn/42-ci-python-matrix.md) |
| 43 | Confirm hosted CI and nightly on the integrated revision; check publication prerequisites | done | this commit | [43](docs/learn/43-hosted-release-preflight.md) |
| 44 | Configure and verify release environments, pending trusted publishers and manual release build | publication reported by maintainer; configuration unverified | — | — |
| 45 | Full station-594 preprocessing, notebook split/scaler and real-data report artifacts | done (gate passed on retry; limitations recorded) | this commit | [45](docs/learn/45-real-station-validation.md) |
| 46 | Investigate worker timeout clock behavior, full-series LK101 repeatability and integrated LK101/LK202 on notebook split | done (gate and real replay green) | this commit | [46](docs/learn/46-integrated-river-validation.md) |
| 47 | Additional real-data scenarios including station panels, lag availability and controls | done (gate and real-data scenarios passed) | this commit | [47](docs/learn/47-real-station-panel.md) |
| 48 | Investigate full-series runtime and default-budget experience on realistic workloads | done (gate and real replay passed; precision follow-up) | this commit | [48](docs/learn/48-full-series-performance.md) |
| 49 | Correct LK101 sub-microsecond time-key fidelity after reproduced false CLEAR | done (gate and real replay green) | this commit | [49](docs/learn/49-native-time-precision.md) |
| 50 | Preserve native time precision in LK201 split ordering and LK202 gap inference | done (gate and real replay green) | this commit | [50](docs/learn/50-native-split-precision.md) |
| 51 | Preserve exact native publication-lag windows in LK103 after shared cutoff change | done (gate and real replay green) | this commit | [51](docs/learn/51-native-publication-windows.md) |
| 52 | Validate the release candidate against the full benchmark grid, clean backend-only wheels and real reports | done (local) | this commit | [52](docs/learn/52-release-candidate-validation.md) |
| 53 | Prepare patch release and verify hosted validation | local prep done; hosted deferred pending review fixes | 511c0c5 | [53](docs/learn/53-patch-release-preparation.md) |
| 54 | Verify external review and reproduce conditional and pooled-panel failures | done (expected red) | this commit | [54](docs/learn/54-external-review-verification.md) |
| 55 | LK101 conditional late/rare dependency red recipes and honest controls | done (red) | this commit | [55](docs/learn/55-lk101-conditional-red-recipes.md) |
| 56 | LK101 cutoff coverage, truthful reporting, performance and green recipes | done (green; performance review flag recorded) | this commit | [56](docs/learn/56-lk101-cutoff-coverage.md) |
| 57 | LK201/LK202 pooled panel red recipes, independent-model controls and expanded review | done (red) | this commit | [57](docs/learn/57-panel-scope-red-and-review.md) |
| 58 | LK201/LK202 implement and document declared split scope | done (green) | this commit | [58](docs/learn/58-panel-split-scope.md) |
| 59 | LK202 irregular observation-step and business-day red recipes | done (expected red) | this commit | [59](docs/learn/59-observation-gap-red.md) |
| 60 | LK202 observation-step gap contract and implementation | done (green) | this commit | [60](docs/learn/60-observation-step-gaps.md) |
| 61 | LK101 target-availability red recipes and label-passthrough controls | done (expected red) | this commit | [61](docs/learn/61-target-availability-red.md) |
| 62 | LK101 target availability in observation steps and deterministic evidence | done (green) | this commit | [62](docs/learn/62-target-availability.md) |
| 63 | LK101 sparse missing-origin and panel-budget red regressions | pending | — | — |
| 64 | LK101 missing-origin coverage and bounded lazy trial construction | pending | — | — |
| 65 | Accept validated NumPy integer split index arrays from sklearn | pending | — | — |
| 66 | CLI configuration errors, scoped strict exit behavior, version and DatetimeIndex guidance | pending | — | — |
| 67 | LK102 supervised transformer and fitted preprocessing-prefix red recipes | pending | — | — |
| 68 | LK102 supervised refit and fitted preprocessing-prefix support | pending | — | — |
| 69 | Add promised hypothesis properties for look-ahead, depth, ordering, and parity | pending | — | — |
| 70 | Evaluate safe row-subset alignment for common causal drop-null transforms | pending | — | — |
| 71 | Include the published report schema in the wheel and verify metadata | pending | — | — |
| 72 | Gate integrity regression for unexpected OUT_OF_SCOPE on in-scope benchmark controls | pending | — | — |
| 73 | Revalidate revised candidate against full grid, real data, backend-only wheels and hosted workflows | pending | — | — |

Step 33 files: `src/chrona/cli.py`, new `src/chrona/config.py` and
`src/chrona/backends/io.py`, `src/chrona/report.py`, CLI/config tests,
`docs/cli.md`, ADR-029, learning note 33, and this tracker.
Step 34 files: `docs/schema/report-v1.json`, `docs/schema/README.md`,
`src/chrona/report.py`, `benchmarks/run.py`, `pyproject.toml`, `uv.lock`,
report/schema/harness tests, `docs/contracts.md`, `docs/cli.md`, ADR-030,
learning note 34, and this tracker.
Step 35 files: `mkdocs.yml`, `Makefile`, `README.md`, site home, quickstart,
concepts, API, validation, FAQ, scope and learning index, API docstring,
learning note 35 and this tracker.
Step 36 files: `examples/quickstart.ipynb`, `examples/panel_demo.py`,
`examples/river_case_study.py`, `docs/examples.md`, site navigation and index,
learning note 36 and this tracker.

## Outstanding release work

- Hosted Nightly run [52280285009](https://github.com/shishir881/chrona/actions/runs/52280285009), attempt 2, passed full benchmarks and performance on Ubuntu, Windows and macOS for Stage 1 revision `265c46d`.
- Hosted CI [52360721119](https://github.com/shishir881/chrona/actions/runs/52360721119) and Nightly [52373954236](https://github.com/shishir881/chrona/actions/runs/52373954236) passed on `a716974`.
- PyPI metadata confirms 0.1.0 is published; the hosted manual build (52461669896) and tag workflow (52481182184) succeeded. Current trusted-publisher and environment configuration remain unverified.
- The 0.1.1 patch branch is pushed at `511c0c5`; hosted validation and publication are deferred until the step 54 review blockers are resolved.
- ADR-004 strict exit handling is implemented and tested in step 33.
- Ensure new Stage 2 recipes support full mode's regime builder and raise the
  observation minimum as the real case registry grows.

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

### H2–H8 — Stage 1 hardening (2026-12-18 to 2026-12-19)

- Fast-forwarded H1 (`27274f9`) into `stage-1/proof-core` per the user's request.
  All six original regression cases now pass. Panel evidence records A=1, B=3,
  max depth 3 and LK202 LEAK at required gap four steps on both backends.
- Added triggering-trial repetition, incomplete-depth qualification, removed
  LK000 from production registration, and expanded the full benchmark.
- Initial full gate: 720 observations, false alarms 18, recall 1.000,
  parity 0.950, determinism 1.000. All discrepancies were pandas ten-entity
  trailing rolling controls. The grouped rolling operation misassociated keys
  and values on interleaved rows. Sorted both rolling recipes by entity/time,
  preserving their window definitions, and verified direct per-entity values.
- Reran all 144 observations of the affected rolling pair and revalidated
  the entire 720-observation grid with 576 unchanged observations. All expected
  verdicts match; false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 17.751. Original and replacement report files are
  retained under `benchmarks/results/`; the combined `gate.json` records
  provenance. Thresholds unchanged.
- Final `make gate`: 400 passed, 92.73% coverage, fast gate max_s 3.662.
  Standalone 20k × 50 timings pandas 23.980 s and polars 22.339 s passed.
  Separate pandas-only and polars-only wheel installs passed real audits.
- Hosted GitHub Actions check returned HTTP 404; hosted clean-install jobs,
  nightly runs and hosted timing remain unverified. CI configurations now run
  actual detector audits and time the standalone performance check.

### 17 — LK102 red recipes (2026-12-18)

- Registered scaler fit-order leak and control on the Stage 2 branch.
- Four observations were UNDETERMINED with `unknown detector code(s): LK102`;
  recall 0.000, parity 1.000, determinism 0.000 (expected red).
- Integrated Stage 1 hardening before the detector implementation.

### 18 — LK102 core (2026-12-19)

- Integrated the hardened Stage 1 branch into the existing Stage 2 branch,
  preserving the scaler red recipe commit. The four core recipe tests failed
  first with an unknown detector as expected.
- Implemented reference refits and actual fitted transformer comparison in
  repeated isolated workers. Feature input selection, split union semantics,
  predictor-only refusal and matching rules are recorded in ADR-016.
- Added 20 core tests covering both recipe verdicts, matching neither,
  identical references, determinism, crashes, timeout, unsupported input,
  named input columns, and the original fitted state. Prior stage-only
  integration controls explicitly select their original checks now that
  missing LK102 pipeline context is correctly UNDETERMINED.
- `make gate`: 420 passed, coverage 90.57%, 24 observations, false alarms 0,
  recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000, max_s 5.951.
- Targeted full LK102: 144 observations, all expected verdicts, max_s 5.956;
  the report is preserved in `benchmarks/results/gate-lk102-step18.json`.

### 19 — LK102 torture, step evidence and docs (2026-12-19)

- Added the mean-imputer recipe pair and red attribution tests. Six tests
  initially failed because `first_differing_step` was absent; all passed after
  implementing independent prefix comparisons on fitted snapshots.
- Added 39 tests for imputer and multi-step proofs, seeded/unseeded refits,
  sparse categorical outputs, unsorted rows, one-row test sets, passthrough
  stages, unsupported intermediate outputs and worker contracts.
- Prefix attribution records the first observed user/train divergence and
  whether that prefix matches all-data; the full output remains the oracle.
  Documented this in ADR-017 and `docs/detectors/lk102.md`.
- `make gate`: 459 tests, 92.90% coverage (LK102 92%), 28 fast observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000, determinism
  1.000, max_s 3.310. Targeted full LK102: 288 actual observations, all expected
  verdicts, max_s 3.143. Report retained in
  `benchmarks/results/gate-lk102-step19.json`.

### 20 — LK103 publication-lag red recipes (2026-12-19)

- Registered two leak/control pairs for the declared six-hour publication lag.
  Origin rows shift by publication delay alone; target control adds the
  forecast horizon, while the target leak omits that additional shift.
- Daily regimes use one step for the six-hour delay. Each entity has 64 rows
  so even the maximum required shift of 30 hourly steps leaves valid values.
  ADR-018 documents the boundaries and the 36/1296 minimum observation counts.
- Verified actual feature values and publication timestamps on both backends
  and every horizon/frequency/panel combination: 30 recipe and harness tests
  passed. Ruff and mypy passed.
- Targeted red as expected: 8 fast and 288 full observations, all with
  `ValueError: unknown detector code(s): LK103`. Recall 0.000, undetermined
  1.000, parity 1.000, determinism 0.000. Red reports retained in
  `benchmarks/results/gate-lk103-step20-fast-red.json` and
  `benchmarks/results/gate-lk103-step20-full-red.json`.

### 21 — LK103 publication-lag detector (2026-12-21)

- Implemented explicit semantics and per-entity regular target cadence (UTC
  elapsed time), unpublished window `(row_time - required_lag, row_time]`,
  bounded column alteration and repeated triggering trial. Origin rows use
  duration directly. Coincident panel windows share trials but compare every
  sampled entity output. Shared LK101 output validation and row alteration.
- Added 39 core tests. Found and fixed pandas dtype-only false proofs by
  requiring the original native dtype and unchanged outside-window values.
  The independently reproduced LK101 dtype-only behavior was pandas LEAK in
  missing mode versus polars CLEAR. Scheduled step 23 to fix it before more
  detectors. ADR-019 records the scope and boundary rules.
- `make gate`: 522 passed, coverage 92.45%, 36 observations, false alarms 0,
  recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000, max_s 7.580.
- Targeted full LK103: 288 observations, all expected verdicts, max_s 7.550.
  Report retained in `benchmarks/results/gate-lk103-step21.json`.

### 22 — LK103 torture fixtures and docs (2026-12-21)

- Added 33 torture tests, including exact publication boundaries, UTC elapsed
  cadence across daylight-saving transitions, unequal panel cadences,
  irregular origins, categorical missing values, multiple lags, missing or
  duplicate keys, reordered output and global series without an entity key.
- Two infinity witness tests initially failed because both signs were encoded
  as `"nan"`. A separate regression proved the outside-window scalar type
  check was too permissive. Both issues are corrected and documented in
  ADR-020 without altering verdict tolerances.
- Added the LK103 detector documentation and linked the learning note.
- `make gate`: 555 passed, coverage 92.62%, 36 observations, false alarms 0,
  recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.197. Targeted full LK103: 288 observations, all expected verdicts,
  max_s 7.760. Report retained in `benchmarks/results/gate-lk103-step22.json`.

### 23 — LK101 schema preservation (2026-12-21)

- Reproduced three failing regression cases: a pandas dtype-only false LEAK
  and unalterable-window false CLEAR on both backends. Restore invalid or
  ineffective columns while preserving valid changes to future values.
- Require at least one effective trial per nonempty cutoff window and an
  effective change to each witness column for a valid depth probe. A failed
  depth probe leaves the original proof intact. ADR-021 records the contract.
- Six new cases passed. Polars categorical checks use physical codes,
  resolving the initial torture-test compatibility failure.
- `make gate`: 561 passed, coverage 92.22%, 36 observations, false alarms 0,
  recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000, max_s 6.608.
  Targeted LK101 fast: 12 observations, all expected verdicts, max_s 6.511.
  Representative ten-entity panels (horizon 1 hourly and 24 daily): 24
  observations, all expected verdicts, parity and determinism 1.000,
  max_s 12.558. Reports retained in `benchmarks/results/gate-step23.json`,
  `gate-lk101-step23.json` and `gate-lk101-step23-panel.json`.
- Dedicated performance cap: pandas 23.370 s, polars 18.482 s, both under
  30 s. The earlier pandas run (28.205 s) triggered the 25 s review flag.

### 24 — LK203 entity overlap red recipes (2026-12-21)

- Added two paired cases under `goal="new_entities"` with identical data,
  train positions, test timestamps and split sizes. Only test entity
  membership changes. ADR-022 records why a two-entity panel represents
  the minimal holdout regime, with ten entities in the larger regime.
- Each entity has 64 observations; training uses the first 16 timestamps
  and test uses the final 16, leaving a 33-step temporal gap for every
  horizon. Raised minimum observation counts to 40 fast and 1440 full.
- Verified the actual recipe inputs on both backends over all regimes
  and the fast default: 32 recipe and harness tests passed. Ruff and
  mypy passed.
- Targeted red as expected: 4 fast and 144 full observations, all
  `ValueError: unknown detector code(s): LK203`. Recall 0.000,
  undetermined 1.000, parity 1.000, determinism 0.000. Red reports retained
  in `benchmarks/results/gate-lk203-step24-fast-red.json` and
  `benchmarks/results/gate-lk203-step24-full-red.json`.

### 25 — LK203 entity-overlap detector (2026-12-22)

- Registered LK203 and implemented exact typed scalar membership for the
  supplied train and test positions. Evidence records the exact count,
  at most ten IDs and their first train/test row positions. Under
  `future_time`, complete overlap checks return informational CLEAR.
- ADR-023 documents lossless scalar normalization, unsupported temporal
  and composite IDs, and ambiguous mixed numeric identities. Incomplete
  checks are UNDETERMINED unless shared IDs independently prove LEAK
  under `new_entities`.
- 54 targeted detector and recipe tests passed. The first full run
  exposed the default-dispatch integration test's old detector list;
  updated it to verify the required dependency order and LK203's
  informational verdict. Both integration cases passed.
- `make gate`: 615 passed, coverage 92.41%, 40 observations, false alarms
  0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.378. Targeted fast: 4 observations, max_s 0.760; targeted full:
  144 observations, max_s 0.574. Both passed every threshold; reports in
  `benchmarks/results/gate-lk203-step25-fast.json` and
  `gate-lk203-step25-full.json`.

### 26 — LK203 torture fixtures and documentation (2026-12-22)

- Added 30 torture cases on categorical and enum labels, unsigned 64-bit
  IDs, adjacent floats, infinity signs, null and NaN keys, nullable integers,
  mixed numeric identities, missing-like strings, and unsupported temporal
  or array-valued IDs.
- Checked unsorted original row positions, repeated IDs, duplicate
  timestamps, bounded evidence, invalid split refusal and deterministic
  reports. All fixtures passed on the relevant backends.
- Added and indexed `docs/detectors/lk203.md` and the learning note, with
  worked examples, exact typed identity semantics and inconclusive cases.
- `make gate`: 645 passed, coverage 92.47%, 40 observations, false alarms
  0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.021. LK203 targeted fast: 4 observations, max_s 0.717;
  targeted full: 144 observations, max_s 0.411. All expected verdicts.
  Reports retained in `benchmarks/results/gate-lk203-step26-fast.json`
  and `gate-lk203-step26-full.json`.

### 27 — LK204 exact-duplicate red recipes (2026-12-22)

- Added two paired cases using a unique chronological control and one
  exact training-row copy at the first test position. All other row
  values, schema, frame height, split positions and goal remain equal.
  ADR-024 records the exact full-row recipe and temporal consequences.
- Verified actual row tuples on both backends in every regime and the
  fast default. The control has a 33-step temporal gap, and the leak has
  exactly one distinct cross-split duplicate. Raised minimum observation
  counts to 44 fast and 1584 full. 32 recipe and harness tests passed;
  Ruff and mypy passed.
- Targeted red as expected: 4 fast and 144 full observations, all
  `ValueError: unknown detector code(s): LK204`. Recall 0.000,
  undetermined 1.000, parity 1.000, determinism 0.000. Red reports retained
  in `benchmarks/results/gate-lk204-step27-fast-red.json` and
  `benchmarks/results/gate-lk204-step27-full-red.json`.

### 28 — LK204 exact full-row duplicate detector (2026-12-23)

- Registered LK204. Strict typed cell keys preserve full values, native
  nanosecond temporal precision and the canonical null policy. BLAKE2b
  hashes locate candidates, and complete key tuples verify each witness.
  ADR-025 specifies supported encodings and incomplete-check semantics.
- Evidence records distinct duplicate counts, matched test-row counts,
  up to ten original position pairs and hashes. Unknown cells yield
  UNDETERMINED unless a complete pair proves leakage independently.
- Added core tests including forced hash collisions, adjacent floats,
  nanosecond timestamps and durations, mixed scalar identities, missing
  values, unsupported cells, repeated rows and split validation. Updated
  the default-dispatch integration test. 137 targeted tests passed.
- `make gate`: 702 passed, coverage 92.27%, 44 observations, false alarms
  0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.537. LK204 targeted fast: 4 observations, max_s 0.526;
  targeted full: 144 observations, max_s 0.611. All expected verdicts.
  Reports retained in `benchmarks/results/gate-lk204-step28-fast.json`
  and `gate-lk204-step28-full.json`.

### 29 — LK204 torture fixtures and documentation (2026-12-23)

- Added 33 torture cases for categorical/enum labels, nullable integer
  and boolean values, unsigned 64-bit extremes, adjacent float32 values,
  signed zero, infinity, binary strings, date/duration values, DST folds,
  native timestamp units, mixed scalar types and unsupported objects.
- Forced hash collisions across unsorted split positions and verified
  first matching row pairs, bounded evidence, deterministic output,
  independent valid proofs and invalid split refusal. The existing
  detector contract passed all cases.
- Added and indexed `docs/detectors/lk204.md` and the learning note.
- `make gate`: 735 passed, coverage 92.49%, 44 observations, false alarms
  0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.112. Targeted LK204 fast: 4 observations, max_s 0.573;
  targeted full: 144 observations, max_s 0.557. All expected verdicts.
  Reports retained in `benchmarks/results/gate-lk204-step29-fast.json`
  and `gate-lk204-step29-full.json`.

### 30 — LK205 cross-entity and holdout red recipes (2026-12-23)

- Added two pairs for declared future-time and unseen-entity goals.
  Future-time features average other entities at the next (leak) or
  current (control) timestamp. Holdout features use a first-timestamp
  snapshot of held-out (leak) or training (control) entities. Both holdout
  transforms are time-causal; ADR-026 records the full-entity dependency.
- The minimal regime uses a pair, and larger panels retain ten entities.
  Each split has a 33-step temporal gap. Recipe tests verify the actual
  feature values and directly perturb source observations to distinguish
  each dependency. Raised minima to 52 fast and 1872 full observations.
- 58 recipe and harness tests passed; Ruff and mypy passed.
- Targeted red as expected: 8 fast and 288 full observations, all
  `ValueError: unknown detector code(s): LK205`. Recall 0.000,
  undetermined 1.000, parity 1.000, determinism 0.000. Red reports retained
  in `benchmarks/results/gate-lk205-step30-fast-red.json` and
  `benchmarks/results/gate-lk205-step30-full-red.json`.

### 31 — LK205 cross-entity perturbation detector (2026-12-23)

- Registered LK205 with future-time source/affected quantile windows and
  disjoint unseen-entity holdout mode. At most two seeded source groups
  are selected, with all eligible affected entities and shared
  source/cutoff reruns. Evidence reports possible, eligible and sampled
  pairs, completed windows and verified triggering cells. ADR-027
  records the scope and proof semantics.
- Reused schema-preserving perturbations and verified exact outside-window
  values. Exact native keys align outputs and preserve nanosecond cutoff
  ordering; baseline and triggering outputs are repeated in isolation.
  Added core both-backend tests and updated default-dispatch integration.
- 86 targeted detector and recipe tests passed before the precision
  follow-up; all four native precision regressions passed. The final
  full gate includes 36 LK205 core cases.
- `make gate`: 823 passed, coverage 91.61%, 52 observations, false alarms
  0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.374. LK205 targeted fast: 8 observations, max_s 7.905;
  targeted full: 288 observations, max_s 7.774. All expected verdicts.
  Reports retained in `benchmarks/results/gate-lk205-step31-fast.json`
  and `gate-lk205-step31-full.json`.

### 32 — LK205 torture fixtures and documentation (2026-12-25)

- Added 37 both-backend torture tests for irregular and unsorted panels,
  disjoint temporal ranges, singleton entities, missing keys, mixed numeric
  and categorical IDs, one-row holdout tests, schema-preserving input
  changes, native nanosecond alignment, unsupported cells, isolated failures,
  shifted keys, sampled coverage and deterministic evidence.
- Added and indexed `docs/detectors/lk205.md`. ADR-028 records conservative
  choices for ambiguous mixed numeric identities, unsupported value columns
  and full-axis future-time cutoff planning. No detector source changed.
- 129 targeted detector and recipe tests passed; the final gate includes all
  37 new fixtures. The untracked beginner guide PDF was left untouched.
- `make gate`: 860 passed in 193.61s, coverage 91.86%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000, determinism
  1.000, max_s 6.403. LK205 targeted fast: 8 observations, max_s 7.279;
  targeted full: 288 observations, max_s 7.213. All expected verdicts.
  Reports retained in `benchmarks/results/gate-lk205-step32-fast.json` and
  `gate-lk205-step32-full.json`.

### 33 — TOML-driven CLI and strict exit codes (2026-12-25)

- Added `src/chrona/config.py` for strict TOML validation, relative data paths,
  `module:attribute` import strings, split/lag tables, callable/pipeline
  resolution, and CLI overrides. Added `src/chrona/backends/io.py` for
  backend-isolated CSV/TSV/Parquet loading with UTC ISO time-column parsing.
- Replaced the CLI stub with `chrona run audit.toml --format text|json
  --strict --seed --budget` and a custom Typer group mapping Click usage errors
  to exit 3. Extended `AuditReport.exit_code(strict=True)` so non-CLEAR reports
  and `depth_measured=false` exit 2 while LEAK stays 1.
- Added 23 CLI tests, 47 config/loading tests, and strict exit tests; documented
  the schema in `docs/cli.md` and decisions in ADR-029. Local merge of Stage 2
  into `main` fast-forwarded to `09ecc84`; `stage-3/release` was created. Push
  and hosted CI verification remain blocked by missing GitHub credentials.
- Targeted tests: 93 passed in 1.68s. Manual console check: leak exit=1, strict
  JSON leak exit=1, invalid option exit=3.
- `make gate`: 935 passed in 223.00s, coverage 92.19%, 52 observations, false
  alarms 0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.916. `GATE PASSED: lint, types, tests, benchmark`.

### 34 — Published report schema and text summary (2026-12-26)

- Published `docs/schema/report-v1.json` as JSON Schema Draft 2020-12 with
  report/finding/evidence/JSON-value definitions, verdict and reason enums,
  code pattern, and conditional `LEAK`/`UNDETERMINED`/`OUT_OF_SCOPE` rules.
- Added `summary: LEAK=n, UNDETERMINED=n, OUT_OF_SCOPE=n, CLEAR=n` to
  `AuditReport.to_text()` while keeping grouped findings, one-line evidence,
  and one-line scope.
- Added `jsonschema` as a development dependency. `benchmarks/run.py` now
  validates both determinism reports per case; schema failures become
  observation errors and fail the benchmark gate.
- Added schema contract tests for enum sync, valid rich/empty reports, and 16
  invalid-report mutations, plus benchmark-harness validation tests. Updated
  `docs/schema/README.md`, `docs/contracts.md`, `docs/cli.md`, and ADR-030.
- Targeted tests: 67 passed in 4.17s.
- `make gate`: 957 passed in 174.68s, coverage 92.19%, 52 observations, false
  alarms 0, recall 1.000, undetermined 0.000, parity 1.000, determinism 1.000,
  max_s 7.014. `GATE PASSED: lint, types, tests, benchmark`.

### 35 — MkDocs Material documentation site (2026-12-27)

- Reviewed Stage 2 closeout and Stage 3 CLI/report commits. Built the
  Material site with navigation for all eight detector pages, generated
  Python API reference, CLI, report schema, scope and learning notes.
  Added quickstart, concepts, validation and FAQ pages.
- `make docs` builds strictly; `make docs-serve` previews locally.
  Final strict build took 3.54 s. Verified 17 primary pages and local
  link targets; published JSON Schema is byte-identical. Material emitted
  an informational end-of-life notice for May 2027; the requested
  Material stack is retained.
- Executed both Python quickstarts: LEAK then CLEAR. Both CLI variants
  returned CLEAR, exit 0, and strict exit 2 for unmeasured depth.
- `make gate`: 957 passed in 187.73 s, coverage 92.19%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 6.740.

### 36 — Executable examples and Kamala river case study (2026-12-27)

- Reviewed the supplied Kamala water-level notebook and station-594 raw
  CSV. Reproduced its ten-minute binning, numeric conversion and
  0.3–20 m masking. The complete 179,499-bin grid matched the notebook's
  pandas preprocessing within floating-point tolerance (176,626 raw rows,
  7,934 missing/masked bins).
- Selected the first isolated short gap in an otherwise observed 96-row
  window, 2022-09-19 18:00 to 2022-09-20 09:50 NPT. Both backends
  proved LK101 LEAK from the linear interpolation at 2022-09-20 01:50,
  mode noise, seed 3, depth lower bound one ten-minute step.
  Bounded forward fill returned CLEAR on the identical window.
  Synthetic fallback also returned LEAK/CLEAR. Raw data stayed outside
  the repository; the case study records the source fingerprint.
- Executed notebook code cells on both backends (LEAK, CLEAR, LEAK, CLEAR)
  and panel demo (LEAK, CLEAR, LEAK, CLEAR). Notebook execution used plain
  Python because Jupyter tooling was not installed. Added and built the
  examples documentation page.
- `make gate`: 957 passed in 102.58 s, coverage 92.19%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 3.428. Strict docs build passed.

### 37 — Initial full benchmark and determinism follow-up (2026-12-27)

- Initial full grid at `9c2fb59`: 1872 observations, all expected verdicts,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000, max_s
  25.944. Gate failed determinism 0.9994658 because one daily ten-entity
  Polars LK101 lead-shift observation (horizon 7, seed 0) differed on
  repetition. The original JSON result is retained locally.
- Twelve immediate reruns of the identified case were identical. Because
  the initial runner did not retain the differing payloads, the original
  discrepancy's exact cause remains unconfirmed.
- Two regression cases reproduced a timing-dependent depth plan when
  the reported baseline worker duration alone was changed. ADR-031
  replaces the runtime-derived probe count with a deterministic bound;
  actual deadline handling remains. The harness retains both JSON payloads
  on mismatch. 75 targeted detector/depth/integration/harness tests passed
  after correction; the mismatch-payload test passed independently.
- This intra-step correction is committed before the full rerun to ensure
  benchmark provenance names the exact audited code revision.
- After correction, six targeted benchmark repetitions of the identified
  configuration returned LEAK with identical JSON. The clean-worktree
  `make bench-report` rerun at `fdea48f` passed all 1872 observations:
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 8.776. Both reports of every observation
  satisfied the published schema. Retained the full JSON in
  `benchmarks/results/gate-step37-full.json` and published
  `docs/benchmark.md` with provenance and every observation.
- Dedicated uninstrumented LK101 cap passed: pandas 27.947 s (25 s
  review flag), polars 21.700 s, both below 30 s. Strict docs build
  passed. `make gate`: 960 passed in 115.47 s, coverage 92.19%, 52
  observations, false alarms 0, recall 1.000, undetermined 0.000,
  parity 1.000, determinism 1.000, max_s 3.797.

### 38 — Release packaging (2026-12-28)

- Set version 0.1.0 and prepared the source archive and wheel.
- Added community documentation, issue forms, trusted-publishing workflow
  and release procedure. Both distributions passed strict Twine checks.
- Gate passed: 960 tests, 92% coverage, 52 observations, zero false alarms,
  recall, parity and determinism 1.000, undetermined 0.000, max_s 7.685.
- Hosted CI and publication are pending. Next: separate clean wheel installs.

### 39 — Clean wheel checks (2026-12-28)

- Built 0.1.0 and tested independent pandas-only and polars-only environments
  with the shared release smoke script. Both passed leak, honest control,
  CLI JSON and strict exit-code checks.
- Recorded hosted Stage 1 nightly success on three platforms.
- Gate passed: 960 tests, 92% coverage, 52 observations, zero false alarms,
  recall, parity and determinism 1.000, undetermined 0.000, max_s 6.948.
- Local Stage 3 complete; merged-release hosted CI and publication pending.

### 40 — Hosted release verification (2026-12-28)

- Remote `main` and local Stage 3 were both at `081d819` when verified.
- CI run 52299703539 failed: both Python test jobs exited 2; lint/types,
  fast benchmark/performance and both clean installs succeeded.
- Fresh Git archive collected 960 tests in 4.90 s on local Python 3.12.3.
  Detailed hosted test logs were inaccessible without authentication.
- No nightly run for the merged revision was present in the queried runs.
  The targeted docs suite reproduced a failure: Step 39 has 308 words,
  above the configured maximum of 300 (1 failed, 3 passed). This is a
  plausible cause of the hosted failures, which remain unconfirmed.
  Step 41 records the correction. No gate threshold changed.

### 41 — CI test regressions (2026-12-28)

- With `CI=true GITHUB_ACTIONS=true`, CLI and learning-note tests reproduced
  two failures: ANSI escapes split the option text and Step 39 exceeded 300 words.
- Shortened Step 39 to 291 words and used Click's ANSI removal in the help
  test, parameterized for both environment settings. Targeted tests: 28 passed.
- Strict docs build passed in 7.49 s. `make gate` with CI flags: 961 passed in
  200.79 s, coverage 92%, 52 observations, false alarms 0, recall 1.000,
  undetermined 0.000, parity 1.000, determinism 1.000, max_s 7.244.
  Hosted validation of the correction remains pending.
- Maintainer-provided logs subsequently confirmed both failures (958 passed,
  2 failed in each job) and revealed both jobs ran Python 3.12.16.
  Interpreter selection is tracked in step 42 for the next turn.

### 42 — CI Python matrix (2026-12-28)

- Set `UV_PYTHON` explicitly in CI, nightly and release jobs using uv,
  with the test job deriving it from the matrix. Assert the interpreter
  major and minor version before `make test`.
- Fresh environments confirmed Python 3.11.18 and 3.13.18. First 3.11 gate:
  1 failed, 960 passed in 231.68 s (LK101 trailing rolling control returned
  UNDETERMINED). The isolated audit returned CLEAR; exact failure reason
  unconfirmed. Retry: 961 passed in 200.82 s, coverage 92.19%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 6.658. Python 3.13: 961 passed in 183.16 s,
  coverage 92.19%.
- Python 3.11 uninstrumented performance: pandas 26.847 s (25 s review flag),
  polars 22.052 s; both below 30 s. Fresh 0.1.0 wheel and both independent
  backend installations passed smoke checks. Strict docs build passed.
- GitHub dry-run push returned `could not read Username for 'https://github.com':
  terminal prompts disabled`. Authentication is required for hosted validation.

### 43 — Hosted release preflight (2026-12-29)

- Confirmed CI run 52360721119 at `a716974` passed all six jobs, including
  both version assertions and both clean backend installations.
- Nightly run 52373954236 at the same revision passed full benchmarks and
  performance on Ubuntu (18 min), Windows (20 min) and macOS (60 min).
- GitHub public API returned an empty environment list and 404 for
  `v0.1.0`. PyPI and TestPyPI returned 404 for the `chrona` JSON endpoint.
  No visible project is published; registration availability remains subject
  to the package indexes. Maintainer account configuration is required.
- `make gate` on Python 3.11.18: 961 passed in 95.37 s, coverage 92%, 52
  observations, false alarms 0, recall 1.000, undetermined 0.000, parity
  1.000, determinism 1.000, max_s 3.052. No publication attempted.


### 45 — Real station validation (2026-12-29)

- Maintainer reports 0.1.0 published. Source under test matches every Python
  module in the locally built 0.1.0 wheel. The published artifact itself
  was not downloaded in this step.
- Reproduced all 179,499 station-594 ten-minute bins, with 7,934 missing
  before interpolation/forward fill and 6,589 after either fill. The
  notebook's strictly longer-than-36 chunks produced 52 training and six
  test chunks with 118,896/52,947 fitted levels and 117,024/52,731 forecast
  origins. The actual 7h20m split gap passed the horizon-only LK202 check.
  Both backends confirmed the original train-only scaler, LK201 and LK204;
  deliberately all-data-fitted scalers and reversed splits produced LEAK.
- Both backends proved LK101 LEAK for linear interpolation and CLEAR for
  forward fill in the selected original window and a held-out test window.
  The latter covers 2024-11-12 23:10 to 2024-11-13 15:00, with a proved
  affected origin at 07:00 on November 13 and one-step depth lower bound.
- Full pandas interpolation proved LEAK at 2024-02-21 13:40, cutoff 14:50,
  but depth measurement timed out. Full Polars interpolation initially
  timed out and its 180 s retry reproduced the witness with depth lower
  bound 102 (17h). Full Polars forward fill completed CLEAR; pandas forward
  fill remained UNDETERMINED after the 180 s retry. The latter reported an
  original-transform timeout despite a measured total duration of 21.37 s.
- The 22 local JSON audit reports passed the report-v1 schema and canonical
  serialization round-trip. Local CSV, plots, witness replay and reports
  are in `local-results/station-594/full-validation/` and excluded from
  the commit. The 17h depth lower bound implies a 17h10m required gap under
  LK202's formula, exceeding the original 7h20m gap; the combined detector
  replay is tracked as step 46.
- Initial gate: 961 passed in 196.58 s, coverage 92.19%, 52 observations,
  false alarms 0, recall 0.962, undetermined 0.019, parity 0.962,
  determinism 0.981, max_s 9.945. Failed parity and determinism: pandas
  `lk101-shift-neg1-leak` first returned `code_timeout` for the original
  transform and then LEAK. Both report payloads retained locally. Installed
  joblib uses `time.time()` for callback timeout accounting; observed host
  wall-clock jumps are a possible explanation for early timeouts, not yet
  confirmed. Retry gate passed with 961 tests in 193.42 s, coverage 92.19%,
  52 observations, false alarms 0, recall 1.000, undetermined 0.000, parity
  1.000, determinism 1.000, max_s 7.294. No threshold was modified.


### 46 — Worker timeout correction and integrated real-data replay (2026-12-29–30)

- Red regression simulated advancing joblib's callback calendar clock;
  the 10 s budget reported timeout after 0.068856731 elapsed s. The exact
  cause of every earlier historical timeout remains unverified.
- ADR-032 replaces `Parallel` callback waits with a direct reusable loky
  process executor per calling thread and process ID. Future waits use
  elapsed time. Failed calls retire the worker. The genuine timeout,
  worker termination/recovery and concurrent-audit tests passed (11 runner
  tests). The successful full-series path uses the new elapsed-time wait;
  final worker-failure cleanup refinements were tested at the gate.
- Replayed LK101 plus LK202 together on 179,499 observed bins, the exported
  notebook labels and original 117,024 train/52,731 test origins, with a
  300-second budget. Both pandas linear runs (238.993, 233.724 s) and
  Polars linear runs (123.133, 126.477 s) returned LEAK for both detectors.
  Depth lower bound 102, cutoff 2024-02-21 14:50, affected 13:40;
  actual gap 7h20m < required minimum 17h10m. Both pandas forward-fill
  runs (109.028, 113.256 s) and Polars forward-fill runs (55.812, 55.949 s)
  returned CLEAR for both checks; LK202 explicitly horizon-only.
- Four repeat pairs were byte-identical; pandas/polars findings and scope
  except backend were identical for both transforms. All eight reports
  passed report-v1 schema and canonical serialization checks. Local outputs
  and actual split plot are in `local-results/station-594/integrated-validation/`.
  The default budget remains too short for some full-series workloads;
  step 48 records a runtime investigation without changing gate thresholds.
- `make gate`: 964 passed in 168.51 s, coverage 92.19%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 4.366. Dedicated uninstrumented performance
  (concurrent with full river replay): pandas 20.816 s, polars 19.876 s;
  both below 30 s. No package publication in this micro-step.


### 47 — Real station panels and availability scenarios (2026-12-30)

- Station 665 has 312,837 raw rows, 372,111 ten-minute bins and 59,610
  missing bins; no station-specific plausibility range was declared. The
  594 notebook range was retained. The overlapping axis has 179,499 bins,
  including 159,717 with observations at both stations. Selected first and
  last complete disjoint seven-day windows, June 30–July 7 2022 and
  October 21–28 2025; 1,008 origins per station per window. The raw CSVs
  contain observation times and levels, and Note.xlsx reports ten-minute
  cadence. The scanned inventory supplies year ranges; no actual receipt
  timestamps or per-observation delivery schedule are available.
- Both backends on both real panels: future peer LK205 LEAK; same-time
  peer LK205 CLEAR and LK103 LEAK under the explicitly declared ten-minute
  completed-bin policy; previous completed peer LK103/LK205 CLEAR. Shared
  station IDs LEAK for `new_entities` and CLEAR for `future_time`. Disjoint
  holdout LK203 CLEAR but held-out calibration LK205 LEAK; train-only
  calibration CLEAR for both. Target-row horizon 3 with a ten-minute shift
  LEAK; 40-minute shift CLEAR. Missing schedule shows LK103 UNDETERMINED
  (`lag_unresolvable`). These are constructed scenarios on measured values.
- Station-665 actual gap at 2020-09-16 04:20: LK101 interpolation LEAK,
  depth lower bound one; forward fill CLEAR. Real bin at 2022-11-06 13:50
  contains 1.99300098419 m at 13:50:00 and 2.00700092316 m at 13:56:34;
  the completed mean 2.0000009536750003 m necessarily uses that later
  observation. Selected it at first quantile of a complete 96-row window;
  LK103 proves LEAK at 13:50 under bin-close policy and CLEAR for previous
  complete bin. Supplementary LK204 controls copy one real training row
  into a distinct test position; both backends prove LEAK and CLEAR on
  the original panels, respectively.
- Initial example run hit a Polars conversion dependency on optional Arrow
  for pandas string extension columns. Switched to native scalar lists,
  retained initial logs and reran. 112 schema-valid canonical reports,
  56 byte-identical repeat pairs, 28 matching cross-backend scenario pairs;
  144 findings: 56 LEAK, 80 CLEAR, eight intentional missing-schedule
  UNDETERMINED. Longest run 4.621 s. Exported complete 665 grid, overlapping
  grid, selected windows, report matrix and plots locally. Added
  `/local-results/` to `.gitignore`: 338 generated artifacts were cluttering
  Source Control; only the six step files are intended for commit.
- Initial gate process terminated during tests with exit 143, without a
  reported test failure. Retry: 964 passed in 162.26 s, coverage 92.19%,
  52 observations, false alarms 0, recall 1.000, undetermined 0.000,
  parity 1.000, determinism 1.000, max_s 4.117. No detector implementation
  or threshold changed in step 47.


### 48 — Full-series audit performance (2026-12-30)

- Profiled a 20,000-row actual station-594 slice around the full-series
  witness. Baseline instrumented causal 29.444 s, linear 57.928 s. The
  latter spent 21.872 cumulative seconds in fingerprinting and 19.467
  in key alignment (overlapping profiling costs). Intermediate optimized
  profile repeated the canonical reports byte-identically in 7.885 and
  13.195 s. Corrected a pandas 3 Timestamp module-name guard afterward.
- ADR-033 introduces restricted native Float64 and naive microsecond-aligned
  datetime fast paths for full-key uniqueness/alignment, comparisons and
  repeat equality; uses the preexisting scalar fallback for other types.
  Preserve the symmetric math.isclose rule, missing-value equality and
  row-major witness, full key set and unique correspondence, exact repeated
  output equality or canonical hash fallback, unchanged seed, columns,
  alteration modes and dtype/outside-window guard. Cache frame height;
  reuse a verified global time mask across modes. Added 13 targeted
  regressions, including public single-series LEAK/CLEAR on both backends.
- Full station-594 integration at the default 60 s budget: pandas linear
  35.021/31.163 s, forward fill 13.369/13.512 s; polars linear
  27.745/25.879 s, forward fill 10.554/11.263 s. All repeat pairs
  byte-identical and both backends match; findings/evidence and scope
  aside from budget exactly match step 46. Depth 102, gap 7h20m versus
  17h10m lower bound. Full station-665 grid (372,111 rows) with default
  budget: causal forward fill CLEAR (pandas 27.729 s, polars 19.380 s),
  deliberately future-row feature LEAK, depth one (20.601/16.017 s).
  The 12 reports passed schema and canonical round-trip. Runtime plot
  and actual run summaries are in the ignored local results directory.
- Precision inspection reproduced an existing defect: an output transform
  shifts all 24 native timestamp keys by 1 ns and returns the original
  causal feature. LK101 incorrectly returns CLEAR. Verified against an
  archived HEAD before optimization and current source. Legacy scalar
  alignment converts pandas timestamps to Python microsecond datetimes.
  Step 49 is a release blocker; the local reproduction retains actual
  input and transform. This performance step does not change that fallback.
- First gate: 973 passed in 180.52 s, coverage 91.72%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity and determinism
  1.000, max_s 4.224. Dedicated uninstrumented performance concurrent with
  the gate: pandas 22.993 s, polars 22.006 s, both under 30 s. Added four
  public API regressions to exercise the native single-series paths.
  Final `make gate`: 977 passed in 166.00 s, coverage 92.04%, 52
  observations, false alarms 0, recall 1.000, undetermined 0.000, parity
  1.000, determinism 1.000, max_s 4.517. No gate threshold changed.

### 49 — Exact native time keys (2026-12-30)

- Reproduced six failing LK101 cases on pandas and Polars. A one-nanosecond
  output-key rewrite returned false CLEAR; 24 distinct nanosecond origins
  collapsed into duplicate scalar keys. All six regressions passed after
  correcting native temporal alignment and cutoff selection.
- Temporal feature comparison and repeated output checks now use exact
  temporal keys. Dense axes retain native ticks through window selection,
  affected-row lookup and depth probing. Added reordered-output, altered-key,
  timezone-aware panel, duration and temporal-feature cases. Targeted suite:
  158 passed in 24.63 s. Strict docs build passed in 9.10 s.
- Four full station-594 integrated audits (179,499 rows, 60 s budget):
  pandas linear 43.417 s and causal 15.750 s; polars linear 34.056 s and
  causal 12.210 s. Linear LK101/LK202 LEAK, depth 102; causal both CLEAR.
  All four schema-valid reports are byte-identical to step 48, including
  evidence. Outputs: `local-results/precision-step49/default-budget/`.
- A separate eight-row chronological split with consecutive 1 ns timestamps
  reproduced LK201 false LEAK on Polars (pandas CLEAR) and LK202
  UNDETERMINED on both despite a positive one-step gap. Reproduction and
  actual JSON are stored in `local-results/precision-step49/split-precision-repro.py`
  and `split-precision-repro.log`. Step 50 tracks this release blocker.
- `make gate`: 991 passed in 206.32 s, coverage 92.01%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 4.356. Dedicated 20k × 50 performance:
  pandas 21.192 s, polars 18.894 s. No threshold changed.

### 50 — Exact split ordering and gaps (2026-12-30)

- Introduced fourteen red regressions covering native nanosecond datetime,
  aware datetime and duration axes, equal/reversed origins, irregular
  cadence, entity-specific gaps, missing timestamps and LK101 depth
  integration. Before the fix, all fourteen failed in 1.59 s. A cadence of
  1,500 ns and measured gap of 2,500 ns previously returned CLEAR against a
  two-step requirement on both backends.
- Both split detectors consume precise native time points. LK202 computes
  differences and horizon-plus-depth multipliers in exact integer
  nanoseconds for sub-microsecond axes. Evidence includes exact time points
  and signed gap strings, preserving ordinary units. Targeted suite:
  122 passed in 11.52 s. The original eight-row split reproduction now
  returns CLEAR on both backends with its exact 1 ns cadence.
- Replayed all four station-594 integrated audits (179,499 rows) while the
  gate was running: pandas linear 58.712 s and forward fill 22.286 s;
  polars linear 37.342 s and forward fill 13.169 s. All four schema-valid
  reports are byte-identical to step 49. Split-only LK201/LK202 on both
  backends returned CLEAR: measured 7h20m, horizon-only requirement 10m.
  The linear interpolation proves depth 102 and thus a 17h10m minimum.
  Outputs are in `local-results/precision-step50/default-budget/` and
  `local-results/precision-step50/real-split/`.
- Checked another consumer of the shared exact cutoff type. With an hourly
  datetime axis offset by one nanosecond, an origin-row transform reads a
  source having a one-hour publication lag. Both backends currently return
  LK103 UNDETERMINED (`lag_unresolvable`, every time key must be a nonmissing
  datetime). The native cutoff is a `TemporalPoint` rather than a Python
  datetime. Reproduction: `local-results/precision-step50/publication-precision-repro.py`
  and `publication-precision-repro.log`. Step 51 tracks the correction.
- `make gate`: 1005 passed in 199.13 s, coverage 92.05%, 52 observations,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 2.725. Dedicated 20k × 50 performance:
  pandas 16.395 s, polars 10.400 s. Strict docs build passed in 9.55 s.
  No threshold changed.

### 51 — Exact publication windows (2026-12-31)

- Reproduced native cutoff rejection, one-nanosecond boundary shortfalls,
  repeat inconsistency and temporal witness rounding. Initial red suite:
  14 failed, 2 passed in 3.34 s. A separate temporal-source control proved
  false LEAK on Polars when rebuilding a column changed an already-published
  value outside the allowed window (1 failed in 2.41 s).
- LK103 now consumes exact native time points and computes the publication
  window and prediction origin with integer nanosecond shifts where needed.
  The whole-microsecond regular target cadence contract remains enforced.
  Native source guards discard trials that cannot preserve outside-window
  values; exact fingerprints and temporal evidence preserve reproducibility.
  A temporal source that cannot be effectively altered without precision
  loss returns UNDETERMINED instead of inventing a proof.
- A declared 1,001 ns delay was rounded down to 1,000 ns, accepting an
  unpublished dependency. The timedelta-subclass and numeric/string
  regressions exposed six failures. Duration parsing now checks decimal
  microsecond representability before conversion; loss of declaration
  precision yields `lag_unresolvable`. Ordinary lag formats are retained.
  Final targeted detector, recipe, contract and parser suite: 176 passed
  in 29.22 s.
- Replayed 24 original LK103-related real station panel and bin-timing
  reports on both backends. Every verdict matched and every JSON report was
  byte-identical to step 47. A controlled representation check shifted the
  actual 96 station-665 observation timestamps by 1 ns, preserving their
  measured values and cadence. All eight origin/target leak/control reports
  were correct; the two leak evidence pairs exactly match across backends.
  All 32 reports passed schema validation. Outputs and replay script are in
  `local-results/precision-step51/real-publication/` and
  `local-results/precision-step51/replay-publication.py`.
- First gate before the duration-parser correction: 1024 passed in 235.20 s,
  coverage 92.19%, 52 observations, zero false alarms, recall/parity/
  determinism 1.000, undetermined 0.000, max_s 4.801.
- Final `make gate`: 1030 passed in 182.78 s, coverage 92.13%, 52
  observations, false alarms 0, recall 1.000, undetermined 0.000, parity
  1.000, determinism 1.000, max_s 4.151. Dedicated 20k × 50 performance:
  pandas 19.237 s, polars 19.278 s. Strict docs build passed in 8.56 s.
  No gate threshold changed.

### 52 — Release candidate validation (2026-12-31)

- Full grid on clean revision `decf7da22aba1b6ce48fc1550972513b440c0a2a`,
  Python 3.12.3, Linux x86_64, pandas 3.1.2 and polars 2.2.0:
  1872 observations, every expected verdict, zero observation errors,
  false alarms 0, recall 1.000, undetermined 0.000, parity 1.000,
  determinism 1.000, max_s 13.314. No failed payloads were produced.
- Built `chrona-0.1.0-py3-none-any.whl` from the candidate. Offline
  dependency resolution was blocked by unavailable compatible cached
  packages; online installation succeeded in two fresh environments.
  Both passed the installed CLI and all 26 baseline recipes independently.
  Wheel SHA-256:
  `0c93868c67980e94b5683d112395fdfe7cea96ffd78826dab13d3371ee618945`.
- Validated 148 saved reports (112 station-panel, four full station-594,
  32 publication-window reports), including canonical JSON round-trip,
  expected findings, repeat equality and backend verdict parity.
  These are verification of existing artifacts; the earlier replay
  results provide the real-data execution evidence.
- `make gate` passed: 1030 tests in 198.67 s, coverage 92.17%, 52 fast
  observations, false alarms 0, recall/parity/determinism 1.000,
  undetermined 0.000, max_s 4.761. Dedicated runtime: pandas 17.081 s,
  polars 16.257 s. The full grid ran concurrently during the fast gate
  and runtime check. All thresholds were preserved.
- Local artifacts: `local-results/release-step52/full.json`, `full.md`,
  `full.log`, `benchmark-environment.txt`, `gate.log`, `gate-fast.json`,
  `performance.log`, `wheel-smoke-online.log`, `real-reports.log` and
  the wheel with its checksum. No new release blocker was observed in
  these checks. Current-revision hosted validation and release packaging
  remain pending.

### 53 — Patch release preparation (2026-12-31)

- Updated `pyproject.toml`, the fallback package version and `uv.lock`
  to 0.1.1. Locked sync succeeded; only the Chrona entry changed in the
  dependency lock. Preserved the full benchmark provenance from step 52
  in the refreshed `docs/benchmark.md`, with every individual observation.
- Updated README, changelog, validation and release procedure. Public
  PyPI metadata confirmed 0.1.0 is the published version and the remote
  has the v0.1.0 tag at `a716974`; no v0.1.1 tag exists. GitHub Actions
  reported success for the manual build (52461669896) and tagged release
  (52481182184). Current patch hosted runs remain unverified.
- Built the 0.1.1 wheel and source distribution; strict Twine checks passed.
  The installed package and CLI passed in separate pandas-only and
  polars-only environments. Verified distribution versions and Python
  requirement. The build, smoke logs and checksums are retained in
  `local-results/release-step53/`.
- `make gate` passed: 1030 tests in 211.87 s, coverage 92.17%, 52 fast
  observations, zero false alarms, recall/parity/determinism 1.000,
  undetermined 0.000, max_s 4.431. Dedicated performance: pandas 17.392 s,
  polars 16.700 s. Strict docs build passed.
- Remote stage branch still at `d6d5a3f`; main at `a716974`. An
  authenticated push and hosted workflow run are required for step 53
  completion. Git push dry-run failed with "could not read Username".
  No tag or distribution was uploaded. Resume after authentication.

### 54 — External review verification (2026-12-31)

- Reproduced LK101 conditional leads on 100 integer-timestamp rows. Cutoffs
  were exactly 29, 49 and 79. The lead activated at row 70 was caught; leads
  activated at rows 80, 90 and 98 all returned CLEAR. A rare-event feature
  used the next row only where x > 500 (one event at row 41); both backends
  returned CLEAR. Changing just x at row 81, 99 or 42 changed the corresponding
  prior output from 81 to 12426, 99 to 12444, and 42 to 12387, respectively.
  These are direct witnesses independent of Chrona's sampling. The reports
  already disclose three cutoffs and effective trial counts, but README's
  unconditional LK101 claim overstates finite perturbation coverage.
- Reproduced the pooled-panel case: A train Feb 9/test Feb 25; B train Apr 9/test
  Apr 25. LK201 and LK202 both returned CLEAR on pandas and polars with
  `entity="entity"`. With global LK201 scoping, both returned LEAK; the test
  origin on Feb 25 precedes the pooled train row on Apr 9. Independent models
  could legitimately use per-entity splits, so the remedy requires a declared
  contract. The original plan specifies "in its scope"; the current documented
  assumption is narrower than the pooled use case.
- Independent assertions in `local-results/review-step53/test_review_repros.py`:
  eight expected failures in 4.67 s (six LK101, two LK201). Reports and
  reproducible input definitions are stored with the red log. No product code
  was changed in this verification step.
- Confirmed honest lag plus drop-null yields UNDETERMINED
  (`rows_not_alignable`, 99 output rows vs 100 inputs). No tests import
  Hypothesis, although the implementation plan calls for generated properties.
  Existing parameterized examples provide limited coverage. The full grid
  repeats 13 leak and 13 control recipes across settings, so it does not
  establish broad recall outside those families.
- LK103 nanosecond-phase and boundary tests: 10 passed in 3.74 s. Timing-plan
  regression: 2 passed in 2.68 s. The original step 37 mismatched payloads
  remain unavailable; the related timing-sensitive schedule was reproduced
  and corrected, and both subsequent full grids passed. No new determinism
  failure was identified here.
- Published benchmark documentation now identifies the clean detector
  revision `decf7da`, with 1872 observations and 100% in-family results.
  GitHub API confirms zero hosted runs and zero open integration PRs for
  `511c0c5`; the remote branch matches that revision. PyPI independently
  confirms Chrona 0.1.0 is already published.
- Release preparation is on hold. Steps 55–61 record the newly verified
  work before implementation. No thresholds were changed.

### 55 — Conditional LK101 red recipes (2026-12-31)

- Registered three leak/control pairs on the same 100 observations per
  entity: a lead versus lag from origin 80, a lead versus lag from origin
  98, and a lead versus lag only at the large observation (x=1000) at
  origin 41. Outside active origins the feature equals the current x.
  Each recipe supports all horizon, frequency, panel and seed regimes.
- Independent recipe-value tests initially found that panel synthesis uses
  globally increasing x values, which would create extra threshold events.
  The rare-event recipe now uses per-entity ordinal values with one large
  event; the original shared synthetic builder and other recipes retain
  their behavior. All 35 recipe/harness tests passed in 7.59 s.
- Targeted benchmark red (12 observations): all six leak cases returned
  CLEAR, all six honest controls returned CLEAR. False alarms 0, recall
  0.000, undetermined 0.000, parity/determinism 1.000, max_s 5.658.
- Expanded fast benchmark red (64 observations): recall 0.812 overall,
  LK101 recall 0.500, other detector recalls 1.000, false alarms 0,
  undetermined 0.000, parity/determinism 1.000, max_s 4.586. Raised the
  minimum observation counts to 64 fast and 2304 full for 32 registered
  recipes. The protected verdict and runtime thresholds are unchanged.
- Lint, format and strict mypy passed. The red benchmark is intentional;
  detector source is unchanged in this recipe step. Logs and observations:
  `local-results/review-step55/`. Step 56 is the green correction.

### 56 — Bounded LK101 cutoff coverage (2026-12-31)

- ADR-037 adds final usable distinct origin, robust numeric value/incoming
  movement ranking, and seeded largest-gap selection to the established
  quantiles. Additional per-entity boundaries are capped at six for small
  workloads with sufficient budget and three otherwise. Preserve original
  quantile trial order and seed mapping. Supplemental flip and noise both
  run; missing is a fallback when neither is effective. A separate
  eight-row reproduction demonstrated why flip alone could miss a
  zero-valued future source if another column changed. The noise trial
  now proves the lead on both backends.
- Added `scope.lookahead_coverage` with eligible/planned/checked boundary
  counts, planned/runnable/completed trials and sampled status. CLEAR
  explicitly describes tested perturbations. Updated README, site home,
  methodology, contracts of coverage and full-grid observation minimum.
  LK103 and LK205 keep their independent cutoff schedules.
- First expanded 20k × 50 runtime attempt: pandas 31.487 s, time-budget
  UNDETERMINED while building trials. Finite native Float64 batched
  noise/flip operations preserve scalar values and seeds; missing mode
  rebuilds None values. Reuse exact-scope guarded row positions, retain
  ambiguous missing-entity fallback and existing schema/untouched-row
  validation. Six scalar-equivalence tests passed on both backends.
- New targeted tests (21 passed in 9.95 s) cover seeded gap planning,
  unusual movement, final nanosecond boundary, zero-source late lead,
  exact mode results and coverage. Seven alteration/fallback tests
  passed. Original proof/depth fixtures retained their witnesses; three
  planned-trial-count assertions changed to reflect the widened plan.
- Conditional fast benchmark: all 12 expected verdicts. Representative
  daily ten-entity regime (horizon 24, seed 2): all 12 expected verdicts,
  deterministic repeats, max_s 28.825. Final `make gate`: 1073 passed in
  211.75 s, coverage 92.31%, 64 observations, false alarms 0, recall 1.000,
  undetermined 0.000, parity/determinism 1.000, max_s 4.493.
- Final dedicated runtime, all 15 planned trials completed: pandas
  18.948 s, polars 28.234 s (25-second review flag). Isolated repeat:
  pandas 19.205 s, polars 15.693 s; both runs met 30 s. Strict docs build
  passed. Artifacts: `local-results/review-step56/`.
- No release thresholds changed. The full expanded grid, real-data replay
  and hosted validation remain for the release revalidation step. The
  pooled-panel LK201/LK202 issue is still a release blocker.

### 57 — Panel scope red recipes and expanded external review (2026-12-31)

- Independently validated the expanded review against `f389082`. The
  reviewer describes the older `d6d5a3f` branch and 1005-test gate.
  Step 56's 1073-test / 64-observation gate is the latest green gate.
  The named `chrona_review_probes.zip` was not present locally, so these
  are independent reconstructions from the supplied descriptions,
  not execution of the reviewer's exact 80 probes. Requested the archive.
- Scope contract ADR-038: explicit global training scope for pooled
  models; explicit entity scope for independent models. Undeclared
  shared-entity panels with conflicting outcomes are inconclusive.
  No universal assumption of independence or pooled training.
- Added pooled leak, pooled chronology control and independent control
  cases for LK201 and LK202. On pooled LK201 the correct model training
  window overlaps evaluation; on LK202 the global gap is too short even
  though individual entity gaps equal the horizon. The same staggered
  input is honest for independent models. Full regime geometry and
  harness tests: 35 passed in 2.84 s. Registry minima: 76 fast, 2736 full.
- Targeted benchmark: 12 observations, all UNDETERMINED because the
  step 58 `split_scope` argument is still unsupported. Recall 0.000,
  undetermined 1.000, determinism 0.000, parity 1.000, false alarms 0.
  Separate direct assertions without the new argument failed on all four
  detector/backend combinations (4 failed in 1.05 s): current CLEAR,
  required UNDETERMINED for undeclared conflicting scopes. Red is expected.
  Ruff, format and strict mypy passed. The detector code is unchanged.

#### Expanded review findings (current candidate)

| Claim | Finding and action |
|---|---|
| LK101 fixed quantiles, late/rare leads | Step 56 fixed the cited cases with added bounded cutoffs, explicit coverage and precise README claim. Finite perturbation coverage still has limits. |
| Sparse bfill/interpolation | Confirmed on both backends for five missing rows at 7, 20, 42, 51, 84 among 100 observations. Both transforms return CLEAR; seeds 42 and 13 have missing origins hit by the plan and return LEAK. Altering only source row 43 changes affected row 42 from 43 to 1043 (bfill) and 42 to 542 (linear interpolation). Steps 63–64. |
| Target availability | Confirmed: feature alias of y and y.shift(1) both CLEAR with origin semantics and horizon 7. At origin 10, label rows 10 and 9 become available at origins 17 and 16, respectively; changing only those labels changes the feature. y.shift(7) is a correct CLEAR control (label row 3 available at origin 10). Explicit label-as-feature dependency differs from proposed statistical target-echo probes and from passing the named label output column through unchanged. Steps 61–62. |
| LK202 business-day gap | Confirmed: train ends Fri Jan 5, test starts Thu Jan 11, four observed steps; elapsed six days satisfies inferred five-day requirement incorrectly for a five-observation horizon. Five-step control is CLEAR. Steps 59–60: define observed-step arithmetic while distinguishing declared calendar cadence and missing observations. |
| LK201 pooled panel | Confirmed, red recipes added here. Step 58. |
| LK204 copied values at a new timestamp | Confirmed CLEAR under documented complete-row equality; different timestamps are different rows. Time-excluding identity requires a user-declared sample identity rule, since identical readings can be legitimate. No automatic time exclusion or near-duplicate expansion. |
| CLI exit semantics | Mistyped time column exits 0 with OUT_OF_SCOPE, a dangerous configuration-error distinction; strict LK201-only CLEAR exits 2 because unmeasured depth is applied globally. Both are currently tested/documented behavior, so refine deliberately in step 66. Retain the meaningful strict LK202 horizon-only refusal from ADR-004 and documented non-strict report semantics for genuine inconclusive audits. |
| Panel budget | Confirmed on 40 entities × 60 rows: a 0.2 s budget took 3.067 s before code_timeout during eager base-trial construction. Exact reported 200/500-entity timings were not reproduced. Steps 63–64: bounded lazy generation/checkpoints. A simultaneous multi-entity perturbation requires proof that all changed rows are future relative to each compared origin; avoid conflating independent per-entity evidence with cross-entity dependencies. |
| sklearn splits | Both backends reject TimeSeriesSplit NumPy integer arrays as SPLIT_INVALID; equivalent Python integer lists are CLEAR. Step 65. Multi-fold/three-way workflows are separate API extensions, not a wrong single-split verdict. |
| LK102 supervised steps and full pipeline | SelectKBest yields code_crashed (estimator requires y); predictor-ending Pipeline yields documented PIPELINE_UNSUPPORTED. Steps 67–68: perform supervised clone refits with the appropriate target and audit the actually fitted preprocessing prefix, preserving the three-way rule and never fitting a predictor. |
| Row drops / DatetimeIndex | Documented UNDETERMINED for row-count change, verified in step 54; safe stable subsets require key-based alignment and changed membership must remain inconclusive (step 70). DatetimeIndex-only time returns OUT_OF_SCOPE with missing time column; give a reset-index hint in step 66, preserve explicit time column contract. |
| Hypothesis / mutation checks | No Hypothesis imports in project tests; generated properties remain needed (step 69). Reviewer's mutation and cross-entity attribution examples require the missing archive; existing LK205 in-family benchmark passed. |
| Benchmark and gate | Current published 1872-observation report at clean `decf7da` accurately identifies its older source. The expanded full grid must rerun before release (step 73). Additional harness defect: two in-scope controls returning OUT_OF_SCOPE, two correct leaks produce zero gate failures despite control_mismatches=2. Step 72 will reject unexpected out-of-scope controls without lowering existing thresholds. |
| Determinism | Step 37's original mismatched payloads remain unavailable. Related timing-dependent probe schedule was reproduced and fixed; two later full grids and current fast gate passed. No new mismatch was observed here. |
| LK103 nanosecond phase | Fixed in step 51, regression tests remained green through step 56. |
| CLI --version / shipped schema | --version exits 3 (unknown option); prepared 0.1.1 wheel lacks schema assets. Steps 66 and 71. No published API promise of a bundled schema currently. |
| Broad exception catches | 20 confirmed, including deliberate worker/engine failure containment. LK205 marks alteration exceptions as incomplete. Blanket removal would undermine explicit inconclusive verdicts; inspect specific suppressed failures as they arise. |
| Hosted / PyPI / tag | Public PyPI metadata confirms published 0.1.0 at `a716974`; tagged workflow 52481182184 succeeded. Remote stage branch at `1a1ee76`, no workflows for local `f389082`, no v0.1.1 tag. Preserve the published v0.1.0 tag; patch publication remains blocked. |

The user-supplied independent probes, when available, should join the
regression and release verification work. No gate thresholds were lowered.

### 58 — Declared panel training scope (2027-01-01)

- Replayed the original review panel. Both detectors now explain the
  conflicting interpretations. Explicit declarations reach the API, TOML,
  report scope and reproducible timestamp evidence. A missing identifier
  in a compared row makes independent training inconclusive.
- Targeted verification: 139 tests passed and all 12 panel benchmark
  observations matched, including chronological pooled and staggered
  independent controls. Strict documentation built successfully.
- Gate output is saved in `local-results/step58/final-gate.log`.
- Archive replay additionally verified timestamp-only dependence on the
  observed series end and a single active look-ahead at row 197 of 200.
  Retain those witnesses for LK101 coverage and scope review in steps 63–64.

### 59 — Observation-step gap regressions (2027-01-01)

- Four cases added. Fast and full benchmark minima are now 84 and 3024.
- Targeted benchmark: all four leaks incorrectly CLEAR, all four controls
  CLEAR, both backends deterministic. Per-detector recall 0.000.
- Geometry and harness tests: 35 passed. Pooled measured-depth regression:
  two expected failures. Lint and strict types passed. Evidence is in
  `local-results/step59/`. Full gate deferred to the green implementation.

### 60 — Observation-step comparisons (2027-01-01)

- Applied ADR-039 to single-series, independent and pooled gaps. The report
  retains elapsed-time evidence and records signed observation distances.
- Replayed the independent business-day probe and tested the interleaved
  pooled violation, the incomplete-depth boundary control, the repeated
  daylight-saving hour and native nanosecond witnesses.
- The four new cases passed all 288 targeted full-grid observations. An early
  gate exposed two legacy precision fixtures that depended on the earlier
  message or cadence rule. The final gate after correction is stored in
  `local-results/step60/final-gate.log`.

```text
1154 passed in 144.77s
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.212
observations=84 minimum=84
GATE PASSED: lint, types, tests, benchmark
```

### 61 — Origin-row label availability

- Five recipes with paired single-label witnesses, including a label returned
  alongside its aliased feature. Geometry and harness tests: 35 passed.
- Filtered benchmark: six expected LEAK findings returned CLEAR, four
  expected CLEAR controls returned CLEAR; parity and determinism 1.000,
  recall 0.000. Evidence is in `local-results/step61/benchmark.log`.
- Lint and strict typing passed. Full gate deferred to the green step.

### 62 — Target-availability witnesses (2027-01-02)

- LK101 changes one label at a time, tests feature outputs before its
  publication boundary, and repeats the triggering trial. Reports expose
  sampled-label coverage independently of the future-row cutoff coverage.
- Verified reordered outputs, ambiguous derived target names, both row
  semantics, horizon equality, deterministic JSON and LK202 gap handling.
- All ten target benchmark observations matched; 142 focused tests passed.
  Full gate log, timing output and independent archive replay are in
  `local-results/step62/`.

```text
1187 passed in 310.03s
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=10.758
observations=94 minimum=94
GATE PASSED: lint, types, tests, benchmark
```

## Glossary

| Term | Meaning in Chrona |
|---|---|
| **Label availability boundary** | First observation at which a given label can contribute to a feature at prediction time. Equality permits use. |
| **Label passthrough** | The declared target returned unchanged under its original name alongside feature outputs. |
| **Depth endpoint** | Timestamp reached by advancing the last training observation on its own entity by the measured look-ahead depth. The pooled horizon begins at the latest such endpoint. |
| **Observation-step distance** | Number of distinct observed timestamps strictly after the training boundary and through the test boundary on the applicable series. Equal timestamps are zero steps apart. |
| **Panel training scope** | Which rows a model can train on across entities. Global uses the entire training partition. Entity uses each test entity’s own training history. |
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
| **Performance cap** | Dedicated uninstrumented 20k × 50 LK101 audit, all 15 planned trials completed in less than 30 s per backend. |
| **Integration check** | A public audit proving the actual LK101 measurement changes LK202’s required gap and finding. |
| **Micro-step** | One small committed change with tests, a note, and a progress row. |
| **Vacuous CLEAR** | A CLEAR verdict reached without comparing any relevant rows. |
| **Dependency order** | Run a selected measurement producer before a selected detector that consumes it. |
| **Depth incomplete** | A larger look-ahead depth remains possible; a gap satisfying the known lower bound cannot be certified. |
| **Regime** | One combination of forecast horizon, sampling frequency and panel size, with its backend and seed recorded per observation. |
| **Fit-order reference** | Output of a cloned pipeline refitted on train-only or train+test rows, compared with the supplied fitted pipeline. |
| **Prefix attribution** | First pipeline stage where the actual fitted prefix output differs from the train-only reference; full-pipeline comparison determines LK102 verdict. |
| **Publication time** | Observation timestamp plus declared availability lag; it must be no later than the prediction origin for a usable feature. |
| **Unpublished window** | Open lower bound at the latest publishable source timestamp, through the sampled row timestamp inclusive. Alter only declared source-column values in this interval. |
| **Effective alteration** | At least one in-window value changes while native dtype and all outside-window values and scalar representations are preserved. |
| **Entity holdout** | Test entity IDs are absent from the training partition, as required by the unseen-entity prediction goal. |
| **Shared entity ID** | An exact typed scalar identifier observed in both split partitions; LK203 retains first-occurrence row positions for reproducible evidence. |
| **Exact entity membership** | Comparison of losslessly normalized typed scalar IDs in the selected split rows, independent of category codes and row index labels. |
| **Exact cross-split duplicate** | Identical values in every input column at two distinct row positions, one selected for training and one for testing. |
| **Exact row key** | Complete tuple of losslessly encoded typed cells, compared after a stable row hash identifies a candidate pair. |
| **Canonical duplicate witness** | Original train/test positions with identical complete typed row keys; the stored hash identifies the verified row. |
| **Cross-entity dependency** | A feature for one entity changes when another entity's input values change; temporal or holdout constraints determine whether that dependency is leakage. |
| **Directed entity pair** | A source entity whose values are perturbed and a different affected entity whose eligible feature outputs are compared. |
| **Cross-entity coverage** | LK205 counts of possible, eligible and sampled directed pairs, plus sampled source entities and completed windows. |
| **Source-group window** | One LK205 source entity and cutoff sharing a perturbation rerun across every eligible affected target. |
| **TOML config** | `audit.toml` for `chrona run`, mirroring `audit()` keys with config-relative data paths and import-string callables. |
| **Import string** | `module:attribute` reference resolving a callable, fitted transformer, or pipeline factory from trusted local Python. |
| **Strict mode** | CLI mode returning exit 2 for any non-CLEAR report or `depth_measured=false`; LEAK still exits 1. |
| **report-v1 schema** | Published Draft 2020-12 JSON Schema in `docs/schema/report-v1.json`; benchmark reports are validated against it. |
| **Summary line** | Text report line with verdict counts in rank order, added above grouped findings. |
| **Documentation build** | Strict MkDocs Material rendering of the public reference, detector pages, learning notes and downloadable schema. |
| **Causal gap fill** | Bounded forward fill using the most recent available observation; the river example compares it with bidirectional linear interpolation. |
| **Benchmark provenance** | Audited Git commit, initial worktree cleanliness and environment versions recorded before a full benchmark run. |
| **Trusted publishing** | Short-lived OIDC credentials scoped to a registered release workflow and environment. |
| **Clean wheel check** | Install the distribution with one backend extra into a fresh environment and verify audit and CLI behavior. |
| **Hosted validation** | GitHub Actions checks tied to the exact integrated revision, including tests, independent backend installations and nightly benchmarks. |
| **ANSI escapes** | Terminal formatting sequences that can interrupt raw captured text without changing the visible CLI option names. |
| **UV_PYTHON** | Explicit uv interpreter selection, overriding the repository's local `.python-version` pin in workflow jobs. |
| **Pending trusted publisher** | Account-scoped registration that creates a new index project on the first successful authorized upload. |
| **Held-out forecast origin** | Timestamp of the last observation in a history window assigned to the notebook test partition. |
| **Elapsed-time worker wait** | Isolated loky future wait bounded by elapsed time, unaffected by calendar clock correction. |
| **Completed-bin availability** | Earliest declared use of a left-labelled ten-minute aggregate at its bin end, under an immediate-receipt assumption; actual delivery may be later. |
| **Native comparison fast path** | Restricted direct numeric/temporal array comparison that preserves the existing scalar semantics and falls back for other types or precision. |
| **Native temporal point** | Exact nanosecond ordering value for a datetime or duration, used consistently in cutoff selection and perturbation witnesses. |
| **Nanosecond gap** | Signed integer difference between native time points, encoded with `ns` units in precise LK202 evidence. |
| **Timestamp phase** | Fractional position of an observation within a time unit, preserved when applying an elapsed publication delay to its native key. |
| **Release candidate** | A specific audited revision and built wheel whose validation evidence is recorded before publication. |
| **Patch release** | A version increment that packages the verified corrections to the existing v0.1 behavior. |
| **Conditional look-ahead** | A future dependency active only on some input rows or conditions; a finite cutoff schedule may miss its affected rows. |
| **Active origin** | A prediction row where a conditional feature uses a particular dependency, which may occur outside sampled cutoff boundaries. |
| **Usable cutoff boundary** | A distinct timestamp with at least one later timestamp in its entity; coverage counts compare planned and tested usable boundaries. |
| **Split scope** | The declared training arrangement that determines whether train/test timestamps must be ordered globally or within each independently fitted entity. |
