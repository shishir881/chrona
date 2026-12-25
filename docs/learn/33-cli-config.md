# 33 — TOML-driven CLI and strict exit codes

**Stage:** 3 · **Micro-step:** 33 · **Date:** 2026-12-25
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Replace the stub with a real `chrona run audit.toml` command, define the TOML
data/callable contract, and make exit codes reliable for CI.

## What changed

- Added `config.py` for strict TOML validation, `module:attribute` imports,
  config-relative data paths, split/lag tables, and CLI overrides.
- Added `backends/io.py` for CSV, TSV, and Parquet loading through pandas or
  polars, keeping framework imports inside the backend layer. CSV/TSV string
  time columns are parsed as UTC ISO-8601 when every value parses.
- Replaced the CLI stub with `--format`, `--strict`, `--seed`, and `--budget`,
  plus a custom Typer group mapping Click usage errors to exit 3.
- Updated `AuditReport.exit_code(strict=True)` to return 2 for any non-CLEAR
  report or `depth_measured=false`, while LEAK remains exit 1.
- Added CLI/config tests, `docs/cli.md`, and ADR-029.

## What I learned

TOML cannot encode callables; import strings define the boundary:
`transform_fn` resolves to a callable, `pipeline` to a fitted transformer or
zero-argument factory. Backend-only loading preserves the pandas-or-polars
installation promise.

Strict mode has two failure conditions. UNDETERMINED and OUT_OF_SCOPE fail
CI, but so does a CLEAR report whose scope says `depth_measured=false`:
LK202 may assume depth zero (ADR-004). LEAK still takes precedence.

## Evidence

```text
targeted CLI/config/contract tests: 93 passed in 1.68s
manual console: leak exit=1, strict JSON leak exit=1, --bogus exit=3
make gate: 935 passed in 223.00s, coverage 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=7.916 observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Micro-step 34 polishes the text report and publishes and validates the
`report-v1` JSON Schema.
