# Decisions log

Long-term memory between sessions. Every non-obvious choice gets an entry:
context, decision, consequences.

---

## ADR-001 — Additive `Reason` codes (Stage 0)

**Context.** The playbook's `Reason` enum has no code for a missing split, a
missing `transform_fn`, a missing pipeline, or an invalid argument. Without
them, the contract gate and detectors would have to mislabel these cases (for
example as `no_time_column`) or return `CLEAR`, both of which break the
"never wrong silently" promise.

**Decision.** Add `SPLIT_NOT_GIVEN`, `NO_TRANSFORM_FN`, `NO_PIPELINE`,
`TARGET_MISSING`, `TIME_NOT_ORDERABLE`, `HORIZON_INVALID`, `SPLIT_INVALID`,
`INVALID_ROW_SEMANTICS`, `EMPTY_FRAME`, `MISSING_CONTEXT`, `INTERNAL_ERROR`, and
`NOT_APPLICABLE` to `Reason`. Add `Finding.message` for human-readable detail.
This is additive; no field is renamed or removed.

**Consequences.** Detectors can return precise reasons. `docs/contracts.md` and
the JSON schema must include the new codes. v0.2 may promote some of these to
first-class verdicts, but v0.1 keeps four verdicts.

---

## ADR-002 — `transform_fn` must preserve row count and order (Stage 0)

**Context.** The playbook says outputs are aligned by key `(entity, time)`, but
does not say what `transform_fn` returns. If it returns a NumPy array, it has no
keys to align on.

**Decision.** `transform_fn` receives the user's native frame and must return an
object with the same number of rows in the same order (a DataFrame, LazyFrame,
or array). Rows are aligned positionally; keys are taken from the input frame.
If the row count differs, the result is `UNDETERMINED(rows_not_alignable)`.
Detectors may additionally verify that key columns are unchanged.

**Consequences.** Clear, testable contract. A function that drops rows is not
supported in v0.1; that is a documented limit, not a silent guess.

---

## ADR-003 — Depth search is budget-aware (Stage 0)

**Context.** Exact look-ahead depth requires binary search over shifts, each
shift being another isolated run of user code. On 20k × 50 with a slow transform
this can exceed the 30 s budget.

**Decision.** Measure depth only after a leak is confirmed. Cap the number of
probes by `time_budget_s`. If the cap is hit, report `depth_lower_bound` and set
`sampled=true` in the evidence. Do not claim an exact `k`.

**Consequences.** LK202 consumes a lower bound; its finding states that the
required gap is a lower bound. The report never presents a sampled result as
exhaustive.

---

## ADR-004 — LK202 when LK101 did not run (Stage 0)

**Context.** The playbook says LK202 uses depth 0 when LK101 did not run, with
the report stating so. Taken literally this can return `CLEAR` on a split that
is too small for a look-ahead that was never measured.

**Decision.** Use `horizon + 0` as the playbook requires, but always record
`depth_measured=false` in `scope`. In `strict` mode, the CLI maps a
`depth_measured=false` scope to exit code 2. v0.2 may return `UNDETERMINED`
here.

**Consequences.** Honest scope metadata, no false `LEAK`, and a way for CI to
demand the stronger check.

---

## ADR-005 — Stable row hashing (Stage 0)

**Context.** `hash()` is salted per process; pandas and polars hash rows
differently. LK204 needs hashes that are equal across backends and processes.

**Decision.** Encode each value canonically by dtype (null sentinel, fixed-width
integers, IEEE-754 doubles, UTC nanoseconds for datetimes, UTF-8 for strings and
categorical labels) and hash the row with `blake2b(digest_size=8)`. Column order
is fixed by the caller.

**Consequences.** Deterministic, backend-independent hashes. Slightly slower
than native hashing, acceptable for the 20k × 50 budget. Unsupported dtypes
raise `UNHASHABLE_COLUMN` at the detector boundary.

---

## ADR-006 — `joblib` is fault isolation, not a security sandbox (Stage 0)

**Context.** The playbook requires user code to run in an isolated worker.
`joblib`/`loky` protects against crashes and hangs, but user code still runs
with the user's privileges and can touch the filesystem or network.

**Decision.** Document the boundary in `SECURITY.md` and the API docstring.
Apply a time budget and (where the platform allows) CPU/memory limits. Do not
market Chrona as a sandbox. v0.2 may add an opt-in subprocess/container mode.

**Consequences.** Users are not misled. The isolation guarantee is scoped to
availability, not containment.

---

## ADR-007 — Missing optional context is `UNDETERMINED`, not `CLEAR` (Stage 0)

**Context.** A detector whose input is absent could be skipped. The playbook
says missing `requires` fields become `UNDETERMINED`.

**Decision.** The engine checks each detector's `requires` set. If a required
field is absent, the detector returns `UNDETERMINED(MISSING_CONTEXT)` naming the
fields. A detector that is genuinely inapplicable by declaration (for example
LK203 under `goal="future_time"`) runs, reports the overlap informationally,
and returns `CLEAR`.

**Consequences.** No silent skips. The applicability matrix in `docs/plan.md`
is the source of truth for which case is which.

