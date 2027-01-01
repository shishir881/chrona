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


---

## ADR-014 — Consolidated Stage 1 hardening and depth qualification

**Context.** The user requested H2–H8 in one session on the existing
`stage-1/proof-core` branch. The H1 branch was fast-forwarded into it. A search
for the first changed output cell per entity and finite perturbations cannot
prove a global maximum depth for arbitrary transform code, even if binary
search brackets the dependency of each witnessed cell.

**Decision.** Perform H2–H8 on the existing Stage 1 branch and retain the Stage
2 red recipe commit separately. LK202 declares its optional dependency on
LK101. LK101 verifies every output key against the input, requires a nonempty
prefix, repeats a triggering alteration and obtains a depth witness for each
leaking entity. Depth probes repeat their outputs within the remaining budget.
Report the maximum witnessed depth and mark it as a lower bound; an LK202 gap
that fails this bound is LEAK, while one that meets it is UNDETERMINED with
`depth_incomplete`. A horizon-only check when LK101 did not run explicitly
states its scope. This conservatively extends ADR-003 and ADR-004. When LK101
completes CLEAR, LK202 may compare the horizon against the observed gap.

**Consequences.** Even an apparently exact witness depth cannot silently
certify an insufficient gap. The finite witness search has explicitly bounded
proof coverage. LK000 is a fixture only; full mode requires at least 720
observations (10 real cases × 3 horizons × 2 frequencies × 2 panel sizes × 2
backends × 3 seeds). Fast mode requires 20 observations. Existing numerical
thresholds remain unchanged. CI times the 20k × 50 control and flags >25 s,
with the original strict 30 s threshold retained.

---

## ADR-015 — Rolling panel recipe key ordering discovered by the full gate

**Context.** The initial 720-observation full gate returned 18 false alarms,
all pandas ten-entity trailing rolling controls, and parity 0.950. Applying
the recipe directly showed mismatched features and keys: entity E0's first
seven trailing means were `[0, 80, 180, 41, 141, 12, 102]` instead of
`[0, 5, 10, 15, 20, 30, 40]`. The grouped Narwhals rolling expression used
interleaved input rows. Altering future rows genuinely changed output values
attached to early keys; LK101 correctly reported that dependency.

**Decision.** Sort by `(entity, time)` before both centered and trailing
rolling computations. Keep the original five-row window and `min_samples=1`;
the only difference in the pair remains the `center` argument. Assert actual
feature values against independently computed per-entity means on both
backends. Rerun all 144 regime/backend/seed observations for the pair. The other
576 observations came from the same full run, using identical recipes and
production code, and can be retained in the combined full-grid report with
explicit provenance. Preserve the red run for review.

**Consequences.** Fixes the faulty honest control while retaining the leakage
recipe's centered window and every declared regime. No detector behavior,
comparison tolerance, or existing numerical gate threshold is changed to
make this result pass. The report discloses the incremental revalidation.

---

## ADR-016 — LK102 transformer input and reference scope

**Context.** LK102 must compare fitted transformer outputs on the same test
rows. The audit data includes target/time/entity metadata, but the public API
has no explicit feature-column selector. A fitted sklearn transformer can
expose its named input columns or only a feature count.

**Decision.** If `feature_names_in_` is supplied, select those available
non-key, non-target columns in fitted order and pass the native named frame.
Otherwise use all non-key, non-target columns in frame order as a NumPy feature
matrix and require agreement with `n_features_in_` when supplied. Refuse
unavailable or ambiguous feature sets with `rows_not_alignable`. The A reference
fits on the declared train positions in supplied order; B fits on the sorted
union of train and test positions, excluding unused rows. All three transform
calls use the same ordered test rows. Refit with `fit(X)` as specified for
stateful feature transformers; operations requiring additional fit arguments
are inconclusive. No predictor-only estimator is fitted. The common
`FittedPipeline` protocol contains `fit` and `get_params`; LK102 validates
`transform` and independent sklearn cloneability within the isolated worker.
Non-cloneable or predictor-only objects return `OUT_OF_SCOPE` with the additive
`pipeline_unsupported` reason. LK102 uses the shared float comparator on aligned
output cells, and compares complete outputs from two independent worker runs.

