# 46 — Worker timeouts and integrated river validation

**Stage:** 3 · **Micro-step:** 46 · **Date:** 2026-12-30
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Reproduce premature worker timeouts and audit the complete river series
using measured feature depth and the actual notebook split together.

## What changed

- Added a calendar-clock regression and replaced joblib callback timeouts
  with elapsed-time waits on dedicated reusable loky workers. Concurrent
  threads own independent workers; failed calls retire their worker.
- Added crash and concurrency tests plus `examples/river_integrated.py`,
  which repeats LK101 and LK202 on the original forecast origins and labels.
- Exported eight schema-validated reports and a measured-gap plot locally.

## What I learned

Joblib's callback used calendar time to determine task timeout. A simulated
forward adjustment reproduced premature failure. Future waits use elapsed
time, eliminating that dependency; historical timeout causes remain
unconfirmed. On all 179,499 station bins both backends reproduced the
102-step feature look-ahead lower bound. LK202 consumed it and proved the
actual 7h20m separation insufficient against the 17h10m required minimum.
Forward fill completed both checks as CLEAR, with LK202 explicitly
horizon-only. Each backend's repeated JSON was byte-identical and findings
agreed across backends. All real runs used a 300-second budget. The default
60 seconds remains insufficient for some full-series workloads.

## Evidence

```text
Red: exceeded 10.000s, elapsed 0.068856731s
11 runner tests passed; 8 full-series reports agreed
964 passed in 168.51s; coverage 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=4.366
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Performance: pandas 20.816s; polars 19.876s
```

## Next micro-step

47 — validate additional real station and availability-lag scenarios.
