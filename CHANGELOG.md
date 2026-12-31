# Changelog

## 0.1.1 (release preparation)

- Preserve native nanosecond timestamp keys, cutoff windows, feature
  comparisons, split ordering and embargo-gap calculations in LK101,
  LK201 and LK202, including exact temporal evidence.
- Correct LK103 publication-window precision, repeated-output validation
  and temporal source guards. Reject publication delays that cannot be
  represented exactly at the supported whole-microsecond resolution.
- Use elapsed-time waits for isolated worker deadlines and accelerate
  native numeric and temporal comparisons in LK101.
- Validate integrated audits on real river-station data, including
  interpolation, causal filling, publication timing and cross-entity
  dependencies.
- Refresh the [full benchmark evidence](docs/benchmark.md) from clean source
  revision `decf7da`: 1,872 observations, zero false alarms, full recall,
  backend parity and determinism.

## 0.1.0 (released)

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
