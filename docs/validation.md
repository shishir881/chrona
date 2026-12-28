# Benchmark validation

Chrona's benchmark pairs contain a deliberate leak and an honest control.
The runner evaluates the named detector twice with the same seed, validates
both reports against [report-v1](schema/README.md), and checks verdicts and
byte-identical JSON. Full mode exercises horizons 1, 7 and 24, hourly and
daily cadences, small and ten-entity panels, both backends and three seeds.

## Recorded local results

The [full benchmark report](benchmark.md) audits commit
`fdea48fdb5190352b83f00ecf6b9f30dc646809e` from a clean worktree.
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
| Maximum case time (two audits and validation) | 8.776 s |

The initial full run failed the determinism gate on one LK101 observation.
The follow-up eliminated a reproduced timing-dependent depth-probe plan
and retained both report payloads for future mismatches. The exact
original mismatch is unavailable. The subsequent full clean-worktree
run passed every threshold; see [ADR-031](decisions.md#adr-031-deterministic-lk101-depth-planning-and-benchmark-mismatch-evidence).

## Dedicated runtime check

The uninstrumented LK101 20,000 × 50 check completed all nine perturbation
trials and returned CLEAR on both backends.

| Backend | Elapsed | Required |
|---|---:|---:|
| pandas | 27.947 s | < 30 s |
| polars | 21.700 s | < 30 s |

Both measurements pass the hard cap. The pandas result triggers the
existing 25-second review flag. These are local measurements; hosted CI
verification remains pending.

## Reproduce locally

From a development checkout:

```bash
make gate
make bench-report
uv run python -m benchmarks.performance
```

The full grid requires at least 1,872 observations. The performance check
audits 20,000 rows by 50 columns on each backend with a 30-second cap.
The [implementation plan](plan.md) records the release thresholds and
[detector pages](detectors/README.md) describe the benchmarked claims.
