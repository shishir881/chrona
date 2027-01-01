# CLI reference

`chrona run audit.toml` audits a dataset configured in TOML. The configuration
schema mirrors the Python API; the only TOML-specific values are file paths and
`module:attribute` import strings for Python callables.

## Example

```toml
data = "prices.csv"
data_format = "csv"
backend = "auto"
target = "y"
time = "timestamp"
entity = "symbol"
horizon = 1
goal = "future_time"
row_semantics = "origin"
transform_fn = "my_project.features:build_features"
pipeline = "my_project.model:load_fitted_pipeline"
seed = 0
time_budget_s = 60.0
detectors = ["LK101", "LK201", "LK202", "LK103"]

[split]
train = [0, 1, 2, 3]
test = [8, 9, 10, 11]

[availability_lags]
price = "6h"
```

```bash
chrona run audit.toml
chrona run audit.toml --format json --strict --seed 7 --budget 30
```

All scalar keys must appear before TOML table headers such as `[split]`.
A single `[audit]` table containing the same keys is also accepted; do not mix
top-level keys with `[audit]`.

## Configuration keys

| Key | Type | Default | Meaning |
|---|---|---|---|
| `data` | string | required | CSV, TSV, or Parquet path; relative paths resolve from the TOML file's directory |
| `data_format` | string | inferred | explicit `csv`, `tsv`, or `parquet`; needed for unusual suffixes |
| `backend` | string | `auto` | `auto` (pandas then polars), `pandas`, or `polars` |
| `target` | string | required | target column |
| `time` | string | required | numeric or temporal time column |
| `entity` | string | none | optional entity/panel column |
| `horizon` | integer | `1` | forecast horizon in time steps, at least 1 |
| `goal` | string | `future_time` | `future_time` or `new_entities` |
| `row_semantics` | string | none | `origin` or `target`; required with `availability_lags` |
| `split_scope` | string | none | `global` for pooled training or `entity` for independent models. Undeclared shared panels require agreement between both checks. |
| `split` | table | none | `[split]` with integer arrays `train` and `test` of row positions |
| `transform_fn` | string | none | `module:attribute` resolving to a callable that receives and returns the native frame |
| `pipeline` | string | none | `module:attribute` resolving to a fitted sklearn-style transformer, or a zero-argument factory returning one |
| `availability_lags` | table | none | `[availability_lags]` mapping columns to duration strings such as `"6h"` or numeric seconds, exactly representable in whole microseconds |
| `seed` | integer | `0` | seed for deterministic choices; echoed in `scope.seed` |
| `time_budget_s` | number | `60.0` | positive wall-clock budget in seconds for isolated trials; `budget` is an accepted alias |
| `detectors` | array | all | non-empty list of registered detector codes such as `["LK201"]` |

Unknown keys, wrong types, unknown detector codes, and invalid imports are
configuration errors.

### Data loading

- CSV and TSV files are loaded with the selected backend. If the configured
  `time` column is read as text, the loader attempts ISO-8601 UTC parsing. If
  parsing fails, the column is left unchanged and the audit reports its normal
  out-of-scope verdict.
- Parquet preserves the file's native dtypes.
- `backend = "auto"` uses pandas when installed, otherwise polars. Set the
  backend explicitly when reproducibility across environments matters.

### Import strings

Callables cannot be serialized in TOML, so `transform_fn` and `pipeline` use
`"package.module:attribute"` strings. The configuration file's directory is
added to `sys.path`, so a local module next to `audit.toml` can be imported
directly. `transform_fn` is audited in isolation; a `pipeline` factory is called
once while loading the configuration and must return a fitted transformer.

Configurations execute local Python and read local data with the caller's
privileges. Treat `audit.toml` and imported modules as trusted input; this is
not a sandbox (ADR-029).

## Flags

| Flag | Meaning |
|---|---|
| `--format text\|json` | Human-readable grouped report (default) or canonical machine JSON |
| `--strict` | Exit 2 for any non-CLEAR report or a `scope.depth_measured=false` result (ADR-004) |
| `--seed INTEGER` | Override the config `seed` |
| `--budget SECONDS` | Override the config `time_budget_s`/`budget`; must be positive and finite |

The text format prints the overall verdict and a verdict-count `summary:` line,
then grouped findings with one-line evidence and a one-line scope. Reports go to
stdout. Errors go to stderr and never print a partial report.

## Exit codes

| Exit | Meaning |
|---|---|
| `0` | No `LEAK`. In non-strict mode this includes `UNDETERMINED` and `OUT_OF_SCOPE`; inspect the report. In strict mode this requires `CLEAR` and measured look-ahead depth. |
| `1` | At least one proven `LEAK` (even with `--strict`). |
| `2` | Strict mode only: the report is not `CLEAR` or `scope.depth_measured` is `false`. |
| `3` | Usage, configuration, import, or data-loading error, including unknown options and missing arguments. |