**Consequences.** The submitted fitted object is never refitted. The audit
returns UNDETERMINED for mismatched output schemas, failed runs or unknown fit
subsets. Hashes and the first differing cell identify the refit proof; step-name
metadata is available for detailed multi-step attribution in micro-step 19.
The expanded benchmark minimum is 864 full observations and 24 fast observations
for the 12 real cases. Original verdict thresholds are unchanged.


---

## ADR-017 — LK102 multi-step fit-order evidence

**Context.** A complete user pipeline may match the all-data reference while
some earlier steps match the train-only reference, or while different upstream
states produce the same final output. Comparing individual fit parameters is
not sufficient to establish an observable dependency.

**Decision.** Keep the complete three-way output comparison as the verdict
oracle. For a proven LEAK, compare ordered sklearn pipeline prefixes on the
same test rows using independent copies of fitted states, and record the first
prefix that differs from the train-only reference. Include its name, three
output hashes, and whether the user prefix also matches the all-data prefix.
A standalone transformer has one step identified by its class. If a prefix
output cannot be normalized, report unavailable attribution with an explicit
reason while retaining the independently reproducible full-output LEAK.
Normalize missing values consistently, preserve boolean/string distinctions,
and reject unsupported output shapes or types. All transforms and attribution
execute in the repeated isolated worker computation.

**Consequences.** Attribution identifies an observable divergence, which may
include downstream effects or a different upstream fit subset; it does not
claim historical membership of each individual step. The mean-imputer recipe
pair adds two real cases, so the minimum fast and full observation counts become
28 and 1008 respectively. The original numerical verdict thresholds are
unchanged.

---

## ADR-018 — LK103 publication-delay recipe boundaries

**Context.** Playbook pair 6 declares a six-hour publication delay. Full
benchmark regimes include both hourly and daily observations, and target rows
require the forecast horizon in addition to the publication delay.

**Decision.** Use 64 observations per entity so the largest declared horizon
(24 steps) plus the six-hour delay still leaves actual feature values. For an
origin-indexed pair the leak uses the contemporaneous observation and the
control shifts by the ceiling of six hours divided by cadence. For a
target-indexed pair the leak already accounts for the publication delay but
omits the horizon, while the control shifts by the rounded publication delay
plus the declared horizon. Keep the actual lag declaration `"6h"` in every
regime; a daily observation therefore shifts by one step for publication
availability. Both transforms preserve entity/time correspondence. Verify
actual source and publication timestamps for every nonmissing feature on both
backends and across the declared regime grid.

**Consequences.** The target pair specifically tests the additional horizon
requirement, and even the longest lagged control has nonmissing values. These
are four real benchmark cases, raising the minimum observation counts to 36
fast and 1296 full. Verdict thresholds remain unchanged. LK103's treatment of
omitted row semantics and unresolved cadence will be settled during its
implementation; these recipes explicitly supply both row semantics and a
regular datetime axis.

---

## ADR-019 — LK103 explicit semantics and unpublished windows

**Context.** A default `row_semantics="origin"` cannot distinguish an
explicitly chosen prediction origin from an omitted declaration. Target rows
also need a conversion from horizon steps to elapsed time; inferring a minimum
spacing on an irregular series would risk testing too short a window.

**Decision.** The public `row_semantics` default becomes `None`. Without
publication declarations it resolves to the existing origin default. With
nonempty declarations, LK103 requires an explicit `origin` or `target` value;
an omitted value makes LK103 `UNDETERMINED(lag_unresolvable)`. Origin rows
use the declared duration directly on a datetime axis. Target rows require a
regular, positive, microsecond-representable cadence for each entity and add
`horizon * cadence`. Aware datetime arithmetic uses UTC elapsed time. At the
sampled row timestamp `t`, perturb only the declared source column within
`(t - required_lag, t]`, including every entity whose observation is in the
unpublished window. The lower boundary is exclusive because a value published
exactly at prediction time is usable. Future rows beyond `t` belong to the
look-ahead check. Group identical column/time windows across sampled entities
and compare every corresponding output row in one isolated rerun. Reuse the
existing perturbation modes and output key validation, and repeat the
triggering altered output before accepting LEAK. Require the original native
column dtype and all outside-window values to remain unchanged. A pandas
missing-value cast from integer to float can otherwise falsely prove that a
feature depending only on dtype uses unpublished values.

