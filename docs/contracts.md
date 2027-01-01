# Chrona fixed contracts (v1)

These types and interfaces are decided now so that every stage builds on the
same shapes. Fields may be **added**; renaming or removing a field requires an
entry in `docs/decisions.md`.

## Verdicts and reason codes

```python
class Verdict(str, Enum):
    LEAK = "LEAK"                  # proven by a stored, reproducible perturbation
    CLEAR = "CLEAR"                # check ran fully, found nothing
    UNDETERMINED = "UNDETERMINED"  # could not check; reason required
    OUT_OF_SCOPE = "OUT_OF_SCOPE"  # input outside the claimed area; reason required
```

```python
class Reason(str, Enum):
    NONDETERMINISTIC_CODE = "nondeterministic_code"
    CODE_CRASHED = "code_crashed"
    CODE_TIMEOUT = "code_timeout"
    ROWS_NOT_ALIGNABLE = "rows_not_alignable"
    NO_TIME_COLUMN = "no_time_column"
    NO_ENTITY_COLUMN = "no_entity_column"
    GOAL_NOT_GIVEN = "goal_not_given"
    LAG_UNRESOLVABLE = "lag_unresolvable"
    FIT_SUBSET_UNKNOWN = "fit_subset_unknown"
    DEPTH_INCOMPLETE = "depth_incomplete"
    UNHASHABLE_COLUMN = "unhashable_column"
    TIES_UNORDERABLE = "ties_unorderable"
    BACKEND_UNSUPPORTED = "backend_unsupported"

    # Additive extensions (see docs/decisions.md ADR-001)
    SPLIT_NOT_GIVEN = "split_not_given"
    NO_TRANSFORM_FN = "no_transform_fn"
    NO_PIPELINE = "no_pipeline"
    PIPELINE_UNSUPPORTED = "pipeline_unsupported"
    TARGET_MISSING = "target_missing"
    TIME_NOT_ORDERABLE = "time_not_orderable"
    HORIZON_INVALID = "horizon_invalid"
    SPLIT_INVALID = "split_invalid"
    INVALID_ROW_SEMANTICS = "invalid_row_semantics"
    EMPTY_FRAME = "empty_frame"
    MISSING_CONTEXT = "missing_context"
    INTERNAL_ERROR = "internal_error"
    NOT_APPLICABLE = "not_applicable"
```

## Report models (pydantic v2, frozen)

```python
class Evidence(BaseModel):
    kind: str                      # "perturbation" | "split_stats" | "refit_compare" | ...
    details: dict[str, JSONValue]  # first affected timestamp, entity, column, cutoff, k, sizes
    seed: int

class Finding(BaseModel):
    code: str                      # "LK101"
    verdict: Verdict
    title: str
    reason: Reason | None          # required when UNDETERMINED or OUT_OF_SCOPE
    evidence: Evidence | None      # required when LEAK
    fix: str | None                # one concrete suggestion
    columns: tuple[str, ...] = ()
    message: str | None = None     # additive: human-readable detail for UNDETERMINED/OOS

class AuditReport(BaseModel):
    schema_version: str            # "1"
    chrona_version: str
    findings: tuple[Finding, ...]  # sorted LEAK, UNDETERMINED, OUT_OF_SCOPE, CLEAR, then code
    overall: Verdict               # worst finding: LEAK > UNDETERMINED > OUT_OF_SCOPE > CLEAR
    scope: dict[str, JSONValue]    # what was checked, goal, horizon, backend

    def to_json(self) -> str: ...  # canonical: sorted keys, no timestamps, stable floats
    def to_text(self) -> str: ...
    def exit_code(self, strict: bool = False) -> int: ...  # 0 non-strict clean, 1 any LEAK, 2 non-CLEAR or depth_measured=false if strict
```

The published Draft 2020-12 JSON Schema for `to_json()` output is
`docs/schema/report-v1.json`; every benchmark report is validated against it.
`to_text()` prints the header, overall verdict, a `summary:` line of verdict
counts, grouped findings in verdict order, compact one-line evidence, and a
compact sorted scope line.

Canonical JSON rules:

- UTF-8, `ensure_ascii=False`, separators `(",", ":")`, keys sorted.
- No timestamps, no durations, no machine metadata.
- NaN and infinity are rejected (`allow_nan=False`); evidence must encode them
  explicitly.
- `-0.0` is normalised to `0.0`; floats use Python's shortest round-trip repr.
- Findings are sorted by `(verdict_rank, code, title)`.

The CLI configuration schema, flag overrides, and exit-code boundary are
specified in `docs/cli.md` and ADR-029.

