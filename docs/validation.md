# Benchmark validation

Chrona's benchmark pairs contain a deliberate leak and an honest control.
The runner evaluates the named detector twice with the same seed, validates
both reports against [report-v1](schema/README.md), and checks verdicts and
byte-identical JSON. Full mode exercises horizons 1, 7 and 24, hourly and
daily cadences, small and ten-entity panels, both backends and three seeds.

## Recorded local results

The [full benchmark report](benchmark.md) audits commit
`decf7da22aba1b6ce48fc1550972513b440c0a2a` from a clean worktree,
using Python 3.12.3, pandas 3.1.2 and polars 2.2.0 on Linux x86_64.
This revision contains the detector changes prepared for 0.1.1.
All eight detectors and 26 cases were evaluated across the full regime
and seed grid.

| Metric | Full result |
|---|---:|
| Benchmark observations | 1,872 |
| Schema-validated report pairs | 1,872 |
| Controls without CLEAR | 0 |
| False alarms | 0 |
| Leak recall | 100% |
| Undetermined rate | 0% |
| pandas / polars verdict parity | 100% |
| Same-seed determinism | 100% |
| Maximum case time (two audits and validation) | 13.314 s |

The initial 0.1.0 full run failed the determinism gate on one LK101 observation.
The follow-up eliminated a reproduced timing-dependent depth-probe plan
and retained both report payloads for future mismatches. The exact
original mismatch is unavailable. The subsequent full clean-worktree
run passed every threshold; see [ADR-031](decisions.md#adr-031-deterministic-lk101-depth-planning-and-benchmark-mismatch-evidence).

## Dedicated runtime check

The uninstrumented LK101 20,000 × 50 check completed all nine perturbation
trials and returned CLEAR on both backends.

| Backend | Elapsed | Required |
|---|---:|---:|
| pandas | 17.081 s | < 30 s |
| polars | 16.257 s | < 30 s |

Both measurements are below the hard cap and the 25-second review threshold.
The full benchmark was running concurrently during these local measurements.

## Hosted results

[GitHub Actions nightly run 52280285009, attempt 2](https://github.com/shishir881/chrona/actions/runs/52280285009)
completed successfully on Ubuntu, Windows and macOS. The full benchmark
and dedicated performance steps passed on all three platforms. This run
audited main at `265c46d`, the Stage 1 hardening revision. Hosted
[CI](https://github.com/shishir881/chrona/actions/runs/52360721119) and
[Nightly](https://github.com/shishir881/chrona/actions/runs/52373954236)
also passed at `a716974`, the revision tagged 0.1.0. The latest hosted
validation of the patch candidate is pending.

## Clean wheel installation

The step 52 candidate wheel (built as 0.1.0) was installed into two fresh
Python 3.12.3 environments
using its respective pandas and polars extras. The smoke check confirmed
the package version, installed-package origin, absence of the other backend,
LK101 leak detection, honest LK101/LK201/LK202 findings, CLI CSV/TOML loading,
JSON output and strict exit status 2. Both environments passed. The CI and
release workflows run the same smoke script. All 26 baseline recipes
also passed independently on both installed backends. The 0.1.1 wheel
subsequently passed the same installed-package and CLI smoke checks in
two new Python 3.12.3 environments. Both patch distributions passed
strict Twine metadata checks.

## Reproduce locally

From a development checkout:

```bash
make gate
make bench-report
uv run python -m benchmarks.performance
```

The current full grid requires at least 2,304 observations, including the
conditional LK101 recipe pairs added after the recorded report. The performance check
audits 20,000 rows by 50 columns on each backend with a 30-second cap.
The [implementation plan](plan.md) records the release thresholds and
[detector pages](detectors/README.md) describe the benchmarked claims.
