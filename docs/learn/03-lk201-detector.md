# 03 — LK201 detector

**Stage:** 1 · **Micro-step:** 03 · **Date:** 2026-12-15
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Implement LK201 so the shuffled-split recipe becomes `LEAK` and the
chronological control stays `CLEAR`, on both backends.

## What changed

- Added `src/chrona/detectors/lk201_split_order.py`; registered it in
  `src/chrona/detectors/__init__.py`.
- Added `tests/detectors/test_lk201.py` covering leak, control, scoping, ties,
  missing context, determinism, and defensive branches.
- Repaired three integration tests: a full audit now needs a split to be
  `CLEAR`.

## What I learned

The subtle part is scope. Under `future_time` with shared entities, each entity
is its own comparison: a model predicts within that entity's series. When
entities are disjoint — including `new_entities` — per-entity comparison is
meaningless, so LK201 compares global ranges. The test with entity A train-only
and entity B test-only proves it: per-entity would be undecidable, global
reports the leak.

The rule is strict: `min(test) > max(train)`. An equal timestamp is not later,
so it leaks. Missing or incomparable timestamps make a scope undecidable, and a
test-only entity has no train range; both yield `UNDETERMINED`. A leak proven
elsewhere still wins over uncertainty.

Registering LK201 changed default audits: no split now means
`UNDETERMINED(missing_context)`, which is ADR-007 working as intended.

## Evidence

```text
$ make gate
ruff: All checks passed
mypy src: Success, 18 files
pytest: 192 passed; coverage 92.56%
lk201-shuffled-split-leak    pandas LEAK  -> LEAK   0.002 True
lk201-shuffled-split-leak    polars LEAK  -> LEAK   0.001 True
lk201-chronological-control  pandas CLEAR -> CLEAR  0.002 True
lk201-chronological-control  polars CLEAR -> CLEAR  0.001 True
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000
GATE PASSED
```

## Next micro-step

04 — LK201 torture fixtures, the detector documentation page, and the final
benchmark pass for this detector.
