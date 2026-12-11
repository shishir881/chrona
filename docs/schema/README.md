# Report JSON schema

The canonical machine-readable report is `AuditReport` in
`src/chrona/report.py`. This directory will hold the exported JSON Schema once
the report shape is frozen at the end of Stage 0.

Current top-level keys:

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | `"1"` | Report schema version |
| `chrona_version` | string | Package version that produced the report |
| `overall` | verdict | Worst finding by verdict rank |
| `findings` | array | Sorted by `(verdict_rank, code, title)` |
| `scope` | object | What was audited, including backend and detector run/skip lists |

Each finding carries `code`, `verdict`, `title`, and optional `reason`,
`message`, `evidence`, `fix`, and `columns`. `LEAK` requires `evidence`;
`UNDETERMINED` and `OUT_OF_SCOPE` require `reason`.

Serialization is canonical: sorted keys, shortest round-trip floats, `-0.0`
normalised to `0.0`, and non-finite numbers rejected. See ADR-008.