**Consequences.** Irregular target cadence, missing datetime/entity keys,
invalid lag declarations and omitted semantics are inconclusive. Origin lag
uses absolute time and therefore does not require regular cadence. Skip
zero-duration origin windows; when no nonempty constraint can be tested, or
a sampled window cannot be effectively perturbed, return UNDETERMINED with a
reason. The evidence records the prediction origin, explicit window bounds,
required lag, changed output cell, seed and mode. Checked scope is the sampled
windows. Existing non-lag audits retain their default origin semantics.


---

## ADR-020 — Preserve publication witness signs and outside-window scalar types

**Context.** LK103 torture tests on both backends proved a change from
positive to negative infinity, but the shared evidence encoder represented
both values as `"nan"`. Another regression showed that comparing only frozen
values treats an outside-window integer-to-float or missing-sentinel type
change as equal, although user code can distinguish these representations.

**Decision.** Encode positive and negative infinity as `"+inf"` and `"-inf"`
when storing scalar evidence. Require the original native dtype and exact
outside-window scalar types in addition to outside-window value equality.
Count an effective perturbation only when a selected value changes.

**Consequences.** Reproducible evidence remains distinguishable, JSON stays
finite and canonical, and an unrelated scalar cast cannot serve as an LK103
proof. The existing verdict comparison tolerances and sampled window rules
are unchanged. The same preservation issue in LK101 is tracked separately
for micro-step 23.


---

## ADR-021 — Preserve LK101 perturbation scope and native schema

**Context.** A transform that returns only the dtype of an integer column
was flagged by pandas missing-mode perturbations. Both backends also returned
CLEAR when all future values were missing and could not be changed.

**Decision.** Validate each proposed column alteration against its original
native dtype and outside-window values and scalar representations. Restore
ineffective or invalid columns from the original frame. Run only trials with
an effective change for nonempty windows, and require at least one such trial
per sampled nonempty window for CLEAR. Empty future windows still require
output key and row validation. Record the effective column names in witnesses.
For depth probes, require an effective change in every witness column; a
failed probe leaves the original LEAK intact and the depth incomplete.

**Consequences.** Dtype promotion and unrelated casts cannot prove look-ahead.
Valid perturbations in other columns survive a rejected column. CLEAR remains
limited to the sampled, effective interventions. NumPy's internal adapter
also retains its original array dtype.

---

## ADR-022 — Minimal valid panel for LK203 holdout recipes

**Context.** The full benchmark grid includes single-series and ten-entity
regimes. A nonempty train/test split with unseen test entities requires at
least two entities. With a single entity, every nonempty split overlaps.

**Decision.** For LK203, map the single-series regime to a two-entity panel,
and retain all ten entities in the ten-entity regime. Use 64 observations
per entity and select the first 16 timestamps for training and last 16 for
testing. Keep training entities, training rows, test timestamps, split sizes,
and frame contents equal between the leak and control. Change only the
test entities: reuse the training half for the leak or hold out the other
half for the control. The temporal gap is 33 observation steps, sufficient
for every benchmark horizon. Declare `goal="new_entities"` in both cases.

**Consequences.** Every grid entry has a meaningful leak and an honest
holdout control. Both splits can leave the middle observations unused.
The benchmark keeps its existing horizon, frequency, panel and seed grid;
the expanded registry requires at least 40 fast and 1440 full observations.

---

## ADR-023 — Exact and incomplete entity membership checks

**Context.** LK203 needs reproducible entity membership rather than temporal
order or approximate feature equality. A missing ID cannot demonstrate that
two rows belong to the same entity. Composite and temporal IDs can lose
identity through backend conversion (for example nanosecond timestamps
converted to Python datetimes).

**Decision.** Compare exact scalar string, numeric, boolean and byte IDs
with type identity preserved. Equal numeric values of different types
across partitions are ambiguous unless an exact shared ID supplies a
witness. Treat missing, composite, temporal and unsupported IDs as unknown.
Retain the first train/test row position for each exact ID, count all exact
shared IDs, and include at most ten in evidence, in training-split order.
Report overlap informationally for the future-time goal after a complete
check.

**Consequences.** A definite overlap proves LEAK under the new-entity goal
even if other IDs are unknown. The evidence identifies unknown rows, flags
ambiguous numeric identities, and qualifies the exact count as a lower bound
when IDs are unknown. An incomplete check without a definite leak yields
UNDETERMINED. The sample remains deterministic without sorting heterogeneous
IDs or relying on hash-table iteration order.

