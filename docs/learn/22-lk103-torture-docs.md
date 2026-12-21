# 22 — LK103 torture fixtures and detector documentation

**Stage:** 2 · **Micro-step:** 22 · **Date:** 2026-12-21
**Status:** green · **Branch:** `stage-2/declared-context`
**Commit:** see `git log -1 -- docs/learn/22-lk103-torture-docs.md`

## Goal

Verify publication-lag proofs on awkward time axes, feature values and output
contracts, and document the detector's scope and limits.

## What changed

- Added 33 torture tests covering exact boundaries, timezone and daylight-saving
  transitions, irregular origin times, unequal cadences, categorical missing
  values, multiple declared lags, missing keys and reordered output.
- Corrected signed-infinity evidence and outside-window scalar type validation.
- Added `docs/detectors/lk103.md` and ADR-020.

## What I learned

Publication time is an elapsed-time boundary. A six-hour source delay plus a
two-step hourly horizon requires eight hours of look-back, even when wall-clock
time changes during daylight saving. The tests also found that positive and
negative infinity were encoded identically in otherwise valid LEAK evidence.
Both backends now preserve their distinct signs. An outside-window integer
changed to a numerically equal float, or a missing sentinel changed to another
type, can affect user code despite unchanged values under the shared comparator.
Rejecting these alterations preserves the proof's locality. All torture fixtures
pass, and the detector page states the sampled scope and reasons for uncertainty.

## Evidence

```text
$ make gate
555 passed in 102.71s
Total coverage: 92.62%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.197
observations=36 minimum=36
GATE PASSED: lint, types, tests, benchmark
$ python -m benchmarks.run --mode full --filter lk103
observations=288 minimum=288
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=7.760
GATE PASSED
```

## Next micro-step

23 — correct the verified LK101 dtype-only false LEAK before further detectors.
