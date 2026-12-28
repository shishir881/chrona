# 38 — Release packaging and trusted publishing

**Stage:** 3 · **Micro-step:** 38 · **Date:** 2026-12-28
**Status:** done locally · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Prepare version 0.1.0 and its release procedure, with distribution checks
and a protected path from the test package index to production.

## What changed

- Updated package metadata, fallback version, lockfile and repository URLs.
- Added community documentation, issue forms and the release workflow.
- Documented trusted-publisher registration, tag validation and environment
  approvals in the release guide.

## What I learned

Trusted publishing uses a short-lived OIDC identity scoped to a publishing
job. The workflow builds a single set of distributions, checks the metadata,
and stores the files as artifacts. A version-tag push can publish to TestPyPI,
then the clean-install matrix retrieves and compares the uploaded wheel with
the original bytes. Each environment installs one backend and exercises
the audit and CLI. Production publication depends on those checks and its
environment approval. Manual dispatch exercises the build path.

The locked environment accepted the version-only lockfile change with
`uv sync --all-extras --locked --offline`. Twine was downloaded for local
validation. The wheel contains the package, license and CLI entry point.
Both backend audit snippets passed in the development environment.
Actual isolated installations belong to step 39. Hosted execution and
publisher registration remain outstanding.

## Evidence

```text
Checking dist/chrona-0.1.0-py3-none-any.whl: PASSED
Checking dist/chrona-0.1.0.tar.gz: PASSED
All checks passed!
96 files already formatted
Success: no issues found in 32 source files
960 passed in 210.37s (0:03:30)
TOTAL                                            3164    195   1280    138    92%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.685
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Step 39 verifies the built wheel in fresh pandas-only and polars-only environments.
