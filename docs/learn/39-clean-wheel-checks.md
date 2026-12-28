# 39 — Clean wheel checks

**Stage:** 3 · **Micro-step:** 39 · **Date:** 2026-12-28
**Status:** done locally · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Verify the 0.1.0 distribution works with either supported backend installed
independently and automate the same checks in CI and release validation.

## What changed

- Added `scripts/release_smoke.py` and reused it in both workflows.
- Built a fresh wheel and installed its backend extras in two separate virtual
  environments outside the repository.
- Recorded the hosted Stage 1 benchmark result and local release validation.

## What I learned

An editable checkout and a development environment containing both frame
libraries can conceal packaging or optional-dependency faults. The smoke
script asserts the imported package comes from the active environment,
checks the version and confirms the other backend cannot be imported.
The quickstart tests a leaking feature, an honest transformation and the
chronological split detectors. The installed CLI reads a CSV and TOML,
reports CLEAR in JSON and returns exit 2 in strict mode when depth is
unmeasured. Both backend environments passed with Python 3.12.3.

The hosted nightly rerun succeeded on all three operating systems for
revision `265c46d`. This establishes hosted benchmark and performance
evidence for Stage 1. The eventual merged release revision still needs
hosted validation.

## Evidence

```text
0.1.0 pandas: LEAK, CLEAR, CLI CLEAR, strict exit 2
0.1.0 polars: LEAK, CLEAR, CLI CLEAR, strict exit 2
All checks passed!
97 files already formatted
Success: no issues found in 32 source files
960 passed in 209.66s (0:03:29)
TOTAL                                            3164    195   1280    138    92%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=6.948
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Stage 3 local implementation is complete. Merge and hosted release
validation require the next authorized turn, followed by the maintainer's
publishing procedure.
