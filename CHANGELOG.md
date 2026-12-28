# Changelog

## 0.1.0 (release preparation)

- Eight proof-based detectors covering feature look-ahead, transformer fit
  order, publication lag, temporal splits, embargo gaps, entity overlap,
  exact duplicates and cross-entity dependencies.
- pandas and polars support, with isolated user-code execution and explicit
  uncertainty and scope verdicts.
- Python audit API and TOML-driven CLI with canonical JSON, report schema
  version 1 and strict exit codes.
- Quickstart, panel example and river case study.
- Published full benchmark evidence from the audited source revision
  `fdea48f`: 1,872 observations, zero false alarms, full recall and backend
  parity, and byte-identical reports for repeated seeded audits.

See [benchmark details](docs/benchmark.md) and [scope](docs/scope.md).
