# Claimed scope and refusals (v0.1)

Chrona v0.1 audits **leakage in supervised prediction on time-indexed tabular
data**, using pandas or polars, where the target at time `t+h` is predicted from
information available at time `t`. The engine also accepts experimental NumPy
arrays for adapter groundwork; the v0.1 release claim covers pandas and polars.

## In scope

- Feature-code look-ahead (LK101)
- Fit order of stateful scikit-learn-style pipelines (LK102)
- Publication lag with declared row semantics (LK103)
- Temporal order of a supplied split (LK201)
- Gap/embargo between train and test, including measured look-ahead depth (LK202)
- Entity overlap between train and test (LK203)
- Exact duplicate rows across the split (LK204)
- Cross-entity look-ahead, optionally under entity holdout (LK205)

## Refused with `OUT_OF_SCOPE` (with a reason)

- Input that is not a pandas DataFrame, polars DataFrame/LazyFrame, or NumPy array
- Missing or non-orderable time column
- Missing target column
- `horizon < 1`
- `goal="new_entities"` without an entity column
- Invalid split indices (empty, out of range, overlapping)
- Invalid `row_semantics`
- Empty frames

## Not in v0.1 (documented, not silently guessed)

- NumPy/PyTorch tensor inputs and windowed datasets (v0.2)
- Near-duplicate matching (v0.3)
- Statistical target-echo probes (v0.3)
- Model-causality checks on forward passes (v0.4)
- Notebook/AST linting (v0.2)
- HTML reports, decorators, and a pytest plugin (v0.3)

## What a `CLEAR` means

`CLEAR` means the named check ran fully over the declared inputs and found
nothing. It does **not** mean the data is leak-free in ways the check does not
cover. Every finding carries the check's code, and `scope` records what ran.
When a check samples or truncates its work (for example LK101 cutoffs,
LK205 pairs or LK101 depth), the finding says so. For LK101, CLEAR covers
the finite tested perturbations. The report includes eligible and checked
boundary counts in `scope.lookahead_coverage`, even when all boundaries
were visited.
