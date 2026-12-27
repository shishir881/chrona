# 35 — MkDocs Material documentation site

**Stage:** 3 · **Micro-step:** 35 · **Date:** 2026-12-27
**Status:** done · **Branch:** `stage-3/release`
**Commit:** this commit

## Goal

Make Chrona's existing detector and release contracts navigable as a
documentation site with runnable quickstarts and an API reference.

## What changed

- Added Material navigation, search, code blocks and source-generated API
  reference via the existing documentation extras.
- Added home, pandas/polars quickstart, concepts, validation and FAQ pages.
  Linked the eight detector references, CLI, report schema and learning notes.
- Added strict build and local preview Make targets, refreshed the README
  status and clarified the audit docstring and experimental array scope.

## What I learned

Documentation should match what the implementation can prove. The strict
CLI example therefore distinguishes a CLEAR horizon-only split result
from strict exit code 2 when look-ahead depth is unmeasured. A generated
API reference keeps the public signature synchronized with the code.
The site publishes the exact JSON Schema alongside its explanation. Learning
notes remain available through the site index. The validation page records an
identified local benchmark result without implying hosted verification
or anticipating the dedicated release benchmark publication.

## Evidence

```text
Documentation built in 3.54 seconds
17 primary pages and local link targets verified; schema byte-identical
pandas quickstart: LEAK, CLEAR
polars quickstart: LEAK, CLEAR
pandas CLI quickstart: CLEAR, exit 0; strict exit 2
polars CLI quickstart: CLEAR, exit 0; strict exit 2
957 passed in 187.73s
Total coverage: 92.19%
false_alarms=0 recall=1.000 undetermined=0.000 parity=1.000 determinism=1.000 max_s=6.740
observations=52 minimum=52
GATE PASSED: lint, types, tests, benchmark
```

## Next micro-step

36 — add the quickstart notebook, panel demonstration and river case study.
