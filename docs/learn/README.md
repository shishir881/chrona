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

- [01 — stage 1 readiness](01-stage-1-readiness.md)
- [02 — lk201 red recipes](02-lk201-red-recipes.md)
- [03 — lk201 detector](03-lk201-detector.md)
- [04 — lk201 torture docs](04-lk201-torture-docs.md)
- [05 — lk202 red recipes](05-lk202-red-recipes.md)
- [06 — lk202 detector](06-lk202-detector.md)
- [07 — lk202 torture docs](07-lk202-torture-docs.md)
- [08 — cutoff selection](08-cutoff-selection.md)
- [09 — comparison](09-comparison.md)
- [10 — alteration](10-alteration.md)
- [11 — depth search](11-depth-search.md)
- [12 — lk101 recipes](12-lk101-recipes.md)
- [13 — lk101 detector](13-lk101-detector.md)
- [14 — lk101 depth](14-lk101-depth.md)
- [15 — lk101 torture docs](15-lk101-torture-docs.md)
- [16 — stage 1 gate](16-stage-1-gate.md)

### Hardening

- [H1 — stage 1 regressions](H1-stage-1-regressions.md)
- [H2 — dependency order](H2-dependency-order.md)
- [H3 — key validation](H3-key-validation.md)
- [H4 — panel depth](H4-panel-depth.md)
- [H5 — repeat proof](H5-repeat-proof.md)
- [H6 — retire fake](H6-retire-fake.md)
- [H7 — full grid](H7-full-grid.md)
- [H8 — stage1 gate v2](H8-stage1-gate-v2.md)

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

The repository root's `PROGRESS.md` records completed commits and the next step.

## Stage 3 — release

- [33 — TOML-driven CLI and strict exit codes](33-cli-config.md)
- [34 — Published report schema and text summary](34-report-schema.md)
- [35 — MkDocs Material documentation site](35-docs-site.md)
- [36 — Executable examples and river case study](36-examples.md)
- [37 — Full benchmark publication](37-benchmark-publication.md)
- [38 — Release packaging and trusted publishing](38-release-packaging.md)
- [39 — Clean wheel checks](39-clean-wheel-checks.md)
- [40 — Hosted release validation](40-hosted-release-validation.md)
- [41 — CI test regressions](41-ci-test-regressions.md)
- [42 — CI Python matrix](42-ci-python-matrix.md)
- [43 — Hosted release preflight](43-hosted-release-preflight.md)
- [45 — Real station validation](45-real-station-validation.md)
- [46 — Worker timeouts and integrated river validation](46-integrated-river-validation.md)
- [47 — Real station panels and observation availability](47-real-station-panel.md)
- [48 — Full-series audit performance](48-full-series-performance.md)
- [49 — Exact native time keys](49-native-time-precision.md)
- [50 — Exact split ordering and gaps](50-native-split-precision.md)
- [51 — Exact publication windows](51-native-publication-windows.md)
- [52 — Release candidate validation](52-release-candidate-validation.md)
- [53 — Patch release preparation](53-patch-release-preparation.md)
- [54 — External review verification](54-external-review-verification.md)
- [55 — Conditional LK101 red recipes](55-lk101-conditional-red-recipes.md)
- [56 — LK101 cutoff coverage](56-lk101-cutoff-coverage.md)
- [57 — Panel scope red recipes and expanded review](57-panel-scope-red-and-review.md)
- [58 — Training scope for panel splits](58-panel-split-scope.md)
- [59 — Observation-step boundary regressions](59-observation-gap-red.md)
- [60 — Measure the embargo in observations](60-observation-step-gaps.md)
- [61 — When a label becomes usable](61-target-availability-red.md)
- [62 — Prove that a feature used an unavailable label](62-target-availability.md)
