# 43 — Hosted release preflight

**Stage:** 3 · **Micro-step:** 43 · **Date:** 2026-12-29
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Confirm the exact corrected release revision passes hosted validation and
identify the remaining prerequisites for the first package publication.

## What changed

- Verified the integrated CI and nightly runs through GitHub's public API.
- Checked both package indexes, the release environments and the version tag.
- Recorded the remaining maintainer configuration in the progress tracker.

## What I learned

Both interpreter checks and all six CI jobs passed at `a716974`. The nightly
workflow passed the full benchmark and performance steps on Linux, macOS
and Windows at the same revision. GitHub's completed job timestamps showed
that macOS took about an hour despite stale browser logs suggesting hours
of additional work. Hosted results are tied to a specific commit.

The public package JSON endpoints returned 404 on both indexes, indicating
no visible published project. A pending trusted publisher does not reserve
the project name. Registration must occur through the maintainer's account.
The GitHub environment list is empty and the version tag does not exist, so
configuration must precede publishing. The release workflow already uses
OIDC identity and separate TestPyPI and PyPI environments.

## Evidence

```text
CI 52360721119: completed success (six jobs)
Nightly 52373954236: completed success (three platforms)
GitHub environments: []
v0.1.0: HTTP 404
PyPI chrona: HTTP 404
TestPyPI chrona: HTTP 404
All checks passed!
97 files already formatted
Success: no issues found in 32 source files
961 passed in 95.37s (0:01:35)
TOTAL 3164 195 1280 138 92%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=3.052
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Configure the two release environments and pending trusted publishers,
then confirm the manual release build before authorizing publication.
