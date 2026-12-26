# 34 — Published report schema and text summary

**Stage:** 3 · **Micro-step:** 34 · **Date:** 2026-12-26
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Publish a machine-readable `report-v1` JSON Schema, validate every benchmark
report against it, and polish the human text report with a verdict summary.

## What changed

- Added `docs/schema/report-v1.json` as a Draft 2020-12 schema covering the
  report, finding, evidence, nested JSON values, verdict and reason enums, and
  the conditional rules for `LEAK`, `UNDETERMINED`, and `OUT_OF_SCOPE`.
- Added `summary: LEAK=n, UNDETERMINED=n, OUT_OF_SCOPE=n, CLEAR=n` to
  `AuditReport.to_text()` while keeping grouped findings, one-line evidence,
  and one-line scope.
- Made `benchmarks/run.py` validate both determinism reports per case; schema
  failures become observation errors and fail the benchmark gate.
- Added `jsonschema` as a development dependency, plus schema contract and
  benchmark-harness tests. Updated schema, contract, CLI, and decision docs.

## What I learned

A JSON Schema has to encode the contract's conditionals, not only field types.
`LEAK` requires evidence and forbids a reason, while `UNDETERMINED` and
`OUT_OF_SCOPE` require a reason. Testing the schema enums against `Verdict` and
`Reason` prevents the published artifact from silently drifting from Python.

Validating both determinism runs catches nonconforming reports before metrics
can mask them. Treating validation failures as observation errors is
deliberately noisy: the gate's `UNDETERMINED` threshold fails rather than
accepting a malformed report. Keeping the schema package-free and `jsonschema`
in the development group preserves the library's light runtime dependencies.

## Evidence

```text
targeted report/schema/harness/CLI tests: 67 passed in 4.17s
make gate: 957 passed in 174.68s, coverage 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000
determinism=1.000 max_s=7.014 observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

Micro-step 35 builds the MkDocs Material documentation site and API/CLI
reference.
