# Detector documentation

One page per detector, added with the detector (one detector per commit).
Each page must state:

1. **What it proves** — the exact claim and the evidence stored.
2. **When it returns `UNDETERMINED`** — every reason code and why.
3. **When it returns `OUT_OF_SCOPE`** — the refused inputs.
4. **A worked example** — a leak and its honest control.
5. **Limits** — what the check cannot see.

| Code | Page | Stage |
|---|---|---|
| LK101 | [lk101.md](lk101.md) — look-ahead in feature code | 1 |
| LK102 | [lk102.md](lk102.md) — fit order | 2 |
| LK103 | [lk103.md](lk103.md) — publication lag | 2 |
| LK201 | [lk201.md](lk201.md) — temporal order of split | 1 |
| LK202 | [lk202.md](lk202.md) — gap / embargo | 1 |
| LK203 | [lk203.md](lk203.md) — entity overlap | 2 |
| LK204 | [lk204.md](lk204.md) — exact duplicates across split | 2 |
| LK205 | [lk205.md](lk205.md) — cross-entity look-ahead | 2 |
