# H6 — Retire LK000

**Stage:** 1 · **Micro-step:** H6 · **Date:** 2026-12-18
**Status:** green (local) · **Branch:** `stage-1/proof-core`
**Commit:** consolidated H2–H8 change

## Goal

Remove the development-only marker detector from production and release metrics while preserving its foundation tests.

## What changed

- Moved the fake implementation to `tests/fake_detector.py`, registered only through a fixture when needed.
- Removed its production import and benchmark registry entry.
- Updated integration and registry tests and retained the explicit foundation coverage.

## What I learned

The fake detector was useful when the library only had report assembly and the registry. It produced a LEAK whenever a marker column contained true values, regardless of the real time-series relationship. In a default production audit that column might be legitimate and cause a false alarm. Removing the registration prevents both fake LEAK and fake CLEAR verdicts from appearing in real reports. Tests can still temporarily inject the fake into the registry to verify the original wiring. The live benchmark now counts only ten real recipes. A new regression audits a true marker column with honest feature code and a chronological split, and requires a CLEAR report from the real detectors.

## Evidence

```text
118 passed in 18.09s
```

See the H8 note for the full gate and final verification.

## Next micro-step

H7 — expand full benchmark coverage.
