# 61 — When a label becomes usable

**Stage:** 3 · **Micro-step:** 61 · **Status:** expected red

## Goal

Reproduce a feature reading a label before its forecast horizon has elapsed,
and establish the exact observation at which that label becomes available.

## What changed

Five benchmark cases use origin rows and keep the original target column
in the output. Three features read the current label, a short lag, or the
label one observation before its release. Two controls use an available
label or a contemporaneous input feature alongside the unchanged target.
All shifts operate within the same entity. At horizon one, the short-lag
leak uses the current label because the preceding label is already available.

## What I learned

At prediction origin eleven with horizon seven, the label attached to row
ten arrives at seventeen. The label at row five arrives at twelve, just
too late. Row four's label arrives at eleven and is usable. Changing one
source label by 103 lets the test verify exactly which feature moves, while
also checking the feature at the same timestamp in other entities. A
change in the named output label alone supplies no evidence of a feature
dependency. The output can contain both a legitimate target and a leaking
copy under another name.

## Evidence

```text
35 passed in 7.50s
observations=10 minimum=10
GATE FAILED:
  - recall 0.000 < 0.950
```

Both backends cleared all three leaking features and both honest controls.
The targeted benchmark is intentionally red.

## Next micro-step

62 — add target-availability perturbations and record a reproducible dependency witness.
