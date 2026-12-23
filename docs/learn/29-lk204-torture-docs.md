# 29 — LK204 torture fixtures and documentation

**Stage:** 2 · **Micro-step:** 29 · **Date:** 2026-12-23
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Validate unusual row values, exact temporal identity, split boundaries and
evidence across both backends, then provide the detector reference.

## What changed

- Added 33 torture cases for categorical labels, nullable values, unsigned
  integers, adjacent float32 values, infinity, binary data and temporal types.
- Checked daylight-saving folds, native timestamp units, mixed scalar types,
  unsupported cells, forced hash collisions and unsorted positions.
- Documented LK204's identity rules, verdicts, evidence, example and limits.

## What I learned

Exact row identity depends on the meaning of every encoded cell. Large
unsigned integers and adjacent floats must stay distinct. Physical
category codes vary between native representations, so labels are the
stable identity. The canonical missing-value and signed-zero policies
allow consistent matching across backends. Two timestamps during a
daylight-saving fold may share their local clock value while representing
different UTC instants. The native tick encoding preserves that distinction
and gives identical hashes across supported timestamp units.
When every hash is forced to collide, complete row comparison still
identifies the correct training position, and the witness limit leaves
the full duplicate count intact. Unsupported values cannot establish
row identity. These cases confirm the existing detector contract.

## Evidence

```text
33 torture tests passed
94 targeted tests passed
LK204 fast: 4 observations, max_s=0.573, GATE PASSED
LK204 full: 144 observations, max_s=0.557, GATE PASSED
735 passed in 108.07s
Total coverage: 92.49%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.112
observations=44 minimum=44
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

30 — write LK205 cross-entity look-ahead benchmark recipes and honest
controls.
