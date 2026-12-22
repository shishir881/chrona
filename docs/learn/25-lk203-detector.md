# 25 — LK203 entity overlap

**Stage:** 2 · **Micro-step:** 25 · **Date:** 2026-12-22
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Check entity membership across the supplied split and apply the declared
generalization goal to the result.

## What changed

- Registered LK203 and implemented exact entity membership checks.
- Stored overlap counts, up to ten IDs and their paired train/test row
  positions in evidence. Future-time overlap produces informational CLEAR.
- Added tests for both backends, missing IDs, incomplete proofs, unsupported
  IDs, mixed numeric identity and deterministic bounded samples.
- Updated the default-dispatch integration test to verify depth ordering
  and LK203 informational CLEAR. ADR-023 defines the identity rules.

## What I learned

Disjoint row indices do not guarantee that entities are held out. For
unseen-entity prediction, a single shared ID proves leakage; forecasting
later observations for known entities permits that overlap. Counting
distinct entity keys prevents repeated measurements of one entity from
inflating the count. First-occurrence row positions make every displayed witness reproducible. Unknown keys alone cannot support a proof of overlap
or disjointness. A known overlap can still prove a violation while other
IDs remain unknown. Mixed numeric types can also obscure identity, and
temporal or composite IDs need exact backend representations before they
can be checked reliably. The detector reports uncertainty for these cases.

## Evidence

```text
54 detector and recipe tests passed
2 default-dispatch integration tests passed
LK203 fast: 4 observations, max_s=0.760, GATE PASSED
LK203 full: 144 observations, max_s=0.574, GATE PASSED
615 passed in 109.81s
Total coverage: 92.41%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.378
observations=40 minimum=40
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

26 — add LK203 torture fixtures, detector documentation and benchmark
verification.
