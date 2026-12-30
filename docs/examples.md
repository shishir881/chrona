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

### Full station workflow and report exports

With both dataframe extras installed, the real-data validation example
reproduces the original notebook's linear interpolation, continuous chunks
longer than 36 rows, chronological 90/10 chunk split and train-only MinMax
scaler. It also compares forward fill and deliberate leaking controls, and
attempts LK101 on the complete resampled series with a 60-second budget.

```bash
python examples/river_validation.py --csv /path/to/station.csv \
  --output local-results/station-594/full-validation
```

The output directory contains `processed-full.csv` (both fills, chunk and
partition assignments, normalized levels, forecast origins and next-step
levels), `preprocessing-summary.json`, `scenario-summary.csv`, and canonical
JSON and human-readable text reports for each backend and scenario. The
original split is based on eligible forecast origins; the scaler audit uses
all included levels, matching the notebook's fit inputs. LK202 in the split
scenario checks the horizon alone because there is no measured depth in
that report. The complete-series LK101 run uses the ordinary sampled cutoffs,
whereas the selected gap window intentionally puts a real missing reading
at one cutoff. These are separate audit inputs.

On the supplied station-594 CSV, 179,499 bins become 58 retained chunks,
52 for training and six for testing. The resulting 117,024 train origins
and 52,731 test origins are separated by 7 hours 20 minutes. Both backends
confirmed the train-only scaler, chronological order, horizon-only gap and
exact-duplicate check as CLEAR. Both detected the intentionally all-data
fitted scaler and reversed split as LEAK.

The full pandas interpolation audit also proved a leak at
`2024-02-21T13:40:00` with cutoff `2024-02-21T14:50:00`. The actual next
observed reading was at `2024-02-22T06:40:00`. Linear interpolation with
`limit=6` can fill the first six values in a longer missing interval using
that later reading. The audit's depth measurement timed out; the proven
feature dependency remains LEAK. At the default budget the full pandas
forward-fill and Polars interpolation runs returned UNDETERMINED with
`code_timeout`, while the Polars forward-fill audit completed as CLEAR.
The full-scale timeouts require further investigation. The selected real
gap window reported LEAK and CLEAR respectively on both backends.

A retry with `--budget 180` for the full Polars interpolation scenario
reproduced the same affected timestamp and cutoff and measured a depth
lower bound of 102 ten-minute intervals (17 hours). The full pandas
forward-fill retry remained UNDETERMINED, reporting a worker timeout.
The complete-series budget and backend repeatability are open validation
issues. A combined LK101/LK202 replay with the actual split is also pending.

A supplementary audit selected the first isolated short gap after the
first test chunk started. Every row of the selected 96-row window
(2024-11-12 23:10 to 2024-11-13 15:00 NPT) belongs to the held-out test
partition; the missing observation is an eligible forecast origin.
Both backends proved LEAK at `2024-11-13T07:00:00` for interpolation and
CLEAR for forward fill. The interpolation uses the 07:10 reading, and
LK101 measured a one-step depth lower bound. This demonstrates leakage in
an actual held-out evaluation period.

### Integrated feature-depth and gap replay

Run `examples/river_integrated.py` against `processed-full.csv` from the
previous example. It preserves the original 117,024 training and 52,731
held-out forecast origins, the resampled observed levels, and the notebook's
next-level labels. Each report runs LK101 before LK202 in the same audit.

```bash
python examples/river_integrated.py \
  --processed local-results/station-594/full-validation/processed-full.csv \
  --output local-results/station-594/integrated-validation \
  --budget 300 --repeats 2
```

The script exports each run's canonical JSON and readable text and records
elapsed time, verdicts, depth and within-backend byte equality in `summary.json`.
The explicit 300-second audit budget accommodates the 179,499-row series;
the benchmark's release thresholds are unchanged.

After the elapsed-time worker correction (ADR-032), all eight runs completed
with the 300-second budget. Each repeated report was byte-identical within
its backend. The two backends' findings and evidence also agreed exactly.

| Transform | LK101 | LK202 | Elapsed pandas (s) | Elapsed Polars (s) |
|---|---|---|---|---|
| Linear interpolation | LEAK | LEAK | 238.993, 233.724 | 123.133, 126.477 |
| Forward fill | CLEAR | CLEAR | 109.028, 113.256 | 55.812, 55.949 |

The leaking reports recorded a 102-step depth lower bound. From the last
train origin at 2024-11-02 20:20 to the first test origin at 2024-11-03 03:40,
the measured gap is 7h20m. LK202 proved it is shorter than the required
17h10m lower bound (103 ten-minute steps, including the one-step horizon).
For forward fill, LK101 compared 861,597 rows across all nine trials;
LK202's CLEAR remains explicitly horizon-only because look-ahead depth
was unmeasured. The full-series elapsed times justify the explicit budget;
the 20,000 × 50 release performance check is a separate workload.