---

## ADR-024 — Exact full-row duplicate benchmark pair

**Context.** LK204 must detect exact cross-split row copies, including
timestamp, entity, target and feature columns. The recipe needs a genuine
duplicate with disjoint split positions.

**Decision.** Use 64 observations per entity, train on the first 16
timestamps and test on the final 16. The honest frame contains unique
full rows and a 33-step temporal gap, sufficient for every benchmark
horizon. In the leak, replace the first test row with the first training
row, keeping all other row values, native dtypes, frame shape, split
positions and parameters equal. Preserve pandas index labels. Include
single- and ten-entity panels at both cadences and all horizons.

**Consequences.** Each leak contains exactly one cross-split duplicated
full row. The copied timestamp introduces temporal overlap as a natural
consequence of copying every column; the targeted benchmark selects
LK204 alone. Tests verify exact row contents independently of the
detector's hashing implementation. The expanded registry requires at least
44 fast and 1584 full observations.

---

## ADR-025 — Exact duplicate witnesses require complete row keys

**Context.** A 64-bit hash can collide. The original general-purpose row
encoder also normalizes temporal values through Python datetimes and falls
back to object representations. Those encodings alone cannot establish
exact full-row identity, particularly for nanosecond timestamps.

**Decision.** Build strict typed cell keys for LK204 through the backend
adapters. Preserve all integer values, binary and string contents, exact
floating-point values, dates, and datetime/duration ticks using native
second, millisecond, microsecond or nanosecond precision. Distinguish aware
and naive timestamps and normalize aware timestamps to UTC. Retain ADR-005's
logical null sentinel and signed-zero equality. Use categorical labels.
Reject unsupported objects and unresolvable temporal units as unknown.
Hash the length-delimited cell keys with the existing BLAKE2b algorithm
and verify the complete cell-key tuple on each candidate hash match.

**Consequences.** The evidence records distinct duplicated rows, matched
test-row counts, and up to ten original position pairs with their hashes.
Rows with unsupported cells leave the check incomplete, except when a
separate complete row pair proves LEAK. Counts are lower bounds in that
case. Unused rows cannot make the selected split inconclusive. The
general-purpose row hash encoding remains available for existing callers;
LK204 uses the stricter proof encoding.

---

## ADR-026 — Separate temporal and entity-holdout LK205 recipes

**Context.** LK205 has a future-time cross-entity check and an entity-holdout
check under the declared unseen-entity goal. A valid benchmark needs to
distinguish unavailable future peer values from training exposure to
held-out entity data.

**Decision.** Use two entities for the minimal regime and ten for the
large panel, with 64 regular observations per entity. Both pairs use
early training and later test positions separated by 33 steps. In
future-time mode, each output averages every other entity's next observed
value for the leak and current observed value for the control. In
holdout mode, train and test entities are disjoint. Each output uses
a first-timestamp snapshot mean of held-out entities for the leak or
training entities for the control. Both snapshot transforms are
time-causal. The held-out source's initial observations are outside
the selected test positions, because the entire held-out entity is
unavailable for training.

**Consequences.** The holdout proof must perturb held-out entity values
even outside the selected test positions and compare training output
rows. The future-time proof must alter a source entity's future values
and compare another entity's earlier outputs. Recipe tests verify actual
feature values and direct source interventions. The registry now
requires 52 fast and 1872 full observations.

---

## ADR-027 — LK205 sampled windows and reproducible cross-entity proofs

**Context.** Directed entity pairs can grow quadratically. A future-time
check must distinguish the source's unavailable future values from the
affected entity's earlier outputs. Entity holdout instead excludes all
values of held-out entities from training features.

**Decision.** For future-time pairs, select quantile cutoffs on each
affected entity's time axis, retaining cutoffs with nonempty source future
rows and affected prefixes. For holdout, require disjoint train/test
entity IDs; alter each selected held-out source throughout the input and
compare only selected training outputs. Select at most two eligible
source entities deterministically from the seed and include every
eligible affected entity for those sources. Identical source/cutoff
windows share reruns. Report possible, eligible and sampled pair counts
and completed windows.

