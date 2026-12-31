# Chrona v0.1 — Implementation Plan

Status: **Stage 0 complete** (gate green)
Source spec: *Chrona: Agent build playbook* (Dec 10, 2026)
Decisions locked: playbook as source of truth · local git repository · all eight v0.1 detectors

---

## 1. What Chrona is

Chrona is an MIT-licensed Python library that **proves** whether a time-series
machine-learning evaluation is honest. It audits feature code and data splits for
leakage and never guesses.
 
Every verdict is one of:

| Verdict | Meaning |
|---|---|
| `LEAK` | Proven by a reproducible perturbation or comparison, evidence stored |
| `CLEAR` | The check ran fully and found nothing |
| `UNDETERMINED` | The check could not run; a `Reason` code is mandatory |
| `OUT_OF_SCOPE` | The input is outside the claimed area; a `Reason` is mandatory |

Claimed area for v0.1: supervised prediction on time-indexed tabular data, pandas
and polars. Target at `t+h` predicted from information available at `t`. Chrona
never trains the user's model.

### Relationship to `tsauditor`

`tsauditor` is the inspiration, not the spec. It reports data-quality *issues*
with severity levels using statistical heuristics. Chrona reports *verdicts*
backed by deterministic proofs and treats "cannot decide" as a first-class
outcome. What we reuse: src-layout packaging, one public entry point, structured
report objects with JSON/text renderers, issue-code taxonomy, docs/examples/CI
hygiene. What we do not reuse: heuristic thresholds as verdicts, a
pandas-coupled core, severity semantics.

---

## 2. Constitution (non-negotiable)

These rules live in `AGENTS.md` and are enforced by tests and the gate.

1. **Verdict semantics.** `LEAK` only with reproducible evidence. `CLEAR` only
   when the check ran fully. Everything else is `UNDETERMINED` or
   `OUT_OF_SCOPE` with a reason. No default `CLEAR`.
2. **Proof over statistics.** In v0.1 no statistical threshold decides `LEAK`.
3. **Purity.** Detectors read `AuditContext` and return `Finding`. They never
   mutate user data, write files, or train user models.
4. **Backend isolation.** Only `src/chrona/backends/` may import pandas, polars,
   numpy, or torch. Enforced by an import-linter test in CI.
5. **Determinism.** Same input + seed ⇒ byte-identical JSON. No timestamps, no
   dict-order dependence, no unseeded randomness.
6. **Isolation.** User callables run in a `joblib`/`loky` worker with a time
   budget. Crash, timeout, or non-determinism ⇒ `UNDETERMINED`, never `CLEAR`.
   Note: this is fault isolation, not a security sandbox.
7. **Benchmark first.** For each detector: write the leak recipe and the honest
   control, watch the leak case fail, then implement.
8. **One detector per commit.** Detector + recipes + torture fixtures + docs
   page, or it does not merge.
9. **Gate integrity.** Thresholds live in the protected `benchmarks/gate.toml`.
   Never lower a threshold to make a stage pass.
10. **Conservative ambiguity.** When unsure, choose more `UNDETERMINED` and fewer
    `LEAK`; record the choice in `docs/decisions.md`.

---

## 3. Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  Public API:  chrona.audit(df, target=..., time=..., ...)     │
│  CLI:         chrona run audit.toml [--format text|json]      │
└───────────────────────────┬──────────────────────────────────┘
                            ▼
┌──────────────────────────────────────────────────────────────┐
│ engine.run()                                                 │
│  1. ContractGate   validate inputs → OUT_OF_SCOPE findings   │
│  2. ContextBuilder AuditContext + EvidenceStore + Split       │
│  3. Scheduler      detector DAG, deterministic order, budget  │
│  4. Evaluator      each detector → Finding (never raises)     │
│  5. ReportBuilder  sort, overall, canonical JSON, exit code   │
└───────┬───────────────────────────────────┬──────────────────┘
        ▼                                   ▼
┌────────────────────┐            ┌─────────────────────────────┐
│ Detectors (pure)   │            │ Support subsystems          │
│ LK101  LK102  LK103│            │ backends/  Frame, Array      │
│ LK201  LK202  LK203│            │ perturb/   alter, compare,   │
│ LK204  LK205       │            │            cutoffs, depth,   │
│                    │            │            runner           │
└─────────┬──────────┘            │ benchmarks/ recipes + gate   │
          │ EvidenceStore          └─────────────────────────────┘
          ▼
   AuditReport → to_text() / to_json() / exit_code()
