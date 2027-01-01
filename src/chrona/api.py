"""Public Python API."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import timedelta
from typing import Any, Literal

from chrona.context import SplitIndices
from chrona.engine import CONTRACT_CODE, run_audit
from chrona.report import AuditReport, Finding, Reason, Verdict

SplitInput = SplitIndices | tuple[Sequence[int], Sequence[int]]


def _split_failure(message: str) -> AuditReport:
    return AuditReport.build(
        [
            Finding(
                code=CONTRACT_CODE,
                verdict=Verdict.OUT_OF_SCOPE,
                title="Split indices are invalid",
                reason=Reason.SPLIT_INVALID,
                message=message,
            )
        ],
        {"backend": "unsupported"},
    )


def _coerce_split(split: SplitInput | None) -> SplitIndices | AuditReport | None:
    if split is None or isinstance(split, SplitIndices):
        return split
    try:
        train, test = split
        return SplitIndices.from_positions(list(train), list(test))
    except (TypeError, ValueError) as exc:
        return _split_failure(str(exc))


def audit(
    data: Any,
    *,
    target: str,
    time: str,
    entity: str | None = None,
    horizon: int = 1,
    split_scope: Literal["global", "entity"] | None = None,
    goal: Literal["future_time", "new_entities"] = "future_time",
    row_semantics: Literal["origin", "target"] | None = None,
    split: SplitInput | None = None,
    transform_fn: Any = None,
    pipeline: Any = None,
    availability_lags: Mapping[str, str | timedelta | int | float] | None = None,
    seed: int = 0,
    time_budget_s: float = 60.0,
    detectors: Iterable[str] | None = None,
) -> AuditReport:
    """Audit a time-indexed dataset for leakage.

    Parameters
    ----------
    data:
        A pandas DataFrame or polars DataFrame/LazyFrame. The experimental NumPy
        adapter is outside the v0.1 tabular claim.
    target:
        Name of the prediction target column.
    time:
        Name of the time column; must be numeric or temporal.
    entity:
        Optional entity/panel column (for example ``"symbol"``).
    horizon:
        Forecast horizon in time steps; at least 1.
    split_scope:
        Global for pooled training or entity for independently trained models.
        Omit to check agreement when panel training scope is ambiguous.
    goal:
        ``"future_time"`` for forecasting later timestamps, or
        ``"new_entities"`` for generalisation to unseen entities.
    row_semantics:
        Whether each row describes an ``"origin"`` or a ``"target"``. Required
        when publication lags are declared; otherwise defaults to origin.
    split:
        A :class:`chrona.SplitIndices`, or a ``(train, test)`` pair of row
        position sequences.
    transform_fn:
        Optional callable that receives the native frame and returns the same
        number of rows with the original time/entity keys and feature columns.
        Reordered rows can be aligned by unique keys. It runs in an isolated worker.
    pipeline:
        Optional fitted scikit-learn-style transformer for LK102. Named fitted
        input columns must be non-key feature columns in data; unnamed
        transformers receive all columns except the time, entity and target.
    availability_lags:
        Mapping of column name to a publication lag such as ``"6h"``, seconds
        as a number, or a ``timedelta``. Delays must be representable in whole
        microseconds.
    seed:
        Seed for every deterministic choice. Same input + seed => identical JSON.
    time_budget_s:
        Wall-clock budget for isolated user-code trials.
    detectors:
        Optional subset of detector codes; defaults to every registered detector.

    Returns
    -------
    AuditReport
        Never raises for data-shaped problems; those become `OUT_OF_SCOPE` or
        `UNDETERMINED` findings. Programmer errors (for example an unknown
        detector code) raise.

    Notes
    -----
    `transform_fn` runs with the caller's privileges in a joblib worker. That is
    fault isolation, not a security sandbox (ADR-006).
    """

    split_indices = _coerce_split(split)
    if isinstance(split_indices, AuditReport):
        return split_indices
    return run_audit(
        data,
        target=target,
        time=time,
        entity=entity,
        horizon=horizon,
        split_scope=split_scope,
        goal=goal,
        row_semantics=row_semantics,
        split=split_indices,
        transform_fn=transform_fn,
        pipeline=pipeline,
        availability_lags=availability_lags,
        seed=seed,
        time_budget_s=time_budget_s,
        detectors=detectors,
    )
