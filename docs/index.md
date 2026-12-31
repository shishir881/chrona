# Audit your time-series evaluation for leakage

Chrona audits feature transformations, fitted transformers and train/test
splits for leakage in supervised time-series machine learning. A proven leak
comes with reproducible evidence identifying the offending dependency or
split.

[Start with the quickstart](quickstart.md){ .md-button .md-button--primary }
[Run the examples](examples.md){ .md-button }
[Explore the eight detectors](detectors/README.md){ .md-button }

## What Chrona checks

| Feature and preprocessing checks | Evaluation split checks |
|---|---|
| [LK101 — Future values in feature code](detectors/lk101.md) | [LK201 — Temporal order](detectors/lk201.md) |
| [LK102 — Transformer fit order](detectors/lk102.md) | [LK202 — Gap and embargo](detectors/lk202.md) |
| [LK103 — Publication lag](detectors/lk103.md) | [LK203 — Entity overlap](detectors/lk203.md) |
| [LK205 — Cross-entity dependencies](detectors/lk205.md) | [LK204 — Exact duplicate rows](detectors/lk204.md) |

Every finding is one of `LEAK`, `CLEAR`, `UNDETERMINED`, or
`OUT_OF_SCOPE`. Learn how to interpret these findings in [Concepts](concepts.md).

## Use Python or the CLI

The Python API accepts pandas or polars data and the declared evaluation
context. The TOML-driven CLI loads a dataset and calls that same API, with
canonical JSON reports and exit codes suitable for automated checks.

- [Python API reference](api.md)
- [CLI configuration and exit codes](cli.md)
- [Report JSON schema](schema/README.md)

Chrona v0.1 is under development. All eight detectors are implemented and
validated locally. See [scope and limits](scope.md) and the
[recorded benchmark results](validation.md) for the current claim and evidence.
