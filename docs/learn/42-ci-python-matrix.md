# 42 — CI Python matrix

**Stage:** 3 · **Micro-step:** 42 · **Date:** 2026-12-28
**Status:** green locally · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Ensure the release checks actually use the Python versions declared by the
GitHub Actions workflows and detect a mismatch before running tests.

## What changed

- Set `UV_PYTHON` to the declared interpreter in the CI, nightly and release
  workflows, with each CI test job overriding it from the matrix.
- Made `setup-python` read the same value and added a version assertion before
  the test matrix invokes `make test`.
- Retained the local development interpreter pin and all gate thresholds.

## What I learned

The `.python-version` file tells uv to select Python 3.12, which overrode
the versions installed by `setup-python`. Both hosted test logs showed
3.12.16. An explicit `UV_PYTHON` applies across uv commands, including
environment creation, synchronization and test execution. The version
assertion catches a mismatch before the full suite runs. Both fresh local
environments used the requested version.

The first 3.11 gate had one LK101 honest-control failure returning
UNDETERMINED. An isolated audit returned CLEAR, and the full gate retry
passed. Its original failure reason remains unconfirmed.

## Evidence

```text
Original hosted runs: Python 3.12.16 in both matrix jobs
3.11.18 / 3.13.18: interpreter assertions passed
First 3.11: 1 failed, 960 passed in 231.68s
3.13: 961 passed in 183.16s
All checks passed!
97 files already formatted
Success: no issues found in 32 source files
3.11: 961 passed in 200.82s
TOTAL 3164 195 1280 138 92%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=6.658
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Integrate the locally verified corrections and verify hosted CI and nightly
benchmarks on the corrected revision.
