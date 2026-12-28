# 40 — Hosted release validation

**Stage:** 3 · **Micro-step:** 40 · **Date:** 2026-12-28
**Status:** red · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Verify the hosted checks on the integrated release revision and identify any
remaining failures before proceeding with the maintainer's release procedure.

## What changed

- Confirmed remote `main` is at `081d819`, the completed Stage 3 revision.
- Retrieved the CI workflow run, job results and failure annotations through
  the public GitHub API.
- Collected 960 tests from a fresh archive on Python 3.12.3 and ran the
  local documentation tests.

## What I learned

The merged revision passed lint and types, benchmarks, performance and both
independent wheel installations. Both hosted Python test jobs failed at
`make test`. Their public annotations report only exit code 2, and detailed
logs require authentication. The targeted documentation suite reproduced a
concrete failure: Step 39's committed note exceeds the enforced 300-word
limit. This could explain both hosted failures. The actual hosted test output
remains unverified. The next step must shorten that note while preserving its
evidence and run the gate without changing thresholds.

The latest successful nightly still refers to Stage 1, so the integrated
release revision needs its own three-platform benchmark run.

## Evidence

```text
main: 081d8192a579c7d6b3f9e0c2a099744e49f874e6
CI 52299703539: failure
Lint and types: success
Benchmark gate (fast): success
Clean install (pandas only): success
Clean install (polars only): success
Test (py3.11): failure
Test (py3.13): failure
Process completed with exit code 2.
960 tests collected in 4.90s
AssertionError: 39-clean-wheel-checks.md: 308 words (expected 200-300)
1 failed, 3 passed in 0.65s
```

## Next micro-step

Shorten the Step 39 note to satisfy its existing word-count test, then run
the full gate before repeating hosted validation.
