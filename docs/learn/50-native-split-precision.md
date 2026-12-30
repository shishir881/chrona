# 50 — Exact split ordering and gaps

**Stage:** 3 · **Micro-step:** 50 · **Date:** 2026-12-30
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Correct the reproduced nanosecond split-order and gap defects in LK201 and
LK202 while retaining ordinary timestamp and numeric-axis behavior.

## What changed

- Both split detectors read precise native time points through the frame
  adapter. LK202 subtracts native ticks and multiplies the inferred cadence
  by horizon plus measured depth using integer arithmetic.
- Nanosecond evidence retains the exact time points and signed gap values.
  The existing units and formats apply to ordinary axes.
- Fourteen integration regressions exercise honest and reversed splits,
  equal timestamps, irregular cadence, aware datetime and duration axes,
  entity-specific gaps, missing timestamps, and measured LK101 depth.

## What I learned

A microsecond conversion can turn adjacent origins into ties and silently
weaken an embargo. With an actual 1,500 ns step and measured gap of 2,500 ns,
a two-step requirement is 3,000 ns. Both backends previously accepted that
split after rounding. Integer arithmetic proves the shortfall precisely.
The same representation preserves equality at the boundary and lets LK202
consume depth measured by LK101. An additional publication-lag reproduction
found LK103 cannot consume the exact cutoff type introduced in step 49.

## Evidence

```text
Red: 14 failed in 1.59s
Targeted green: 122 passed in 11.52s
1005 passed in 199.13s; coverage 92.05%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=2.725
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
Performance: pandas 16.395s; polars 10.400s
179499 real rows: four byte-identical integrated reports and two CLEAR split reports
```

## Next micro-step

51 — correct LK103's native time-window construction using the reproduced
hourly datetime axis offset by one nanosecond.
