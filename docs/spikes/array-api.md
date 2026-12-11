# Spike: `array-api-compat` for the array adapter

Status: **decided — thin in-house adapter for v0.1; revisit for PyTorch in v0.2.**

## Question

Can one array adapter cover NumPy now and PyTorch in v0.2 through
`array-api-compat`, instead of maintaining a small in-house adapter?

## What the adapter must do

The v0.1 array surface (mirroring `Frame`) is small:

- inspect shape and column values
- sort and take rows
- slice by a time column
- compute per-entity cutoffs
- alter values after a cutoff by mode (`noise`, `flip`, `missing`)
- align rows by keys and compare them with one float comparator
- produce stable row hashes

The frame side is already solved by Narwhals. `array-api-compat` only helps the
tensor side, which does not exist until v0.2.

## Findings

1. **Scope mismatch.** `array-api-compat` standardises element-wise and linear
   algebra operations. It does not provide row identity, named columns, key
   alignment, or stable hashing, which is most of what the adapter needs.
2. **DataFrame boundary.** Audits start from a user DataFrame or a windowed
   tensor. `array-api-compat` cannot represent the pandas/polars side, so it
   would be a second abstraction beside Narwhals rather than a replacement.
3. **Torch determinism.** Seeded CPU determinism and per-dtype float tolerance
   still need explicit code. `array-api-compat` does not solve that.
4. **Dependency cost.** It adds a dependency for a surface of roughly a dozen
   methods, each of which is short.

## Decision

Keep the thin in-house `ArrayFrame`. It shares `_common.py` with the frame
adapter, so the comparator, encoders, and row hashes cannot drift.

For v0.2, evaluate `array-api-compat` again **only** for the tensor operations
that map cleanly (indexing, arithmetic, dtype promotion). Keep row identity,
windowing, and hashing in Chrona. Record the result as a new ADR before adding
PyTorch.

## Consequences

- No new dependency in v0.1.
- One comparator and one hash implementation for frames and arrays.
- The torch adapter in v0.2 may reuse parts of `ArrayFrame` rather than a new
  abstraction.
