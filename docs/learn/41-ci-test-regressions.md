# 41 — CI test regressions

**Stage:** 3 · **Micro-step:** 41 · **Date:** 2026-12-28
**Status:** green locally · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Correct the two locally reproduced failures that could explain the hosted
release test failures, then verify the entire gate.

## What changed

- Shortened the Step 39 learning note while preserving its recorded evidence.
- Updated the CLI help test to compare text after Click removes ANSI styling.
- Parameterized the help test for interactive and GitHub Actions environments.
- Linked the hosted validation and correction notes from the learning index.

## What I learned

Rich detects GitHub Actions and can force styled output even when a test
captures the command's output. Escape sequences can appear between the dashes
and the name of a command-line option. The visible text remains correct, but
an assertion searching the raw output for a contiguous option name fails.
Click already provides a utility to remove these sequences. Applying it to
captured help preserves the assertion about which options are documented.

The note length limit serves a separate documentation contract. Removing
redundant prose restores compliance and retains the actual validation output.
The maintainer supplied both hosted logs and confirmed the two failures.
Both jobs ran Python 3.12.16 despite their matrix labels, revealing a separate
interpreter selection issue.

## Evidence

```text
CI=true GITHUB_ACTIONS=true: 2 failed, 25 passed
After correction: 28 passed in 1.81s
All checks passed!
97 files already formatted
Success: no issues found in 32 source files
961 passed in 200.79s (0:03:20)
TOTAL 3164 195 1280 138 92%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.244
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Documentation built in 7.49 seconds
```

## Next micro-step

Correct CI interpreter selection in step 42 before repeating hosted validation.
