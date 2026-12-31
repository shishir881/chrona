# 53 — Patch release preparation

**Stage:** 3 · **Micro-step:** 53 · **Date:** 2026-12-31
**Status:** local preparation complete; hosted validation blocked · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Prepare the 0.1.1 patch distributions and validate the hosted revision.

## What changed

- Synchronized the package version and lockfile at 0.1.1.
- Updated the changelog, release procedure and benchmark documentation using
  the verified clean revision `decf7da`.
- Built the wheel and source distribution and checked independent backend
  environments.

## What I learned

The full grid retains its original audited revision, which predates
the version bump. Both new distributions passed checks, and the installed
API and CLI smoke tests confirmed the patch version. Public PyPI metadata confirms 0.1.0 is published, and the
tag-triggered release workflow completed successfully. Current hosted CI
requires an authenticated push and a workflow dispatch or pull request.
The local git push preflight could not authenticate, so hosted validation
of the patch remains pending. Resume once GitHub authentication is available.

## Evidence

```text
Updated chrona v0.1.0 -> v0.1.1
chrona-0.1.1-py3-none-any.whl: PASSED
chrona-0.1.1.tar.gz: PASSED
0.1.1 pandas: LEAK, CLEAR, CLI CLEAR, strict exit 2
0.1.1 polars: LEAK, CLEAR, CLI CLEAR, strict exit 2
All checks passed!
101 files already formatted
Success: no issues found in 32 source files
1030 passed in 211.87s (0:03:31)
Total coverage: 92.17%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.431
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
LK101 pandas 20000 x 50: 17.392s
LK101 polars 20000 x 50: 16.700s
GitHub push preflight: could not read Username
```

## Next micro-step

Resume step 53 with hosted validation of the prepared patch revision.
