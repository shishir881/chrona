# 58 — Training scope for panel splits

**Stage:** 3 · **Micro-step:** 58 · **Date:** 2027-01-01
**Branch:** `stage-3/release`

## Goal

Give LK201 and LK202 enough information to decide whether training observations
from one station were available when another station entered its test window.

## What changed

The Python API and TOML configuration accept `split_scope`. A pooled model
uses the latest training time across the entire partition. Independent models
use the training rows belonging to each test entity. Both detectors record
the declaration in the report through the engine and use their existing
evidence format to identify a violating pair of timestamps.

## What I learned

A single train/test partition can describe two different experiments. In the
reviewer's panel, each station trains before its own test starts, yet the
pooled training set extends beyond another station's prediction date. Without
a declaration the detectors evaluate both interpretations. If their verdicts
conflict, the finding names the two outcomes and requests the missing context.
A missing entity identifier prevents assigning that row to an independent
model. A caller who declares pooled training can still compare the timestamps
directly. Tests covering independent fits now state that assumption explicitly.

## Evidence

The targeted benchmark exercises pooled ordering and gap violations, pooled
chronological controls, and independent models on the staggered partition
using both supported frame backends.

```text
observations=12 minimum=12
139 passed in 2.91s
```

## Next micro-step

59 — reproduce the difference between elapsed calendar time and observed
steps at a business-day split boundary.
