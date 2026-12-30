# 47 — Real station panels and observation availability

**Stage:** 3 · **Micro-step:** 47 · **Date:** 2026-12-30
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Exercise real station panels, feature timing and evaluation goals with
explicit leaking and honest controls.

## What changed

- Added `examples/real_station_panel.py` for resampling station 594 and 665,
  selecting two complete seven-day windows and repeating scenario audits.
- Audited peer features, holdout calibration, origin and target publication
  lags, unknown schedule and a real second-station gap and bin-timing case.
- Supplemented these with exact copied-row controls. Native Polars frame
  creation avoids the optional Arrow dependency exposed on initial replay.

## What I learned

The original notebook is univariate. Peer and holdout scenarios use real
measurements with explicitly constructed feature dependencies. The CSVs
and supplied metadata do not establish delivery times. A declared
completed-bin policy distinguishes observations in a ten-minute aggregate
from when that complete aggregate becomes available. Station 665's 13:50
bin on November 6, 2022, contains a second measurement at 13:56:34.
Using its completed mean at 13:50 provably accesses later information;
LK103 found that exact origin and the previous-bin control passed.
Same-time peers pass LK205 but violate the declared availability policy.
Disjoint station IDs satisfy LK203 while held-out calibration can leak
through LK205. The unknown schedule explicitly remains inconclusive.

## Evidence

```text
179499 overlapping bins; 159717 complete pairs
112 valid reports; 56 identical repeat pairs; 28 backend pairs agree
56 LEAK / 80 CLEAR / 8 intentional UNDETERMINED findings
Initial gate interrupted (exit 143); retry completed
964 passed in 162.26s; coverage 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.117
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

48 — investigate full-series runtime and configurable budget experience.
