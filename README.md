# Chrona

**Proof-based leakage auditing for time-series machine learning.**

Chrona audits your feature code and data splits and returns one of four
verdicts: `LEAK`, `CLEAR`, `UNDETERMINED`, or `OUT_OF_SCOPE`. A `LEAK` always
comes with reproducible evidence. Chrona never guesses and never returns
`CLEAR` by default.

> Status: **0.1.1 patch release preparation**. Version 0.1.0 is available on
> PyPI. Additional detector corrections and release validation are in progress.

## Why

A same-day feature can be mathematically almost identical to the target. A
scaler fitted before the split can leak test statistics. A split can leave no
gap for the forecast horizon. Chrona is built to prove these problems rather
than score them heuristically.

## Install from the source checkout

Python 3.11–3.13 is supported. Choose pandas or polars.

```bash
python -m pip install ".[pandas]"
# Or: python -m pip install ".[polars]"
```

For development, run `uv sync --all-extras` and `make gate`.

## Usage

```python
import chrona
import pandas as pd

data = pd.DataFrame({"t": range(8), "x": range(8), "y": range(8)})

def leaking(frame):
    return frame.assign(feature=frame["x"].shift(-1))[["t", "feature"]]

report = chrona.audit(
    data, target="y", time="t",
    transform_fn=leaking, detectors=["LK101"],
)
print(report.to_text())
print(report.overall.value)  # LEAK
```

`report.to_json()` is canonical and byte-identical for the same input and seed.

## Scope (v0.1)

| Detector | What it checks |
|---|---|
| LK101 | reproducible changes in earlier features when future rows are perturbed |
| LK102 | a stateful pipeline was fitted on train rows only |
| LK103 | publication lag is respected |
| LK201 | test timestamps are later than train timestamps |
| LK202 | the split gap covers the horizon and measured look-ahead depth |
| LK203 | entity overlap matches the declared goal |
| LK204 | no exact duplicate rows cross the split |
| LK205 | features of one entity do not read another entity's future |

Anything outside the claimed area is refused as `OUT_OF_SCOPE` with a reason.
See [`docs/scope.md`](docs/scope.md) and [`docs/contracts.md`](docs/contracts.md).
For LK101, CLEAR means the reported perturbation plan completed without a
detected dependency. Its coverage counts describe the tested boundaries.

## Documentation

Build the Material documentation site with `make docs`, or preview it with
`make docs-serve`. Start at [the documentation home](docs/index.md).

- [`docs/plan.md`](docs/plan.md) — implementation plan and stage gates
- [`docs/contracts.md`](docs/contracts.md) — fixed types and interfaces
- [`docs/decisions.md`](docs/decisions.md) — architecture decision log
- [`docs/scope.md`](docs/scope.md) — claimed area and refusals

## Validation and community

- [Full benchmark](docs/benchmark.md) and [real-data river example](docs/examples.md)
- [Changelog](CHANGELOG.md), [contributing guide](CONTRIBUTING.md), and [security policy](SECURITY.md)
- [Release procedure](docs/release.md)

## Licence

MIT. See [`LICENSE`](LICENSE).
