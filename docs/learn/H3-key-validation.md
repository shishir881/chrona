# H3 — Validate output keys and compared rows

**Stage:** 1 · **Micro-step:** H3 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Prevent an empty prefix or altered time axis from producing a vacuous CLEAR.

## What changed

- `lk101_lookahead.py` validates the full output composite key set with the existing backend key-alignment surface.
- Every trial requires a nonempty compared prefix and records compared-row counts.
- The regression covers timestamps shifted thirty days into the future.

## What I learned

The row count and presence of key columns are insufficient for alignment. A transform could preserve both while changing all timestamp values so none of its output precedes the original cutoffs. Two empty outputs compare equal even when no feature was checked. Validating the full unique key set against the input before any slicing removes this ambiguity. Key-aligned output permutations remain supported. Duplicate or changed keys result in `rows_not_alignable`; the backend handles the same rule for pandas and polars. A comparison count in the evidence helps a reader reproduce the actual checked prefix.

## Evidence

```text
118 passed in 18.09s
```

See the H8 note for the full gate and final verification.

## Next micro-step

H4 — measure depth across leaking entities and qualify incomplete depth.
