# Contributing to Chrona

Use Python 3.11–3.13 and uv. From a source checkout:

```bash
uv sync --all-extras
make gate
make docs
```

Read [the scope](docs/scope.md), [contracts](docs/contracts.md) and
[project workflow](AGENTS.md) before changing detector behavior.

For detector changes, develop a leaking recipe and paired honest control,
reproduce the fault, then implement and test both pandas and polars paths.
Preserve reproducible evidence for every LEAK and explicit uncertainty for
incomplete checks. Include torture fixtures and update the detector's docs.
Keep gate thresholds intact.

Open focused pull requests with a conventional commit, a minimal reproducer,
the expected and actual verdicts, and relevant test or gate output. Use
synthetic or shareable data in reports. Follow [SECURITY.md](SECURITY.md)
for vulnerability reports.