Use the existing noise, flip and missing modes and schema-preserving
alteration guard. Verify exact outside-window keys and an effective
inside-window change. Reject unknown input columns conservatively.
Compare exact native key sets to align output rows, using native temporal
ticks for cutoff ordering. Reproduce the baseline and any triggering
output with isolated runs and strict canonical output keys, retaining
the shared float comparison tolerance.

**Consequences.** CLEAR is limited to completed sampled pairs and
effective interventions. Missing or unsupported context, an incomplete
sample, a failed transform or nonrepeatable output yields UNDETERMINED.
A confirmed LEAK records the source, affected row, cutoff identity,
changed columns, mode, trial seed and before/after keys. Source-group
sampling shares work across affected entities and limits ordinary
regular-panel cases to 18 temporal or six holdout trials.

---

## ADR-028 — LK205 mixed identities, unsupported cells and future-time split scope

**Context.** LK205 pairs entities for perturbation, so ambiguous entity
identities cannot be resolved by keeping a first occurrence as LK203 can.
Input value columns may also contain unsupported cells, and the future-time
check operates on entity time axes rather than split row positions.

**Decision.** Treat equal numeric entity IDs with different scalar types
(such as `True`, `1` and `1.0`) as ambiguous and return
UNDETERMINED(missing_context) before planning. Exclude unsupported non-key
value columns from perturbation. A reproducible proof using supported
columns still returns LEAK; a negative check with any unsupported input
column, refused alteration or incomplete effective window returns
UNDETERMINED(not_applicable). Validate the supplied future-time split, but
derive future-time cutoffs and affected rows from each entity's full time
axis. Holdout mode uses the split entity sets and alters selected held-out
source entities across all their input rows.

**Consequences.** Mixed numeric identities never silently merge or choose
an ordering. Unsupported cells cannot invalidate an independent proof or
masquerade as CLEAR. Future-time proofs cover the supplied time axis even
when unused rows exist, while holdout proofs remain tied to the supplied
training split.

---

## ADR-029 — CLI configuration, import strings and exit-code boundary

**Context.** The CLI must run a complete audit without importing pandas or
polars outside the backend layer, while TOML cannot serialize Python callables
such as `transform_fn` or a fitted `pipeline`. Click also defaults usage errors
to exit code 2, which conflicts with the required exit code 3 for usage errors
and exit code 2 for strict audit outcomes.

**Decision.** Use a flat TOML schema mirroring `audit()` keys; a single
`[audit]` wrapper table is accepted when no keys are mixed at the top level.
`data` is a path relative to the configuration file and supports CSV, TSV, and
Parquet through a new backend-only loader. The loader selects pandas then
polars for `backend = "auto"` (or the explicit backend) and, for text inputs,
parses a string `time` column as UTC ISO-8601 datetimes when every value
parses; otherwise it leaves the column unchanged for the normal out-of-scope
report. `transform_fn` and `pipeline` are `"module:attribute"` import strings,
resolved after adding the configuration directory to `sys.path`. A callable
`pipeline` attribute that is not already a fitted-transformer-shaped object is
called once as a zero-argument factory. `time_budget_s` has a `budget` alias;
`--seed` and `--budget` override configuration values.

