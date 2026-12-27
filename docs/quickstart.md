# Quickstart

## Install from the source checkout

Chrona supports Python 3.11–3.13. From the repository root, install the
package with your chosen tabular backend.

=== "pandas"

    ```bash
    python -m pip install ".[pandas]"
    ```

=== "polars"

    ```bash
    python -m pip install ".[polars]"
    ```

For development, `uv sync --all-extras` installs both backends and the
development and documentation dependencies.

## Audit feature look-ahead

The example compares a feature that reads the next row with one that reads
the current observation. Select LK101 explicitly to audit this dependency.

=== "pandas"

    ```python
    import chrona
    import pandas as pd

    data = pd.DataFrame({
        "t": list(range(8)),
        "x": [float(i) for i in range(8)],
        "y": list(range(8)),
    })

    def leaking(frame):
        return frame.assign(feature=frame["x"].shift(-1))[["t", "feature"]]

    def causal(frame):
        return frame[["t", "x"]].rename(columns={"x": "feature"})

    for transform in (leaking, causal):
        report = chrona.audit(
            data, target="y", time="t",
            transform_fn=transform, detectors=["LK101"],
        )
        print(report.overall.value)
    ```

=== "polars"

    ```python
    import chrona
    import polars as pl

    data = pl.DataFrame({
        "t": list(range(8)),
        "x": [float(i) for i in range(8)],
        "y": list(range(8)),
    })

    def leaking(frame):
        return frame.select("t", pl.col("x").shift(-1).alias("feature"))

    def causal(frame):
        return frame.select("t", pl.col("x").alias("feature"))

    for transform in (leaking, causal):
        report = chrona.audit(
            data, target="y", time="t",
            transform_fn=transform, detectors=["LK101"],
        )
        print(report.overall.value)
    ```

Expected verdicts:

```text
LEAK
CLEAR
```

Inspect `report.to_text()` for the evidence and `report.to_json()` for a
machine-readable report. The transform must return its time key and any
declared entity key along with its feature columns.

## Run an audit from TOML

Create `prices.csv`:

```csv
t,y
0,10
1,11
2,12
3,13
```

Save `audit.toml` beside it:

```toml
data = "prices.csv"
target = "y"
time = "t"
detectors = ["LK201", "LK202"]

[split]
train = [0, 1]
test = [2, 3]
```

```bash
chrona run audit.toml
chrona run audit.toml --format json
```

Both selected split checks return CLEAR. LK202 assumes zero look-ahead depth
because LK101 was not selected. Adding `--strict` returns exit code 2 for
this report because depth is unmeasured. See the [CLI reference](cli.md)
for flag behavior and importing feature functions.

## Next

[Understand the verdicts and declared context](concepts.md), then choose
the [detectors](detectors/README.md) relevant to your evaluation.