## Context and detector protocol

```python
@dataclass(frozen=True)
class AuditContext:
    frame: Frame
    target: str
    time: str
    entity: str | None
    horizon: int
    row_semantics: Literal["origin", "target"] | None
    goal: Literal["future_time", "new_entities"]
    split: SplitIndices | None
    transform_fn: Callable[[Any], Any] | None
    pipeline: FittedPipeline | None
    availability_lags: Mapping[str, Duration]
    seed: int
    time_budget_s: float
    evidence: EvidenceStore
    split_scope: Literal["global", "entity"] | None = None

@runtime_checkable
class Detector(Protocol):
    code: ClassVar[str]
    requires: ClassVar[frozenset[str]]   # context fields needed, else UNDETERMINED
    can_leak: ClassVar[bool]
    def run(self, ctx: AuditContext) -> Finding: ...
```

A detector may declare `depends_on: frozenset[str]` of other detector codes.
The engine orders the selected detectors by dependencies. Omitted optional
dependencies are not added automatically.

`SplitIndices` holds row positions (`tuple[int, ...]`) for `train` and `test`.
Positions refer to the original frame order. The engine validates that both are
non-empty, in range, and disjoint.

`FittedPipeline` is the common `fit` and `get_params` protocol. LK102
requires a fitted `transform` method and independent unfitted copies via
`sklearn.base.clone`. Predictor-only estimators are outside LK102 scope.

## Backend layer (the only place frameworks are imported)

```python
class Frame(Protocol):
    def columns(self) -> list[str]: ...
    def sort_by(self, keys: list[str]) -> "Frame": ...
    def slice_time(self, col: str, before=None, after=None) -> "Frame": ...
    def per_entity_cutoff(self, entity: str | None, time: str, q: float) -> Mapping[Any, Any]: ...
    def alter_after(
        self,
        time: str,
        cutoffs: Mapping[Any, Any],
        columns: list[str],
        mode: Literal["noise", "flip", "missing"],
        seed: int,
        entity: str | None = None,
    ) -> "Frame": ...
    def key_align(self, other: "Frame", keys: list[str]) -> tuple["Frame", "Frame"]: ...
    def equal_rows(self, other: "Frame", cols, rtol: float, atol: float) -> RowDiff: ...
    def row_hashes(self, cols: list[str]) -> Sequence[int]: ...
    def to_native(self) -> Any: ...
```

Additive helpers used by detectors: `height()`, `column(name)`, `take(positions)`,
`schema()`, `is_empty()`. The tabular `alter_rows(positions, columns, mode,
seed)` helper copies and alters only expressly selected row positions.

The public `row_semantics` argument defaults to `None`, resolving to `origin`
for audits without publication declarations. LK103 requires explicit
semantics when a nonempty availability lag map is supplied (ADR-019).

`slice_time` is inclusive of `before` and exclusive of `after`; `alter_after`
alters rows strictly after the cutoff. `cutoffs` is a per-entity map keyed by the
entity value, or `{None: cutoff}` when `entity is None`. Only the named
`columns` are altered; every other column is preserved byte for byte.

`row_hashes` must be stable across processes and identical for pandas and polars.
It uses a canonical, dtype-aware byte encoding (blake2b), never Python's salted
`hash()`.

`equal_rows` compares row-by-row in the current order (call `key_align` first).
Nulls equal nulls, `NaN` equals `NaN`, `-0.0` equals `0.0`, and floats are
compared with `rtol`/`atol`.

The array adapter (`backends/arrays.py`) exposes the same operations for NumPy
now and PyTorch in v0.2.

## Perturbation engine contract

```python
def prove_no_lookahead(
    fn: Callable[[Any], Any],
    frame: Frame,
    *,
    entity: str | None,
    time: str,
    columns: list[str],
    cutoffs: Sequence[CutoffSpec],
    modes: Sequence[str],
    seed: int,
    budget_s: float,
) -> PerturbResult
```

`PerturbResult` carries `affected: bool`, `first_ts`, `entity`, `column`,
`depth_k`, `n_trials`, `reason`, and `sampled`. It runs `fn` on the original and
each altered copy in isolated workers, aligns rows by key, compares exactly for
ints and strings and within tolerance for floats, treats missing as equal to
missing, and reports the smallest `k` such that row `t` depends on row `t+k`.

## Verdict ordering

`LEAK > UNDETERMINED > OUT_OF_SCOPE > CLEAR`. The report's `overall` is the worst
finding. If there are no findings, `overall` is `CLEAR` only because the caller
supplied no checks; the engine always runs at least one detector.