Invalid keys, types, imports, detector codes, and file-loading failures raise a
configuration error. A custom Typer group maps Click usage errors to exit code
3. CLI exit codes are 0 for non-strict reports without LEAK, 1 for any LEAK, 3
for usage/configuration errors, and in strict mode 2 for any non-CLEAR report
or `scope.depth_measured=false` (including ADR-004's unmeasured gap case).
LEAK takes precedence over strict exit 2.

**Consequences.** Configurations execute local Python with the caller's
privileges and must be trusted; this is not a sandbox. Callables remain
explicit import strings instead of ambiguous inline code. The dependency rule
stays intact because only `backends/io.py` imports pandas or polars. Strict CI
jobs fail on UNDETERMINED, OUT_OF_SCOPE, or unmeasured look-ahead depth.

---

## ADR-030 — Published report-v1 schema and text summary

**Context.** `AuditReport` was the canonical report contract, but no machine
schema was published and benchmark reports were not validated against one. The
text renderer listed grouped findings without a compact verdict summary.

**Decision.** Publish `docs/schema/report-v1.json` as JSON Schema Draft
2020-12 (`$id` `urn:chrona:report-v1`). Encode the top-level and finding object
shapes, verdict and reason enums, the `LK\d{3}` code pattern, JSON-value scope
values, and conditional rules: `LEAK` requires evidence and a null reason;
`UNDETERMINED` and `OUT_OF_SCOPE` require a reason. Keep the schema enums
synchronized with `Verdict` and `Reason` through contract tests. Use the
`jsonschema` package as a development dependency so `benchmarks/run.py`
validates every first and second determinism report against the schema; a
schema failure becomes an observation error and fails the gate. Add a
`summary: LEAK=n, UNDETERMINED=n, OUT_OF_SCOPE=n, CLEAR=n` line to `to_text()`
while preserving grouped findings, one-line evidence, and scope.

**Consequences.** Report shape changes now require a schema and contract-test
update, and external tools can validate `report-v1` reports with any standard
Draft 2020-12 validator. `jsonschema` remains outside the runtime dependency set
used by library and CLI users. Human text keeps stable `overall:` and `scope:`
lines while making the verdict counts immediately visible.

---

## ADR-031 — Deterministic LK101 depth planning and benchmark mismatch evidence

**Context.** The step 37 full grid returned all expected verdicts but one
Polars LK101 observation failed byte-identical JSON. The original runner
recorded only the mismatch flag, so the differing fields were unavailable.
Twelve immediate reruns of that case agreed. A separate regression showed
that changing only the reported baseline worker duration changed the depth
probe count and sampled flag on both backends.

**Decision.** Plan exponential bracketing and binary refinement with a
deterministic upper bound of twice the maximum shift's bit length plus one.
Continue to enforce the actual worker deadline and preserve the existing
incomplete-depth behavior when execution fails. Record both canonical JSON
payloads when benchmark repetition differs. Capture benchmark Git revision
and dirty-worktree state before execution.

**Consequences.** Successful depth searches are independent of incidental
worker startup duration. A future determinism failure retains the exact
report pair for diagnosis. The original failed grid remains recorded;
the timing regression is a verified defect, although the original mismatch
cannot be attributed conclusively from its missing payloads. Gate
thresholds are unchanged.

---

## ADR-032 — Elapsed-time worker timeout accounting

**Context.** Step 45 recorded original-transform timeouts substantially
shorter than the configured budget, including a 24-row benchmark whose
repeat proved LEAK. Joblib's `Parallel` callback checks `time.time()` against
its completion counter. A regression with simulated forward calendar-clock
adjustments produced a 10-second timeout after 0.069 elapsed seconds.

**Decision.** Use joblib's vendored loky `ProcessPoolExecutor` directly,
with one reusable worker per calling thread and process ID. Submit the
copied payload and wait on its future with the remaining elapsed-time
budget. A failed call shuts down its worker and a subsequent call creates a
fresh executor. The thread-owned pool avoids interrupting another audit's
worker when one call fails. Idle workers exit after five minutes.

**Consequences.** Calendar-clock corrections no longer drive the callback
timeout. Actual timeouts and worker crashes remain explicit failures and
execution remains isolated. Concurrent audits retain independent workers.
Memory transport uses loky's ordinary serialization; the existing
performance gate remains applicable without any threshold change. The
clock regression confirms a defect in the previous path; the exact cause of
each historical timeout cannot be independently established.

---

## ADR-033 — Native comparison fast paths for full-series audits

**Context.** Profiling a 20,000-row slice of station 594 identified repeated
scalar key alignment and full-output fingerprint encoding as the largest
costs in LK101, including every depth probe. The full 179,499-row audit
previously required a raised time budget.

**Decision.** Use native NumPy arrays for ordinary Float64 and naive,
microsecond-aligned datetime columns within the canonical nanosecond encoding
range. For identical single-column keys, check the entire key array and
uniqueness before avoiding reordering. Compare simple columns with the same
symmetric `math.isclose` tolerance, missing-value semantics and row-major
first difference. Reuse a verified global time mask across perturbation
modes. For repeated outputs, exact matching byte arrays and ordered column
names suffice for this restricted set of dtypes; otherwise compare the
existing canonical fingerprints. Keep existing scalar fallbacks, including
for unsupported precision or timezone representations, and preserve seeded
alteration, repeated worker execution, and evidence semantics. Cache frame
height outside row-position loops.

**Consequences.** The full station-594 proof completes at the default
60-second budget with identical findings and evidence. The release gate
thresholds remain unchanged. A separate reproduction exposed an existing
sub-microsecond timestamp-key fidelity defect in the scalar fallback (a
one-nanosecond output-key rewrite returns CLEAR). Its correction is tracked
as step 49 and must precede a release of the current changes.

---

## ADR-034 — Preserve native temporal keys in perturbation proofs

**Context.** A one-nanosecond rewrite of a transform's output time column
passed scalar alignment because conversion to Python datetimes discards
sub-microsecond ticks. Dense nanosecond origins could also become duplicate
scalar keys before a valid perturbation was compared.

**Decision.** Compare temporal alignment keys, repeated output columns and
temporal feature values using lossless native keys. Select cutoffs, future
rows and affected rows using exact native time points when the time axis
contains sub-microsecond ticks. Preserve the established fast path for
ordinary naive, microsecond-aligned timestamps. Encode precise witnesses as
ISO timestamps or integer nanosecond duration strings, normalizing aware
datetime witnesses to UTC.

**Consequences.** A rewritten key produces `UNDETERMINED (rows_not_alignable)`;
distinct nanosecond origins remain distinct across both backends. The same
temporal axis and cutoff govern each perturbation and the corresponding
depth probe. A separate eight-row split reproduction exposes a remaining
nanosecond precision defect in LK201/LK202, with Polars reporting a false
LEAK for an ordered split. Step 50 tracks that release blocker.

---

## ADR-035 — Exact native ordering and embargo gaps

**Context.** An ordered eight-row split with consecutive nanosecond origins
produced LK201 false LEAK on Polars and an unresolvable LK202 step on both
backends. A second fixture with 1,500 ns cadence and a 2,500 ns measured gap
incorrectly satisfied a two-step embargo after the durations were rounded.

**Decision.** Read native time points in LK201 and LK202 through the same
frame adapter used for LK101. When the native axis contains sub-microsecond
ticks, infer cadence and compute measured and required gaps using integer
nanoseconds. Keep duplicate exclusion, entity scoping, global cadence
fallback and incomplete-depth rules. Encode precise gaps as signed integer
nanosecond strings and use the original exact time points in evidence.
Ordinary time-axis and numeric evidence representations retain their
established formats.

**Consequences.** The order check distinguishes adjacent nanosecond origins,
including equality as a leak. LK202 differentiates a 2,500 ns gap from a
3,000 ns requirement, and a one-step horizon plus LK101's measured one-step
depth requires two native steps. Missing timestamps remain undecidable.
No release gate threshold changes.

---

## ADR-036 — Exact publication windows and declared lag resolution

**Context.** The native cutoff type introduced in step 49 was incompatible
with LK103's Python-datetime window planner. Hourly timestamps shifted by
one nanosecond therefore produced `UNDETERMINED` on both backends. Further
regressions exposed a false proof when rebuilding a Polars temporal source
altered already-published values, and a false acceptance of repeat outputs
that differed by one nanosecond. Fractional lag declarations could also be
rounded down to a shorter delay.

**Decision.** Read exact native time points for sub-microsecond datetime axes.
Subtract the whole-microsecond publication delay and target horizon as exact
integer ticks. Preserve the open lower and closed upper publication-window
boundaries; target cadence must still be regular, positive and representable
in whole microseconds. Parse declared durations with exact decimal arithmetic
and reject values that cannot be represented by the existing `timedelta`
contract. Verify precise temporal source alterations with the native adapter's
guard and use exact repeat comparisons and temporal feature evidence.

**Consequences.** An hourly axis with a nanosecond phase supports both origin
and target rows; a one-nanosecond shortfall at a publication boundary is
detectable. An unresolved fractional duration or cadence cannot produce
false CLEAR. Trials that cannot preserve already-published native values are
discarded; if every trial is ineffective, the result is UNDETERMINED. The
ordinary publication evidence format remains compatible with prior reports.

---

## ADR-037 — Bounded LK101 cutoff coverage

**Context.** Three fixed quantiles miss conditional future dependencies
between sampled boundaries and beyond the last sampled origin. The finite
perturbation method can prove a dependency when a witness changes, but cannot
certify arbitrary feature code from unchanged samples alone.

**Decision.** Retain the original per-entity quantile trials and their
three modes. Add bounded supplemental cutoffs at the last usable distinct
timestamp, a numerically unusual origin (ranked by robust deviation of both
values and incoming changes within each entity and column), and seeded
positions in the largest remaining gaps.
Use up to six additional boundaries per entity for workloads of at most
50,000 input cells, at most two entities and a declared budget of at least
30 seconds; otherwise use up to three. Exhaust the remaining boundaries
when they fit this cap. Supplemental windows use flip and noise, with
missing as a fallback when neither is effective. This tests zero-valued
sources even when a flip changes an unrelated column. Numeric
departure only selects a window; a repeated, schema-preserving perturbation
comparison is still required to prove LEAK. Plan selection is deterministic
from input and seed, independent of measured worker speed.

**Consequences.** CLEAR describes a completed finite trial plan. Report the
number of usable, planned and compared boundaries, whether boundary coverage
is sampled, and completed trials in scope. A deadline or ineffective planned
window remains UNDETERMINED without a confirmed witness. This coverage
statement applies even when every boundary is visited because the available
alteration modes remain finite. Preserve the existing runtime and verdict
thresholds and the LK103/LK205 cutoff contracts.

For the runtime cap, guarded frame trials with an exact entity scope reuse
their already computed row positions. Missing-entity fallback retains its
original guard. Finite native Float64 columns use batched scalar-equivalent
noise and flip operations, preserving the same random stream and scale;
missing alteration still rebuilds from `None` at selected positions to
retain backend null semantics. Other scalar types and nonfinite values use
the existing path. The schema and outside-window guard still checks every
trial.

---

## ADR-038 — Declared temporal split scope

**Context.** LK201 and LK202 currently compare overlapping panel entities
separately. A pooled estimator may train on April observations of one
entity while predicting February observations of another. The same split
can be honest if each entity has an independently fitted model. An entity
column alone does not establish which training arrangement the user used.

**Decision.** Add an optional `split_scope` declaration with `global` for
a pooled training set and `entity` for independently fitted entity models.
An explicit global scope compares the supplied train and test partitions
across entities. An explicit entity scope compares each test entity's own
train and test ranges; missing required training context is inconclusive.
Entity scope requires an entity column and is applicable to `future_time`.
Retain global scope for `new_entities` and splits with disjoint entity sets
when no explicit independent scope is supplied. When a shared-entity panel
has no declared scope, check both interpretations. Where they agree, retain
the previous entity-scoped finding. Where they disagree or an interpretation
cannot be decided, report `UNDETERMINED` with the missing scope context,
unless both interpretations independently confirm a violation. A single
entity or a frame without an entity column needs no scope distinction.

**Consequences.** Pooled leakage can have exact train/test timestamp or gap
evidence; independent-model controls on the same staggered data remain
honest. Ambiguous scope cannot silently imply independence. The declaration
must be available in the API, configuration and report scope. Step 58
implements this contract; the step 57 recipes deliberately exercise the
missing public argument. The separate observed-step gap correction will
address irregular calendars without changing this model-scope decision.

## ADR-039 — Observation-step witnesses for LK202

A forecast horizon stated in observations crosses the weekend from Friday to
Monday in one business-day observation. For independently trained series,
count distinct timestamps in the supplied series, including observations
between partitions. Equality meets the required gap. Two distinct split rows
at the same timestamp have distance zero. The supplied axis defines this
distance; these recipes make no claim about events absent from the data.

LK101 measures a look-ahead depth within the affected entity. In a pooled
panel, another entity's intervening observations cannot advance that entity's
depth. Step 60 must retain the entity and temporal units of the depth witness
when comparing it with the global start of testing. Preserve the refusal for
incomplete depth whenever the known lower bound cannot establish a violation.

Step 59 adds four benchmark recipes. The minimum observation counts rise
from 76 to 84 for the fast gate and from 2736 to 3024 for the full grid.

## ADR-040 — Label availability on origin rows

For origin-row data with an observation horizon of H, the target attached to
entity observation i becomes available at i + H. A feature depending on that
label at an earlier prediction origin has used unavailable information.
Equality is the honest boundary. The declared target returned unchanged under
its own name is a label passthrough. A separate feature derived from it must
still be checked even when the output also includes the named label.

Step 61 registers five origin-row recipes with independent single-label
witnesses and exercises each backend. The fast observation minimum increases
from 84 to 94 and the full minimum from 3024 to 3384. Step 62 implements
the detector check. Evidence should distinguish publication delay from a
read of a later input row when reporting LK101 depth to LK202.
