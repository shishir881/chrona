# Concepts

## Information available at prediction time

A supervised forecast made at time `t` uses information available at that
time to predict a target at `t+h`. The horizon `h` counts observed time
steps. An observation timestamp and its publication time can differ.

Declare `row_semantics="origin"` for rows indexed by prediction time or
`"target"` for rows indexed by target time. With publication lags, this
declaration is required. [LK103](detectors/lk103.md) adds the forecast horizon
to the required lag for target rows.

## Perturbation proofs

LK101 changes future input values after a cutoff, reruns the supplied
feature function in isolated workers, and compares earlier output rows.
A reproducible change demonstrates an input dependency on the future
under the tested perturbation. LK205 applies related interventions between
different entities, and LK103 targets unpublished observations.

LK102 compares the actual fitted transformer against cloned train-only and
all-data references. Split detectors compare supplied row membership,
timestamps, gaps and exact row content.

## Evaluation goals

- `future_time` predicts later observations, including familiar entities.
  Entity overlap is permitted.
- `new_entities` evaluates held-out entities. Training features must also
  remain independent of held-out entity values.

Split indices are original row positions. A split can omit rows for an
embargo; its train and test positions must be nonempty and disjoint.

## Read the verdicts

| Verdict | Meaning |
|---|---|
| `LEAK` | A reproducible violation was established and stored in evidence. |
| `CLEAR` | The declared check completed within its reported scope and found no violation. |
| `UNDETERMINED` | Missing context, an unsupported operation, incomplete work or an execution failure prevented a conclusion. |
| `OUT_OF_SCOPE` | The supplied input violates the audit contract. |

The overall verdict is the worst finding in the order LEAK,
UNDETERMINED, OUT_OF_SCOPE, CLEAR. Inspect individual findings and
`scope.detectors_run` and `scope.detectors_skipped` to see what was checked.
For LK101 and sampled LK205 results, the reported perturbation coverage
defines the CLEAR claim. LK101 records eligible, planned and checked
boundaries and completed trials in `scope.lookahead_coverage`.
LK202 also qualifies its result when look-ahead depth is incomplete.

## Isolation and reproducibility

Chrona runs supplied feature functions and transformer checks in isolated
joblib workers with a wall-clock budget. These workers execute with the
caller's privileges. Use trusted Python code and configuration files.
The report records the seed and evidence needed to reproduce a finding.

For the complete contract and limitations, see [Scope and limits](scope.md),
[Report schema](schema/README.md) and the [detector reference](detectors/README.md).
