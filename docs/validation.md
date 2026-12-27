# Benchmark validation

Chrona's benchmark pairs contain a deliberate leak and an honest control.
The runner evaluates the named detector twice with the same seed, validates
both reports against [report-v1](schema/README.md), and checks verdicts and
byte-identical JSON. Full mode exercises horizons 1, 7 and 24, hourly and
daily cadences, small and ten-entity panels, both backends and three seeds.

## Recorded local results

At commit `daf831a` (step 34, 2026-12-26), the fast project gate recorded:

| Metric | Result |
|---|---:|
| Tests passed | 957 |
| Coverage | 92.19% |
| Benchmark observations | 52 |
| False alarms | 0 |
| Leak recall | 100% |
| Undetermined rate | 0% |
| pandas / polars verdict parity | 100% |
| Same-seed determinism | 100% |
| Maximum case time | 7.014 s |

See the [step 34 evidence](learn/34-report-schema.md). These are local
results. Hosted CI verification is pending. The complete release benchmark
publication is scheduled for step 37.

## Reproduce locally

From a development checkout:

```bash
make gate
make bench-full
uv run python -m benchmarks.performance
```

The full grid requires at least 1,872 observations. The performance check
audits 20,000 rows by 50 columns on each backend with a 30-second cap.
The [implementation plan](plan.md) records the release thresholds and
[detector pages](detectors/README.md) describe the benchmarked claims.
