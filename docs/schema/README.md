# Report JSON schema

The canonical machine-readable report is `AuditReport` in
`src/chrona/report.py`. Its published schema is
[`report-v1.json`](report-v1.json), written as JSON Schema Draft 2020-12 with
`$id` `urn:chrona:report-v1`.

Top-level keys:

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | `"1"` | Report schema version |
| `chrona_version` | string | Package version that produced the report |
| `overall` | verdict | Worst finding by verdict rank |
| `findings` | array | Sorted by `(verdict_rank, code, title)` |
| `scope` | object | What was audited, including backend and detector run/skip lists |

Each finding carries `code`, `verdict`, `title`, and optional `reason`,
`message`, `evidence`, `fix`, and `columns`. `LEAK` requires `evidence` and a
null `reason`; `UNDETERMINED` and `OUT_OF_SCOPE` require `reason`. The schema's
verdict and reason enums mirror `Verdict` and `Reason`; a contract test fails if
they drift.

Serialization is canonical: sorted keys, shortest round-trip floats, `-0.0`
normalised to `0.0`, and non-finite numbers rejected. See ADR-008.

## Validation

`make bench` validates every report emitted by both determinism runs against
`report-v1.json` with `jsonschema.Draft202012Validator`. Schema failures become
observation errors and fail the benchmark gate. `jsonschema` is a development
dependency; applications using `chrona.audit()` do not need it.

To validate a report externally:

```python
import json
from pathlib import Path
from jsonschema import Draft202012Validator

schema = json.loads(Path("docs/schema/report-v1.json").read_text())
validator = Draft202012Validator(schema)
validator.validate(json.loads(report.to_json()))
```
