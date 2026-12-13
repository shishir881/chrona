# Development process: micro-steps

Status: active from Stage 1. This file is the map; `PROGRESS.md` is the live
state.

## Why

Stage 0 proved the pipeline, but it was one large change and was hard to follow.
From Stage 1 onward every stage is split into **micro-steps**. A micro-step is
one small, reviewable change with its own tests, its own note, and its own
commit. The agent executes exactly one micro-step per turn and then stops.

The goal is not ceremony. It is that a reader can answer, for any commit:
what changed, why, what proved it, and what comes next.

## The loop

1. Read `PROGRESS.md` → **Resume here** and the current row in the micro-step
   table.
2. Do only that micro-step. Do not start the next one.
3. If the step is bigger than one sitting, split it: update this file and
   `PROGRESS.md` first, then do the first half.
4. Run the smallest relevant tests:
   - unit or integration test for the touched module;
   - `make gate` when the step can be green;
   - for a deliberately red recipe step, run the targeted benchmark and paste
     the failing case. Say clearly that red is expected.
5. Write `docs/learn/NN-title.md` (~250 words) from
   `docs/learn/000-template.md`.
6. Update `PROGRESS.md`: status, table row, log, glossary, and **Resume here**.
7. Commit only the files for this micro-step, using a conventional message.
8. Stop and report. Wait for the user to say **next**.

## Red and green steps

Recipes come before detectors, so each detector starts with a **red** recipe
step: the leak case and its honest control are written and the leak case is
shown *not* to be `LEAK` yet. That red state is committed and reported. The next
step implements the detector and turns the case green.

The Stage branch may be red between steps. `main` stays green. The stage gate is
run before the branch is merged.

## Tests for a step

```bash
# one module
uv run pytest tests/detectors/test_lk201.py -q

# the whole gate (lint, types, tests, fast benchmark)
make gate

# one detector's benchmark cases
uv run python -m benchmarks.run --filter lk201
```

Coverage must remain at or above 90% at every green step. Never lower a gate
threshold to make a step pass (hard rule 10).

## Commit convention

`<type>(<scope>): <summary>`, for example:

- `test(bench): add LK201 split-order recipes (red)`
- `feat(detectors): add LK201 temporal split order`
- `docs(detectors): document LK201 proof and limits`
- `chore(process): adopt micro-step workflow`

One micro-step, one commit. Never mix two detectors in a micro-step.

## Stage 1 map (proof core)

Each row is one turn. The state is the state of the targeted benchmark after the
step; the gate clause says whether `make gate` is expected to pass.

| # | Micro-step | State | Gate | Main files |
|---|---|---|---|---|
| 01 | Adopt micro-step workflow; harness runs only the case's detector | green | pass | `docs/process.md`, `PROGRESS.md`, `docs/learn/*`, `AGENTS.md`, `benchmarks/run.py` |
| 02 | LK201 shuffled-split leak + chronological control | red | expected fail | `benchmarks/recipes/lk201.py` |
| 03 | LK201 detector + unit tests | green | pass | `src/chrona/detectors/lk201_split_order.py`, `tests/detectors/test_lk201.py` |
| 04 | LK201 torture fixtures + docs + benchmark | green | pass | `tests/detectors/test_lk201_torture.py`, `docs/detectors/lk201.md` |
| 05 | LK202 no-gap leak + gap-h control | red | expected fail | `benchmarks/recipes/lk202.py` |
| 06 | LK202 detector + unit tests (depth absent ⇒ +0) | green | pass | `src/chrona/detectors/lk202_gap.py`, `tests/detectors/test_lk202.py` |
| 07 | LK202 torture fixtures + docs + benchmark | green | pass | `tests/detectors/test_lk202_torture.py`, `docs/detectors/lk202.md` |
| 08 | Cutoff selection (per-entity quantiles) | green | pass | `src/chrona/perturb/cutoffs.py`, `tests/unit/test_cutoffs.py` |
| 09 | Output alignment + comparison | green | pass | `src/chrona/perturb/compare.py`, `tests/unit/test_compare.py` |
| 10 | Alteration orchestration (noise/flip/missing) | green | pass | `src/chrona/perturb/alter.py`, `tests/unit/test_alter.py` |
| 11 | Budget-aware depth search | green | pass | `src/chrona/perturb/depth.py`, `tests/unit/test_depth.py` |
| 12 | LK101 recipe pairs 1–3 (shift, centered roll, full-series norm) | red | expected fail | `benchmarks/recipes/lk101.py` |
| 13 | LK101 detector core: determinism, trials, alignment, first diff | green | pass | `src/chrona/detectors/lk101_lookahead.py`, `tests/detectors/test_lk101.py` |
| 14 | LK101 depth measurement + evidence store | green | pass | `src/chrona/detectors/lk101_lookahead.py`, `tests/detectors/test_lk101_depth.py` |
| 15 | LK101 torture fixtures, docs, performance cap | green | pass | `tests/detectors/test_lk101_torture.py`, `docs/detectors/lk101.md` |
| 16 | LK202 × LK101 depth integration; Stage 1 gate | green | pass | `benchmarks/recipes/lk202.py`, `docs/benchmark.md`, `PROGRESS.md` |

## Adding or changing a micro-step

When a step reveals new work, add a row *before* doing it. Keep each row to one
detector or one module. If a step grows past roughly one day, split it. Record
the reason in the current note and, if it changes a contract, in
`docs/decisions.md`.

## What does not change

- Hard rules in `AGENTS.md`, including gate integrity and verdict semantics.
- Detector purity and backend isolation.
- Recipes before detectors: a leak case must be red before the detector exists.
- Every `UNDETERMINED` carries a reason; `CLEAR` only after a full check.
