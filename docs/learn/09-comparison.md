# 09 — Output alignment and comparison

**Stage:** 1 · **Micro-step:** 09 · **Date:** 2026-12-17
**Status:** done · **Branch:** `stage-1/proof-core`
**Commit:** this commit (see `git log -1 --oneline`)

## Goal

Provide one deterministic way for perturbation proofs to align two model
outputs by key and compare their rows, turning alignment failures into
`rows_not_alignable` instead of a silent match.

## What changed

- Added `src/chrona/perturb/compare.py` with frozen `ComparisonResult`,
  `compare_outputs`, and tolerances `1e-9` / `1e-12`.
- Alignment uses `Frame.key_align` on keys, then `Frame.equal_rows` on all
  columns or an explicit subset.
- Exported the helper and result from `src/chrona/perturb/__init__.py`.
- Added 26 unit and 8 pandas/polars parity tests for reordered rows, changed
  values, tolerances, missing values, NaN, empty selections, schema mismatch,
  duplicate keys, missing keys, and unsupported outputs.

## What I learned

Comparison is a proof boundary, not just `==`. Row order is not part of the
contract, so both outputs are aligned by explicit keys before any value is
inspected. The left output's order is preserved, making the first differing row
index, first column, and differing-row count deterministic.

When comparison cannot happen: height mismatches, duplicate keys, missing keys
or columns, unsupported objects, and backend errors all return `equal=False`
with reason `rows_not_alignable`, never an exception or accidental `CLEAR`. The
`alignable` property separates that from a successful comparison that found
differences.

Strict schema checks matter when no column subset is supplied: comparing only
common columns could hide a column that disappeared under perturbation. An
explicit empty subset is still valid after alignment succeeds. Missing equals
missing, NaN equals NaN, and float tolerances stay explicit.

## Evidence

```text
$ uv run pytest -q tests/unit/test_compare.py tests/parity/test_compare_parity.py
34 passed

$ make gate
307 passed, total coverage 93.33%
GATE PASSED
```

## Next micro-step

10 — add alteration orchestration for noise, flip, and missing modes.
