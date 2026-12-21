# 21 — LK103 unpublished-window perturbation proof

**Stage:** 2 · **Micro-step:** 21 · **Date:** 2026-12-21
**Status:** green · **Branch:** `stage-2/declared-context`
**Commit:** see `git log -1 -- docs/learn/21-lk103-detector.md`

## Goal

Prove dependence on data unavailable at the prediction origin using a
reproducible, isolated perturbation.

## What changed

- Registered LK103, added bounded row alterations and shared output validation.
- Implemented explicit row semantics, regular target cadence, sampled windows,
  repeated triggering trials and evidence. Identical panel windows share reruns.
- Added 39 core tests and ADR-019. Dtype-changing alterations are rejected.

## What I learned

For a target timestamp of 18:00 and horizon three hourly steps, the forecast
origin is 15:00. A six-hour publication delay makes observations strictly
after 09:00 through 18:00 unavailable. The target leak changed its feature from
12.0 to -7.909684411181914 when that window was perturbed. The boundary at
09:00 is usable. A dtype-only pandas regression initially falsely reported
LEAK because missing values converted integer input to float. Requiring the
original dtype and unchanged outside-window values fixed it on both backends.
The same defect was independently reproduced in LK101; step 23 tracks its
correction before further detectors.

## Evidence

```text
$ make gate
522 passed in 101.07s
Total coverage: 92.45%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.580
observations=36 minimum=36
GATE PASSED: lint, types, tests, benchmark
$ python -m benchmarks.run --mode full --filter lk103
observations=288 minimum=288
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.550
GATE PASSED
```

## Next micro-step

22 — LK103 torture fixtures, detector documentation and benchmark verification.