---

## ADR-008 — Canonical JSON float policy (Stage 0)

**Context.** Byte-identical reports require a single float representation.

**Decision.** Floats use Python's shortest round-trip `repr`. `-0.0` becomes
`0.0`. `NaN` and infinity are rejected by the serializer and must be encoded as
explicit strings (for example `"nan"`) in evidence. Findings are sorted by
`(verdict_rank, code, title)`.

**Consequences.** Cross-platform determinism. Evidence authors must handle
non-finite values deliberately.

---

## ADR-009 — Scaffold without git (project bootstrap)

**Context.** The playbook's workflow relies on one branch per stage and one
detector per commit. The project owner asked for a scaffold without `git`.

**Decision.** Build the working tree without `git init` during initial
scaffolding. A local-only repository may be initialized before Stage 1; it is
required before CI can run.

**Amendment (Stage 0 close).** A local repository now exists (`git init` plus
bootstrap commits). Stage 0 work is committed as a single reviewable change.
Snapshot diffs are no longer needed.

**Consequences.** Commit-level review is available from Stage 1 onward. The
gate remains reproducible via `make gate`.

---

## ADR-010 — `alter_after` takes the time column and entity key (Stage 0)

**Context.** The first draft of the backend protocol had
`alter_after(cutoffs, columns, mode, seed)`. A frame operation must know which
column holds the timestamp and which column holds the entity, otherwise it
cannot apply per-entity cutoffs or do so identically on pandas and polars.

**Decision.** The signature is
`alter_after(time, cutoffs, columns, mode, seed, entity=None)`. `cutoffs` is
keyed by entity value (`{None: cutoff}` for a global cutoff). Rows strictly
after their cutoff are altered; all other rows and columns are untouched. The
operation is deterministic for a given `seed` and column name.

**Consequences.** `docs/contracts.md` matches the implementation. The array
adapter exposes the same signature so LK101/LK205 can run on tensors in v0.2.

---

## ADR-011 — Micro-steps are the unit of work (Stage 1)

**Context.** Stage 0 was delivered as one large change. It passed the gate, but
the reviewer could not follow what happened without reconstructing the whole
diff. The user asked for each stage to be split into small steps, each with a
short learning note, a progress update, and its own commit.

**Decision.** From Stage 1 onward, each stage is split into numbered
micro-steps. One micro-step is executed per turn: implement only that step, run
its tests, write `docs/learn/NN-title.md` (~250 words), update `PROGRESS.md`
and its glossary, commit, and stop until the user says **next**.
`PROGRESS.md` is the single live tracker; `docs/learn/` holds the per-step
narrative.

A detector may span several micro-commits on the stage branch (red recipes,
implementation, docs/torture). This relaxes the literal "one detector per
commit" rule; the stage branch is still reviewed as one unit and merged only
after the Stage gate. No micro-step may mix two detectors.

**Consequences.** More commits, each easier to review. Red recipe commits are
expected on the stage branch; `main` stays green. The learning notes become the
human-readable history that `git log` alone cannot provide.

---

## ADR-012 — LK202 infers the time step from the data axis (Stage 1)

**Context.** `horizon` is an integer number of time steps, while the measured
gap is a duration on a datetime, date, duration, or numeric axis. The caller
does not declare a frequency, and the playbook's pair 8 expects `horizon=3` on
hourly rows to mean 3 hours.

**Decision.** Infer the step per scope from the non-missing timestamps of that
scope's frame axis: the smallest positive distance between consecutive sorted
distinct values. Ignore zero differences from duplicate timestamps. If a scope
has no positive spacing, fall back to the whole frame; if still none exists,
return `UNDETERMINED(missing_context)`. Required gap is
`step * (horizon + depth)`.

**Consequences.** Hourly and daily axes work without a declared frequency.
Taking the smallest positive spacing is conservative: an irregular axis yields
a smaller required gap and fewer `LEAK`s. Mixed frequencies inside one scope are
approximated by that smallest spacing. A dataset with only one distinct
timestamp cannot be checked by LK202 and is never silently `CLEAR`.


---

## ADR-013 — Stage 1 hardening before LK102 implementation

**Context.** Section 11 of the revised build playbook identifies three silent
correctness defects and verification gaps after Stage 1. The initial LK102
recipe commit (`e825daa`) already exists on the Stage 2 branch.

**Decision.** Perform H1–H8 on `stage-1/hardening`, based on the completed
Stage 1 branch. Keep the red LK102 recipe commit on `stage-2/declared-context`
and integrate the verified hardening changes into Stage 2 after H8. Use the
existing root `PROGRESS.md` and learning-note template. H1 establishes the
six expected regression failures before any fixes. H2–H4 resolve the three
failures in dependency order. Review proof depth assumptions, including
witness coverage and monotonicity, during H4 and qualify incomplete results.
The full gate is expected to remain red until all regressions are resolved.

**Consequences.** Stage 1 can be reverified without the deliberately failing
Stage 2 recipe. The prior commit remains available. No gate thresholds or
existing honest controls are weakened.
