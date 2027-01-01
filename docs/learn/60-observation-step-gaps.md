# 60 — Measure the embargo in observations

**Stage:** 3 · **Micro-step:** 60 · **Date:** 2027-01-01
**Branch:** `stage-3/release`

## Goal

Detect the four-observation business-day and irregular gaps from step 59
while preserving the honest boundary at exactly five observations.

## What changed

LK202 orders the distinct timestamps in the supplied series and compares
the positions of the training and test boundaries. Rows outside the split
still contribute observations. The evidence includes the signed observation
distance and retains elapsed durations and native timestamp precision.
Repeated local hours across a daylight-saving transition are compared by
their physical instants.

## What I learned

A depth of three observations can span different durations across stations.
LK101 now passes each measured entity depth to LK202. For pooled training
the latest depth-adjusted endpoint determines where the pooled horizon
starts. An earlier training row can therefore determine the required embargo.
If the measured lower bound reaches into testing, the timestamps establish
a violation. An inconclusive depth still prevents clearance when the gap
meets that lower bound.

Two older fixtures had used elapsed time to make one entity an honest
control. Adding an unassigned observation restored that control under the
new definition while preserving the test-only entity and nanosecond
witnesses those fixtures were designed to exercise.

## Evidence

The targeted full grid covers the four observation-gap recipes on both
backends, including hourly and daily axes and multi-entity panels.

```text
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=0.300
observations=288 minimum=288
```

## Next micro-step

61 — add target-availability regressions with label-passthrough controls.
