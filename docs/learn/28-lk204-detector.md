# 28 — LK204 exact duplicate proof

**Stage:** 2 · **Micro-step:** 28 · **Date:** 2026-12-23
**Status:** done · **Branch:** `stage-2/declared-context`
**Commit:** this commit

## Goal

Prove cross-split full-row identity with reproducible position pairs and
exact verification of hash candidates.

## What changed

- Registered LK204 and implemented strict row-key matching with bounded
  evidence, distinct duplicate counts and matched test-row counts.
- Added lossless backend cell encodings, including native temporal ticks.
- Added collision, precision, missing-value, unsupported-value and full-row
  regression tests. ADR-025 specifies the proof encoding.
- Updated the default-dispatch integration test for LK204.

## What I learned

A deterministic row hash provides an efficient candidate index. Different
rows can share a hash, so the detector also compares their entire
length-delimited typed key tuples. The collision test forces all hashes
to zero and still finds only the genuinely matching row. Exact temporal
identity requires native precision, because two nanosecond timestamps
can become equal after conversion to Python datetimes. The backend
retains the native ticks and normalizes their unit to nanoseconds.
Unsupported cells prevent complete row verification, although an
independent valid duplicate still proves leakage. Missing values use
the existing canonical null policy. Repeated test copies contribute
to the matched-row count while each distinct duplicate appears once
in the evidence sample.

## Evidence

```text
137 targeted tests passed
LK204 fast: 4 observations, max_s=0.526, GATE PASSED
LK204 full: 144 observations, max_s=0.611, GATE PASSED
702 passed in 113.12s
Total coverage: 92.27%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.537
observations=44 minimum=44
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

29 — add LK204 torture fixtures, detector documentation and benchmark
verification.
