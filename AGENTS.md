# Chrona: project brief for the coding agent

## What Chrona is

Chrona is an open-source Python library (MIT) that **proves** whether a
time-series ML evaluation is honest. It audits user code and data splits for
leakage.

Core promise: **Chrona is never wrong silently.** Every verdict is one of
`LEAK`, `CLEAR`, `UNDETERMINED`, or `OUT_OF_SCOPE` (input outside the claimed
scope, refused with a reason). It never guesses.

## Claimed area (v0.1)

Leakage in supervised prediction on time-indexed tabular data, pandas and
polars. Target at time `t+h` predicted from information available at time `t`.
NumPy/PyTorch tensors arrive in v0.2. Chrona never trains the user's model.

## Core technique: perturbation proof

To test whether feature code looks at the future, re-run the user's code on
copies of the data where rows after a cutoff are altered, then compare rows at
or before the cutoff. Any change is deterministic proof of look-ahead. No
statistical thresholds decide `LEAK` in v0.1.

## Detectors in v0.1

| Code | Name |
|---|---|
| LK101 | look-ahead in feature code |
| LK102 | fit order (stateful transformers) |
| LK103 | publication lag |
| LK201 | temporal order of split |
| LK202 | gap/embargo (horizon + measured depth) |
| LK203 | entity overlap |
| LK204 | exact duplicates across split |
| LK205 | cross-entity look-ahead |

See `docs/detectors/*.md` for the exact method and when each returns
`UNDETERMINED`.

## Hard rules (never break)

1. **Verdict semantics.** `LEAK` only with a reproducible proof stored in
   evidence. `CLEAR` only when the check ran fully and found nothing. Anything
   else is `UNDETERMINED` (with a reason code) or `OUT_OF_SCOPE`.
2. **LK102** compares the user's **actually fitted** pipeline output against two
   references (train-only refit, all-data refit). Match train-only = `CLEAR`,
   match all-data = `LEAK`, match neither = `UNDETERMINED`. References identical
   = `CLEAR`. Never flag by comparing the two references to each other.
3. **LK103** needs `row_semantics`. Required lag = declared lag for `origin`
   rows, declared lag + horizon for `target` rows.
4. **LK202** required gap = horizon + look-ahead depth measured by LK101.
5. **LK203** and **LK205** holdout mode only apply when `goal ==
   "new_entities"`.
6. **Detectors are pure.** They read `AuditContext` and return `Finding`. They
   never mutate user data, write files, or train user models. They never import
   pandas, polars, or torch directly; only through `src/chrona/backends/`.
7. **User code runs in isolation** (joblib worker, time budget). Crash, timeout,
   or non-determinism ⇒ `UNDETERMINED`, never `CLEAR`.
8. **Determinism.** Same input + same seed ⇒ byte-identical JSON report.
9. **Benchmark first.** Write the leak recipe and honest control, see the leak
   test fail, then implement. A detector without recipes, torture fixtures, and
   a docs page does not merge.
10. **Never change a release-gate threshold** to make a stage pass.

## Tech stack

Python 3.11–3.13; Narwhals (pandas + polars adapter); NumPy; scikit-learn
(cloning and estimator protocol only); pydantic v2 (report models); joblib
(isolated workers); Typer (CLI) + `tomllib` (config); pytest + hypothesis +
pytest-cov; ruff + `mypy --strict` on `src/`; hatchling + uv; MkDocs Material;
GitHub Actions.

Optional extras (not in v0.1 core): `torch` (v0.2), `probe` = lightgbm + scipy
(v0.3), `lint` = nbformat (v0.2).

**Dependency rule:** the package must import and run with only pandas **or**
only polars installed.

## Repo layout

```
src/chrona/{api.py, cli.py, context.py, engine.py, report.py,
            backends/{frames.py, arrays.py},
            perturb/{alter.py, compare.py, cutoffs.py, depth.py, runner.py},
            detectors/lk*.py}
benchmarks/{recipes, fixtures, run.py, gate.toml}
tests/ docs/ examples/ .github/workflows/
```

## Commands (must exist and pass)

`make setup | make lint | make test | make bench | make gate`

`make gate` runs lint, mypy, tests, the benchmark, and the gate report.

## Release gates (v0.1 targets)

- 0 false alarms on honest controls (LEAK-capable detectors)
- ≥ 95% recall on in-family leaks
- `UNDETERMINED` ≤ 5% on in-scope inputs
- 100% pandas/polars verdict parity
- Byte-identical JSON for the same seed
- 20k × 50 audited in < 30 s with a fast `transform_fn`

## How to work

- One branch per stage. Conventional commits. One detector per commit (see the
  micro-step exception in ADR-011: a detector may span several red/green
  micro-commits on the stage branch).
- Before coding a stage, restate the plan in 10 lines and list the files you
  will touch.
- After coding, run `make gate`, paste the real output, and **STOP**. Do not
  start the next stage. Do not claim a gate passed without pasting its output.
- If something is ambiguous, pick the most conservative reading (more
  `UNDETERMINED`, fewer `LEAK`), write it in `docs/decisions.md`, and continue.
- Out of scope for v0.1: HTML reports, decorators, pytest plugin, LightGBM
  probe, near-duplicate matching, notebook linter, torch. Do not build them
  early.

## Micro-step protocol (permanent)

Stage work is split into micro-steps. `docs/process.md` defines the rules;
`PROGRESS.md` is the single live tracker (steps, status, log, glossary);
`docs/learn/` holds one note per completed step. In every micro-step:

1. Read `PROGRESS.md` → **Resume here** and do only that micro-step. Do not
   start the next one.
2. Run the smallest relevant tests. Run `make gate` when the step can be green.
   For a deliberately red recipe step, run the targeted benchmark and paste the
   failing case; say clearly that red is expected.
3. Write a ~250-word note in `docs/learn/NN-title.md` using
   `docs/learn/000-template.md`.
4. Update `PROGRESS.md`: status, micro-step table, log, glossary, and **Resume
   here**.
5. Commit only this micro-step's files with a conventional message.
6. **Stop** and report. Do not start the next micro-step until the user says
   **next**.

If a step reveals new work, add it to `PROGRESS.md` before doing it. Never
change a gate threshold, never turn `UNDETERMINED` into `CLEAR`, and never claim
a gate passed without pasting the real output.

## Current micro-step

Stage 1 — proof core. Micro-step **04 of 16** is complete (LK201 torture
fixtures and docs). The next micro-step is **05 — LK202 no-gap leak + gap-h
control (red)**. Do not start it until the user says **next**. `PROGRESS.md` is
authoritative if this line is stale.
