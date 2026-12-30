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

## Real two-station feature and availability validation

With both dataframe extras installed, use the station-594 and station-665
CSV files in their original NPT format. The example bins finite numeric
readings on a common ten-minute axis, applies the original notebook's
0.3–20 m range to station 594, and leaves station 665's finite levels
unmasked because no station-specific validity range was supplied.

```bash
python examples/real_station_panel.py --station-594 /path/to/594.csv \
  --station-665 /path/to/665.csv --output local-results/real-station-panel
```

The example selects the first and last disjoint complete seven-day windows
with an extra observed bin for the next-step label. Each has 1,008 origins
per station. The declared cross-station features and holdout splits are
controlled scenarios on real measured values; the original station-594
notebook was univariate. The separate second-station gap scenario compares
linear interpolation and forward fill on an actual missing interval.

The supplied station spreadsheet describes ten-minute instantaneous water
levels. The CSVs contain observation timestamps and levels, with no receipt
or release timestamp; the scanned station inventory provides published year
ranges rather than per-observation availability times. The publication tests
therefore declare a completed-bin policy: a left-labelled ten-minute mean
becomes available at bin end, assuming no additional delivery delay. The
actual sensor publication latency remains unknown. The no-schedule scenario
checks whether LK103 explicitly refuses to infer it. The supplementary
station-665 bin-timing case selects a complete 96-origin window containing a
real observation recorded after its bin-start timestamp, and positions the
witness at the first sampled quantile.

Output files include the aligned overlapping grid, both panel windows with
feature columns, second-station gap and bin-timing CSVs, source fingerprints,
scenario summaries and repeated canonical audit reports. Polars frames are
constructed from native scalar lists so the example needs no optional Arrow
conversion dependency.

### Results on the supplied CSVs

Station 665 has 312,837 raw readings and 372,111 ten-minute bins, of which
59,610 lack a finite measurement. The common period contains 179,499 bins
and 159,717 with valid measurements for both stations. The selected windows
are June 30–July 7, 2022, and October 21–28, 2025 (NPT).

| Scenario | Findings on both windows and backends |
|---|---|
| Next-timestamp peer | LK205 LEAK |
| Same-timestamp peer | LK103 LEAK; LK205 CLEAR |
| Previous completed peer bin | LK103 CLEAR; LK205 CLEAR |
| Shared stations under unseen-station goal | LK203 LEAK |
| Shared stations under future-time goal | LK203 CLEAR |
| Held-out station calibration | LK203 CLEAR; LK205 LEAK |
| Train-only station calibration | LK203 CLEAR; LK205 CLEAR |
| Target rows, 30-minute horizon, 10-minute shift | LK103 LEAK |
| Target rows, 30-minute horizon, 40-minute shift | LK103 CLEAR |
| Unknown availability schedule | LK103 UNDETERMINED (`lag_unresolvable`) |

The station-665 gap on September 16, 2020, at 04:20 NPT yielded LK101 LEAK
for interpolation and CLEAR for forward fill. A different real bin labelled
November 6, 2022, 13:50 NPT contains observations of 1.99300098419 m at
13:50:00 and 2.00700092316 m at 13:56:34. Its complete mean is
2.0000009536750003 m, so the original bin-start prediction precedes one of
its contributing measurements by 6 minutes 34 seconds. LK103 proved LEAK
at that exact origin under the declared completed-bin rule. Using the
previous complete bin returned CLEAR.

Supplementary LK204 checks copied the first actual training row of each
panel verbatim to a distinct test position. All injected duplicates were
proved LEAK; their original panel splits were CLEAR. To reproduce the
single-backend check on an exported panel:

```python
import pandas as pd
import chrona

frame = pd.read_csv("local-results/real-station-panel/early-panel.csv", parse_dates=["t"],
                    dtype={"station": str}, float_precision="round_trip")[["station", "t", "level", "y"]]
train = list(range(1008))
test = list(range(1008, 2016))
with_duplicate = pd.concat([frame, frame.iloc[[train[0]]]], ignore_index=True)
report = chrona.audit(with_duplicate, target="y", time="t", entity="station",
                      split=(train, [*test, len(frame)]), detectors=["LK204"])
print(report.to_json())
```

All 112 reports (including the supplementary duplicate controls) passed the
report-v1 schema and canonical round-trip. Their 56 within-backend repeat
pairs were byte-identical; all 28 cross-backend scenario pairs agreed in
findings, evidence and scope except the backend field. The eight
UNDETERMINED results are the intentional unknown publication schedule
cases. The longest of these audits took 4.621 seconds.

### Full-series runtime after native comparison improvements

The step-48 native comparison paths (ADR-033) retain the same proof and
perturbation schedule. Repeating the integrated station-594 audit at 60
seconds with the earlier exported CSV yielded the following observed
elapsed times, in seconds. The earlier runs used a 300-second audit budget.

| Backend and feature | Earlier runs | Optimized runs at 60s |
|---|---|---|
| pandas interpolation | 238.993, 233.724 | 35.021, 31.163 |
| pandas forward fill | 109.028, 113.256 | 13.369, 13.512 |
| Polars interpolation | 123.133, 126.477 | 27.745, 25.879 |
| Polars forward fill | 55.812, 55.949 | 10.554, 11.263 |

Each optimized run reproduced the earlier findings and evidence, including
102 steps of measured look-ahead depth and the 17h10m lower-bound embargo.
Within each backend, repeated canonical JSON was identical. In addition,
LK101 on the complete station-665 grid of 372,111 bins returned CLEAR for
bounded forward fill (pandas 27.729 s, Polars 19.380 s) and LEAK with depth
one for a deliberately constructed next-row feature (pandas 20.601 s,
Polars 16.017 s). Both used the default budget. These are observed times
for the supplied data; other transforms and workloads may need more time.
