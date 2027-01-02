# 62 — Prove that a feature used an unavailable label

**Stage:** 3 · **Micro-step:** 62 · **Date:** 2027-01-02
**Branch:** `stage-3/release`

## Goal

Catch features that access a target before the prediction can use it, while
allowing the target itself to accompany the features in a transform output.

## What changed

After completing its future-row checks, LK101 changes a single label and
replays the transform in the worker. It examines feature outputs from that
label row through the last observation before availability. A second run on
the triggering input must reproduce the output. The witness records the
entity, label, feature, prediction origin and availability boundary. Explicit
positions also describe a boundary outside the supplied timestamps.

## What I learned

Changing a label on an origin row can expose leakage even when the feature
only reads earlier rows. At horizon seven, the previous row's label is still
six observations away from availability. At lag seven the same comparison
reaches equality and the feature may use the label. Publication delay already
contributes to the horizon in the split audit. Treating that delay as
additional future-row depth would require an unnecessarily large embargo.

The detector aligns by key before comparing, so a transform may reorder
its output. It verifies label passthrough against the corresponding input
on both runs. The coverage counts show how many label positions received a
probe. Conditional dependencies may require other positions or perturbations.

## Evidence

```text
observations=10 minimum=10
GATE PASSED
```

## Next micro-step

63 — add sparse missing-origin and panel-budget red regressions.
