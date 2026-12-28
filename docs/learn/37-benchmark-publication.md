# 37 — Full benchmark publication

**Stage:** 3 · **Micro-step:** 37 · **Date:** 2026-12-27
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Publish the complete release benchmark, audited revision, thresholds,
per-detector metrics and every individual observation.

## What changed

- Added Git and environment provenance, gate metrics and detector summaries
  to the generated report.
- Corrected a timing-sensitive LK101 depth plan (ADR-031). The harness now
  retains both JSON payloads on a determinism mismatch.
- Published the clean-revision full report and linked validation results
  from the documentation site.

## What I learned

The first complete grid produced every expected verdict but failed
determinism on one Polars LK101 case. Twelve immediate reruns agreed.
The original differing payloads were unavailable. Two targeted tests
reproduced a related timing-dependent depth plan, so the planned number
of probes now depends on data size rather than measured worker duration.
Worker deadlines remain enforced. The correction was committed before
rerunning the complete grid to establish exact provenance. Each observation
runs two audits, validates both against report-v1, and compares canonical
JSON. The separate 20,000 by 50 check measures the dedicated runtime cap.

## Evidence

```text
Initial grid: 1872; determinism=0.9994658; GATE FAILED
Timing-regression cases: 2 failed before fix; 75 targeted tests passed
Full rerun at fdea48f: 1872 expected verdicts
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=8.776
GATE PASSED
LK101 pandas 20000 x 50: 27.947s (review flag)
LK101 polars 20000 x 50: 21.700s
960 passed in 115.47s
Total coverage: 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=3.797
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

38 — package version 0.1.0, add community files and trusted publishing,
stopping before PyPI publication.
