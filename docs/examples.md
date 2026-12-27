# Examples

Run these examples from a Chrona source checkout after installing the pandas
or polars extra. Each example selects the detector whose required context
is available and prints the actual report, including evidence for a leak.

## Quickstart notebook

Open `examples/quickstart.ipynb` in a Jupyter-compatible editor. Set
`BACKEND` to `"pandas"` or `"polars"` and run the cells in order.

The notebook demonstrates a future feature and its causal control (LK101),
then compares an all-data fitted scaler with a train-only scaler (LK102).
It finishes with the canonical JSON report and strict exit-code behavior.

## Multi-entity panel

```bash
python examples/panel_demo.py --backend pandas
python examples/panel_demo.py --backend polars
```

The two-station example checks future peer values versus contemporaneous
peer values (LK205). It also tests the unseen-station goal with shared station
IDs versus a disjoint holdout (LK203).

| Case | Detector | Expected verdict |
|---|---|---|
| Future peer feature | LK205 | LEAK |
| Current peer feature | LK205 | CLEAR |
| Shared stations for an unseen-station goal | LK203 | LEAK |
| Entire station held out | LK203 | CLEAR |

## Kamala river preprocessing case study

The workflow reproduces the tabular preprocessing boundary in the Kamala River water-level prediction notebook,
which aggregates readings onto a 10-minute grid, treats levels outside
0.3–20 m as outliers, interpolates short gaps, and uses 36 observations of
history to predict the next water level.

The tabular audit focuses on preprocessing before sequence construction.
Linear interpolation uses the observation on the far side of a missing
interval. A feature at a prediction origin inside that interval can therefore
depend on an observation that has not arrived yet. Bounded forward filling
uses the last observed level and leaves longer outages partially missing.

### Reproducible synthetic demonstration

```bash
python examples/river_case_study.py --backend pandas
python examples/river_case_study.py --backend polars
```

The synthetic series contains 96 ten-minute observations and a two-step
gap starting at 07:50 on 2024-07-01. Both backends return LK101 LEAK for
linear interpolation and CLEAR for bounded forward filling. The verified
interpolation witness has cutoff and affected timestamp
`2024-07-01T07:50:00`, mode `noise` and a measured depth lower bound of two
steps (20 minutes). This is synthetic evidence.

### Run on a local station CSV

The script can also read a CSV from the original notebook's format with
columns `dateTime (NPT)` and `value (m)`.

```bash
python examples/river_case_study.py --backend pandas --csv /path/to/station.csv
python examples/river_case_study.py --backend polars --csv /path/to/station.csv
```

It averages observations in local NPT ten-minute bins, masks implausible
levels, and selects the first isolated short gap in an otherwise observed 96-row
window. The gap is deliberately placed at the median LK101 cutoff so the
audit tests the interpolation boundary. All raw data remains local.
The script prints the actual verdict from the supplied window.

### Verified station-594 results

The locally supplied station-594 water-level CSV contains 176,626 raw rows.
After ten-minute resampling, it contains 179,499 bins between
2022-06-08 08:40 and 2025-11-05 21:00 (NPT), with 7,934 missing or masked
bins. The full resampled grid matched the notebook's pandas preprocessing
within floating-point tolerance.

The audit itself used the selected 96-row window from 2022-09-19 18:00
through 2022-09-20 09:50 (NPT), with one missing observation.

| Feature preprocessing | pandas | polars |
|---|---|---|
| Linear interpolation, limit 6 | LEAK | LEAK |
| Causal forward fill, limit 6 | CLEAR | CLEAR |

Both backends produced the same triggering cutoff and affected timestamp,
`2022-09-20T01:50:00`, with mode `noise`, trial seed 3 and a measured
depth lower bound of one ten-minute step. The audit proves a dependency
in the reproduced preprocessing on this selected window. The full raw
file is not included in the repository.

Source file: `594 Water Level Inst from 2022-01-01 to 2026-06-15.csv`.
Its SHA-256 fingerprint is
`8a35f021d8fa53ae7487f197de4ab0119a5c639f3327d404a5f92b162a2bec3a`.

The case study audits the gap-filling feature transform. The original
notebook's 3-D LSTM windows and model training are outside Chrona v0.1's
tabular claim. The example does not establish forecast accuracy or the
absence of every leakage mechanism in the original project.
