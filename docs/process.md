# Development process: micro-steps

Status: active from Stage 1. This file defines the **rules** of the loop.
`PROGRESS.md` is the single live tracker (steps, status, log, glossary).
`docs/learn/` holds one learning note per completed micro-step. Do not duplicate
the step list or status here.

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
3. If the step is bigger than one sitting, split it: add the new row to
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

## Where things live

| File / directory | Purpose |
|---|---|
| `PROGRESS.md` | The only live tracker: current step, full step table, phase grouping, log, glossary, **Resume here**. |
| `docs/learn/NN-title.md` | The ~250-word learning note for one completed micro-step. |
| `docs/process.md` (this file) | The rules: loop, red/green policy, tests, commit convention. No status and no step list. |
| `docs/decisions.md` | Durable technical decisions that outlive a step. |
| `AGENTS.md` | Hard rules plus the current micro-step pointer. |

When a step is done, update `PROGRESS.md` and add the note. Do not copy the step
table into `docs/process.md` or repeat the same status in all three places.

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
