# Chrona benchmark cases

Every case is either a **leak** (expected `LEAK`) or an honest **control**
(expected `CLEAR`). A leak case and its control must differ only in the leaking
step; reviewers read both.

The harness (`python -m benchmarks.run`) runs every case on pandas and polars,
twice, and checks:

- false alarms on controls
- recall on leaks
- `UNDETERMINED` rate
- backend parity
- determinism (byte-identical JSON)
- wall time

Thresholds live in `gate.toml` and are protected.

## Adding a case

```python
Case(
    id="lk101-shift-neg1-leak",
    detector="LK101",
    kind="leak",
    expected=Verdict.LEAK,
    build=lambda seed, backend: CaseInputs(data=..., kwargs={...}),
)
```

Then add the matching control and run:

```bash
python -m benchmarks.run --filter lk101
```
