# Chrona

**Proof-based leakage auditing for time-series machine learning.**

Chrona audits your feature code and data splits and returns one of four
verdicts: `LEAK`, `CLEAR`, `UNDETERMINED`, or `OUT_OF_SCOPE`. A `LEAK` always
comes with reproducible evidence. Chrona never guesses and never returns
`CLEAR` by default.

> Status: **Stage 3 in progress**. All eight v0.1 detectors and the TOML CLI
> are implemented and validated locally.

## Why

A same-day feature can be mathematically almost identical to the target. A
scaler fitted before the split can leak test statistics. A split can leave no
gap for the forecast horizon. Chrona is built to prove these problems rather
than score them heuristically.

## Install (development)

```bash
uv sync --all-extras
make gate
```

## Usage

```python
import chrona

report = chrona.audit(
    df,
    target="y",
    time="timestamp",
    entity="symbol",          # optional
    horizon=1,
    goal="future_time",
    split=chrona.SplitIndices(train=train_rows, test=test_rows),
    transform_fn=build_features,   # optional; audited in isolation
)
print(report.to_text())
print(report.overall)          # LEAK / CLEAR / UNDETERMINED / OUT_OF_SCOPE
raise SystemExit(report.exit_code(strict=True))
```

`report.to_json()` is canonical and byte-identical for the same input and seed.

## Scope (v0.1)

| Detector | What it proves |
|---|---|
| LK101 | feature code does not read rows after the cutoff |
| LK102 | a stateful pipeline was fitted on train rows only |
| LK103 | publication lag is respected |
| LK201 | test timestamps are later than train timestamps |
| LK202 | the split gap covers the horizon and measured look-ahead depth |
| LK203 | entity overlap matches the declared goal |
| LK204 | no exact duplicate rows cross the split |
| LK205 | features of one entity do not read another entity's future |

Anything outside the claimed area is refused as `OUT_OF_SCOPE` with a reason.
See [`docs/scope.md`](docs/scope.md) and [`docs/contracts.md`](docs/contracts.md).

## Documentation

Build the Material documentation site with `make docs`, or preview it with
`make docs-serve`. Start at [the documentation home](docs/index.md).

- [`docs/plan.md`](docs/plan.md) — implementation plan and stage gates
- [`docs/contracts.md`](docs/contracts.md) — fixed types and interfaces
- [`docs/decisions.md`](docs/decisions.md) — architecture decision log
- [`docs/scope.md`](docs/scope.md) — claimed area and refusals

## Licence

MIT. See [`LICENSE`](LICENSE).
