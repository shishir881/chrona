# 18 — LK102 isolated fit-order comparison

**Stage:** 2 · **Micro-step:** 18 · **Date:** 2026-12-19
**Status:** green · **Branch:** `stage-2/declared-context`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Compare the supplied fitted transformer against train-only and all-data refits
without modifying the supplied fitted state.

## What changed

- Integrated the verified Stage 1 branch (`dc38956`) and registered LK102.
- Implemented independent sklearn clone/refits, repeated in isolated workers.
- Selected named or unnamed feature inputs through the backend adapter and
  recorded hashes, a differing output cell, and pipeline step names.
- Added core tests and expanded the scaler pair to the declared regime grid.
  ADR-016 defines the input and reference conventions.

## What I learned

Different training and all-data references alone cannot identify the user's fit
order. The supplied transformer must match the all-data output and differ
from the train-only output before LK102 can report LEAK. If the references
agree or the actual output matches train-only, it returns CLEAR. Matching
neither produces `fit_subset_unknown`. Independent repeat runs reject
nondeterminism, and missing, incompatible or failed inputs receive reasons.
Only declared split rows contribute to the refits; unused rows are excluded.

## Evidence

```text
$ make gate
420 passed in 50.70s
Total coverage: 90.57%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=5.951
observations=24 minimum=24
GATE PASSED: lint, types, tests, benchmark
$ python -m benchmarks.run --mode full --filter lk102
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=5.956
observations=144 minimum=144
GATE PASSED
```

## Next micro-step

19 — add the imputer recipe pair, multi-step attribution, torture fixtures,
detector documentation, and worker-helper tests for measured coverage.
