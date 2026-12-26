# Learning notes

One note per micro-step, named `NN-title.md` (`01`, `02`, ...), with `H1`–`H8`
for Stage 1 hardening. The template is
[`000-template.md`](000-template.md). Each note is about 250 words and answers:
what was the goal, what changed, what did we learn, what is the evidence, and
what comes next.

These notes are for the human reviewer. They are not API docs and not release
notes. Write them plainly: no marketing, no claims without a command and its
result. If a step was red on purpose, say so and show the red case.

A test enforces the section headings and the 200–300 word range, so the notes
stay comparable across stages.


## Stage 1 — proof core

- [Stage 1 learning notes (01–16)](../../PROGRESS.md#stage-1-micro-steps)
- [Stage 1 hardening notes (H1–H8)](../../PROGRESS.md#stage-1-hardening-micro-steps)

## Stage 2 — declared-context detectors

### LK102 — fit order

- [17 — Red scaler recipes](17-lk102-red-recipes.md)
- [18 — Isolated three-way fit comparison](18-lk102-detector.md)
- [19 — Imputer recipes, step attribution, torture tests and docs](19-lk102-torture-docs.md)

### LK103 — publication lag

- [20 — Origin and target publication-lag red recipes](20-lk103-red-recipes.md)
- [21 — Unpublished-window perturbation proof](21-lk103-detector.md)
- [22 — Publication-lag torture tests and documentation](22-lk103-torture-docs.md)

### LK101 — follow-up correction

- [23 — Schema-preserving look-ahead](23-lk101-schema-preservation.md)

### LK203 — entity overlap

- [24 — Entity-overlap red recipes](24-lk203-red-recipes.md)
- [25 — Exact entity membership](25-lk203-detector.md)
- [26 — Entity-overlap torture tests and documentation](26-lk203-torture-docs.md)

### LK204 — exact duplicates

- [27 — Exact-duplicate red recipes](27-lk204-red-recipes.md)
- [28 — Exact full-row duplicate proof](28-lk204-detector.md)
- [29 — Exact-duplicate torture tests and documentation](29-lk204-torture-docs.md)

### LK205 — cross-entity look-ahead

- [30 — Cross-entity and holdout red recipes](30-lk205-red-recipes.md)
- [31 — Cross-entity perturbation proofs](31-lk205-detector.md)
- [32 — LK205 torture tests and documentation](32-lk205-torture-docs.md)

The [Stage 2 micro-step table](../../PROGRESS.md#stage-2-micro-steps) records
completed commits and notes. [Resume here](../../PROGRESS.md#resume-here)
identifies the next step.

## Stage 3 — release

- [33 — TOML-driven CLI and strict exit codes](33-cli-config.md)
- [34 — Published report schema and text summary](34-report-schema.md)