```

### Fixed contracts

See `docs/contracts.md` for the full definitions. Summary:

- `Verdict(str, Enum)` with `LEAK`, `CLEAR`, `UNDETERMINED`, `OUT_OF_SCOPE`.
- `Reason(str, Enum)` with one code per failure mode.
- Frozen pydantic v2 models: `Evidence`, `Finding`, `AuditReport`.
- Frozen dataclass `AuditContext`; `Detector` runtime-checkable protocol.
- `Frame` protocol implemented over Narwhals; array adapter for NumPy.
- `prove_no_lookahead(...) -> PerturbResult`.

### Detector applicability matrix

| Detector | Needs | LEAK-capable | If input missing |
|---|---|---|---|
| LK101 | `transform_fn`, `time`, `entity?` | yes | `UNDETERMINED(no_transform_fn)` |
| LK102 | `pipeline` (sklearn-style) | yes | `UNDETERMINED(no_pipeline)` / `OUT_OF_SCOPE(backend_unsupported)` |
| LK103 | `availability_lags`, `row_semantics`, `transform_fn` | yes | `UNDETERMINED(lag_unresolvable)` |
| LK201 | `split`, `time` | yes | `UNDETERMINED(split_not_given)` |
| LK202 | `split`, `time` (+ LK101 depth) | yes | `UNDETERMINED(split_not_given)` |
| LK203 | `split`, `entity`, `goal` | conditional | `future_time` ⇒ informational + CLEAR; `new_entities` + overlap ⇒ LEAK |
| LK204 | `split` | yes | `UNDETERMINED(split_not_given)` |
| LK205 | `split`, `entity`, `time`, `transform_fn` | yes | `<2 entities` ⇒ `UNDETERMINED` |

---

## 4. Repository layout

```
chrona/
├── AGENTS.md                    # constitution + working rules
├── pyproject.toml               # hatchling, uv, ruff, mypy, pytest
├── Makefile                     # setup lint test bench gate bench-report
├── src/chrona/
│   ├── __init__.py  api.py  cli.py  engine.py  context.py  report.py
│   ├── backends/                # only place pandas/polars/numpy are imported
│   ├── perturb/                 # alteration, comparison, cutoffs, depth, runner
│   └── detectors/               # one module per detector + registry
├── benchmarks/
│   ├── recipes/                 # Case builders (leak + control)
│   ├── fixtures/                # torture cases and golden reports
│   ├── gate.toml                # protected thresholds
│   └── run.py
├── tests/                       # unit, property, parity, contract, integration
├── docs/                        # plan, contracts, decisions, detectors, schema
├── examples/
└── .github/workflows/
```

Commands that must exist and pass: `make setup`, `make lint`, `make test`,
`make bench`, `make gate`, `make bench-report`.

---

## 5. Stage gates

| Stage | Theme | Exit gate |
|---|---|---|
| **0** | Foundation: packaging, contracts, backends, runner, benchmark scaffold, CI | `make gate` green on py3.11 + py3.13; fake LK000 end to end on both backends; parity tests; coverage ≥ 90%; spike decision |
| **1** | Proof core: perturbation engine + LK101, LK201, LK202 | 0 false alarms; ≥ 95% recall; exact depth `k`; ≤ 5% UNDETERMINED; 100% parity; byte-identical JSON; 20k × 50 < 30 s |
| **2** | Declared-context detectors: LK102, LK103, LK203, LK204, LK205 | 0 false alarms **first**, then ≥ 95% recall; LK102 three-way separation; ≤ 5% UNDETERMINED; parity; determinism |
| **3** | Release: CLI, report polish + JSON schema, docs site, examples, packaging | Gate 2 still holds; clean-install (pandas-only / polars-only) quickstart on Linux/macOS/Windows; schema validates; exit codes tested; human stranger test |

Estimates from the playbook: Stage 0 ~1 week, Stage 1 ~2 weeks, Stage 2 ~1 week,
Stage 3 ~1 week. With review cycles, expect ~1.5–2×. The gates define the
schedule, not the calendar.

---

## 6. Stage 0 — Foundation

Goal: a repository where a fake detector runs end to end, on both pandas and
polars, through the benchmark and the gate, in CI. No real detection yet.

Build order:

1. **Repo and packaging.** `uv` project, `src/` layout, hatchling, `py.typed`,
   MIT licence, extras, dev dependency group.
2. **Tooling.** `Makefile` with `setup lint test bench gate`; ruff; `mypy
   --strict`; pytest + coverage; pre-commit.
3. **Core types.** Implement `docs/contracts.md` exactly. Canonical JSON, text,
   exit code. Detector registry.
4. **Backend layer.** `Frame` over Narwhals for pandas and polars (lazy frames
   collected once) and a NumPy array adapter. Hypothesis parity tests.
5. **Contract gate.** `engine.py` validates arguments and returns
   `OUT_OF_SCOPE` before any detector runs.
6. **Isolation runner.** `perturb/runner.py` runs a callable on a copy in a
   joblib worker with a timeout and a determinism pre-check.
7. **Benchmark scaffold.** `Case`, `REGIMES`, `run.py`, gate report, fake LK000.
8. **CI.** `ci.yml` (Linux, 3.11 + 3.13, lint, test, fast bench) and
   `nightly.yml` (macOS, Windows, full benchmark).
9. **Spike.** `docs/spikes/array-api.md` evaluating `array-api-compat`.

Gate 0 (all must hold):

- `make gate` is green locally.
- The fake detector runs end to end on both backends and appears in the report.
- Backend parity tests pass; coverage on `src/chrona` is at least 90%.
- `docs/spikes/array-api.md` exists with a decision.

---

## 7. Stage 1 — Proof core

Detectors: **LK101** (look-ahead in feature code), **LK201** (split order),
**LK202** (gap/embargo). Recipes pairs 1, 2, 3, 7, 8.

### LK101 algorithm

1. Run `transform_fn` twice on the original; differing outputs ⇒
   `UNDETERMINED(nondeterministic_code)`.
2. Per-entity cutoffs at quantiles 0.3, 0.5, 0.8 of that entity's **own** sorted
   time axis; global cutoffs for non-panel data. Never cut by global row
   position. ADR-037 adds bounded final-origin, unusual-observation and
   seeded gap cutoffs for LK101, with explicit coverage counts.
3. For each planned cutoff and alteration mode: copy the frame, alter
   all non-key columns for rows strictly after the cutoff, and run
   `transform_fn` in the isolation runner.
4. Align output rows by `(entity, time)`; unalignable ⇒
   `UNDETERMINED(rows_not_alignable)`.
5. Compare rows at or before the cutoff: exact for ints and strings, tolerance
   for floats, missing equals missing. Any difference ⇒ `LEAK`, with the first
   affected timestamp, entity, column, cutoff, and mode as evidence.
6. Measure look-ahead depth `k` by binary search; store the max `k` for LK202.
7. No difference across the completed plan ⇒ `CLEAR` within the reported
   finite perturbation coverage.

Design decisions:

- **Output alignment.** `transform_fn` output must preserve row count and row
  order (or carry key columns). A row-count change ⇒ `rows_not_alignable`.
- **Depth under budget.** Depth is measured only after a confirmed leak, with an
  adaptive cap. If the budget runs out, report `depth_lower_bound` and
  `sampled=true` in evidence instead of claiming an exact `k`.
- **`flip` semantics per dtype** are documented in `docs/detectors/lk101.md`.

Property tests: a lag never LEAKs; a lead by `k` always LEAKs with depth exactly
`k`; verdicts are invariant to row shuffling and to pandas/polars.

### LK201 temporal order

Every test timestamp must be later than the latest train timestamp in its scope.
Evidence is the offending pair. Missing time column ⇒ `UNDETERMINED`; ties that
cannot be ordered ⇒ `UNDETERMINED(ties_unorderable)`.

### LK202 gap

Required gap = `horizon + depth_k` from the evidence store (0 if LK101 did not
run, with the report stating so). Measured gap = smallest distance between the
last train time and the first test time per entity. If measured < required ⇒
`LEAK` with both numbers as evidence.

---

## 8. Stage 2 — Declared-context detectors

Order: **LK102 first** (most delicate), then LK103, LK203, LK204, LK205.
Recipes pairs 4, 5, 6, 9, 10, 11, 12.

| Detector | Method | Critical rule |
|---|---|---|
| LK102 | clone the unfitted pipeline into A (train-only) and B (train+test); compare `out_user` with both | `out_A == out_B` ⇒ CLEAR; `out_user == out_A` ⇒ CLEAR; `== out_B` ⇒ LEAK; neither ⇒ `UNDETERMINED(fit_subset_unknown)`. Never LEAK by comparing A vs B. Report the first differing step. |
| LK103 | alter values inside the unpublished window (`Δ` for origin rows, `Δ+h` for target rows) and rerun; compare the feature at each origin | unparsable lag or non-datetime axis ⇒ `UNDETERMINED(lag_unresolvable)` |
| LK203 | shared entity IDs across the split | `new_entities` ⇒ LEAK with count and up to 10 IDs; `future_time` ⇒ informational + CLEAR |
| LK204 | exact full-row hashes across the split | unhashable ⇒ UNDETERMINED; near-duplicates are explicitly v0.3 |
| LK205 | time-cutoff cross-entity perturbation; holdout mode under `new_entities` | deterministic pair sampling from the seed, capped by budget; finding states when sampling was used, so a CLEAR means "no leak in the sampled pairs" |

Torture fixtures: stateless transformer (must be CLEAR), seeded vs unseeded
random-state fit, imputer → scaler where only the scaler leaks, unsorted entity
timestamps, single entity (LK205 ⇒ UNDETERMINED), duplicate timestamps, one-row
test set, NaN propagation, categoricals, Python-level randomness ⇒ UNDETERMINED.

---

## 9. Stage 3 — Release

1. **CLI.** `chrona run audit.toml` (Typer + `tomllib`). Flags `--format
   text|json`, `--strict`, `--seed`, `--budget`. Exit codes: 0 clean, 1 any
   LEAK, 2 UNDETERMINED in strict mode, 3 usage error.
2. **Report polish.** Grouped text output, one-line evidence, summary and scope
   lines. Publish `docs/schema/report-v1.json`; validate every benchmark report.
3. **Docs site.** MkDocs Material: quickstart, concepts, one page per detector,
   API and CLI reference, scope and limits, benchmark results, FAQ.
4. **Examples.** Quickstart notebook, panel demo, river case study (synthetic
   stand-in if the data is private).
5. **Benchmark publication.** `make bench-report` writes `docs/benchmark.md`
   including the commit hash.
6. **Packaging.** Version 0.1.0, CHANGELOG, README, SECURITY, CONTRIBUTING,
   issue templates. Trusted publishing: build → TestPyPI → clean-venv
   quickstart → PyPI only on a version tag. The agent stops before PyPI.
7. **Clean-environment check.** CI installs the built wheel into a fresh venv
   with only pandas, then only polars, and runs the quickstart in each.

---

## 10. Per-detector workflow

```
1. ADR (if a new ambiguity)            → docs/decisions.md
2. Write leak recipe + honest control  → benchmarks/recipes/<code>.py
3. Run bench: leak must FAIL, control PASS (detector absent ⇒ UNDETERMINED)
4. Write property + torture tests      (red)
5. Implement detector + helpers        (green)
6. Emit evidence; verify canonical JSON
7. Write docs/detectors/<code>.md: proof, UNDETERMINED table, worked example, limits
8. make gate → paste real output → review diff
9. Commit: feat(detectors): add LK1xx <name>
```

Definition of Done per detector: leak recipe red before implementation;
control green; property tests; torture fixtures; docs page; evidence fields; no
forbidden imports; parity on both backends; gate numbers pasted; a single
detector commit.

---

## 11. Engineering standards

**Code.** Python 3.11 floor; `from __future__ import annotations`; `Final`;
typed public API; no `Any` in public signatures. ruff (`E,F,I,UP,B,SIM,PL,RUF`),
`mypy --strict` on `src/`. Docstrings on every public symbol. Detectors never
raise; the engine maps exceptions to reasons. No `print`; use `logging`. No
thresholds in detector code — tolerances and budgets live in one config module.

**Git.** Branch per stage, conventional commits, PR template, CODEOWNERS, no
force-push to `main`, signed tags. `docs/decisions.md` is the cross-session
memory. (The current scaffold is intentionally git-free; `git init` is
recommended before Stage 1 so the commit discipline can be enforced.)

**Testing.** Unit + property (hypothesis) + backend parity + contract + golden
JSON + integration. No network, no sleeps, no wall-clock assertions. Coverage
≥ 90% overall, ≥ 95% on `perturb/` and report canonicalization.

**CI.** PR: lint, mypy, tests, fast benchmark subset, schema validation,
import-linter, wheel build. Nightly: macOS/Windows, full regime grid,
clean-install pandas-only/polars-only. Determinism job: run twice, compare
bytes.

**Security.** `joblib` provides fault isolation, not a security sandbox — this is
documented. Evidence may contain data values; `--no-data-in-evidence` uses
hashes and locators only. Dependabot, `pip-audit`, `SECURITY.md`, trusted
publishing, no long-lived PyPI tokens.

**Performance.** Cache the baseline output; run trials in workers; cap
cutoffs × modes × depth by `time_budget_s`; record `sampled` / `truncated` in
evidence. Published budget: 20k × 50 audited in under 30 s with a fast
`transform_fn`.

---

## 12. Benchmark and gate

- `Case(id, detector, kind, expected, build(seed, backend))`; regimes
  `horizon=[1,7,24] × freq=[h,D] × panel=[single,ten] × backend=[pandas,polars]`.
- The gate report computes false alarms on controls, recall on leaks,
  UNDETERMINED rate, backend parity, determinism (run twice, compare bytes),
  wall time, and depth accuracy.
- `benchmarks/gate.toml` is protected and schema-validated. CI fails if
  thresholds change without an ADR.
- Golden reports in `benchmarks/fixtures/golden/` catch accidental drift.
- Adversarial control suite: honest pipelines that look leaky (expanding stats,
  target encoding fit on train, legitimate panel gaps). This earns the
  zero-false-alarm claim.

Gate thresholds (v0.1): 0 false alarms on LEAK-capable controls; ≥ 95% recall;
≤ 5% UNDETERMINED in scope; 100% pandas/polars parity; byte-identical JSON;
20k × 50 < 30 s.

---

## 13. Risk register

| Risk | Mitigation |
|---|---|
| Narwhals cannot express an operation (row hashing, per-entity cutoff) | Backend helper behind `backends/`; parity tests; Stage 0 spike |
| "Align by key" is undefined for array outputs | ADR: require row-preserving output; else `rows_not_alignable` |
| Float tolerance hides real leaks or invents false alarms | One comparator with documented defaults; boundary recipes |
| `joblib` is not a security boundary | Document the threat model; resource caps; optional subprocess mode |
| Budget truncation silently weakens a proof | `sampled`/`truncated`/`depth_lower_bound` in evidence and report wording |
| Gate gaming | Protected thresholds, ADR requirement, reviewer writes an unseen recipe |
| Scope creep (HTML, decorators, pytest plugin, torch) | `AGENTS.md` out-of-scope list; a fresh session per stage |
| Cross-session drift | One stage per session; `docs/decisions.md`; restart with `AGENTS.md` + stage prompt |
| LK202 CLEAR when LK101 did not run (depth assumed 0) | `depth_measured=false` in scope; `--strict` may escalate to UNDETERMINED |
| Benchmark overfitting | Holdout recipes authored by the reviewer; publish per-detector numbers |

---

## 14. Out of scope for v0.1

HTML reports, decorators, pytest plugin, LightGBM probe, near-duplicate
matching, notebook linter, NumPy/PyTorch tensor inputs, and model causality
checks. These are v0.2–v0.4.

## 15. Post-v0.1 roadmap

| Version | Scope |
|---|---|
| v0.2 | PyTorch array adapter; LK401 window overlap, LK402 dataset look-ahead, LK403 label channel in inputs; LK102/LK201 generalised to tensors; notebook/AST linter (`chrona scan`) as lint hints only |
| v0.3 | LK301 target-echo probe (LightGBM, time-blocked CV, permutation test) and near-duplicate matching, both `SUSPECT` only; HTML report; `@assert_causal` decorator and pytest plugin |
| v0.4 | LK404 model causality (perturb future inputs, check earlier forward passes); evaluation-honesty checks (naive and seasonal baselines, metric traps) |
