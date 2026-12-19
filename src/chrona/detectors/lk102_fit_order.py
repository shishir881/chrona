"""LK102 — fit-order comparison against the user's actually fitted transformer."""

from __future__ import annotations

import copy
import hashlib
from typing import Any, ClassVar

import numpy as np
from sklearn.base import clone  # type: ignore[import-untyped]

from chrona.backends._common import canonical_fingerprint, is_missing, values_equal
from chrona.backends.frames import Frame
from chrona.context import AuditContext
from chrona.detectors._split_common import json_key, undetermined
from chrona.detectors.registry import register
from chrona.perturb import DEFAULT_ATOL, DEFAULT_RTOL, run_deterministic
from chrona.report import Evidence, Finding, Reason, Verdict


def _unsupported(message: str) -> Finding:
    return Finding(
        code="LK102",
        verdict=Verdict.OUT_OF_SCOPE,
        title="Unsupported fitted transformer",
        reason=Reason.PIPELINE_UNSUPPORTED,
        message=message,
    )


def _output(value: Any, rows: int) -> dict[str, Any]:
    """Materialize positional transformer output with compatible column labels."""
    if type(value).__module__.split(".")[0] in {"pandas", "polars"}:
        frame = Frame.from_native(value)
        columns = frame.columns()
        matrix = [list(row) for row in zip(*(frame.column(c) for c in columns), strict=True)]
    else:
        if type(value).__module__.startswith("scipy.sparse"):
            value = value.toarray()
        array = np.asarray(value)
        if array.ndim == 1:
            array = array.reshape(-1, 1)
        if array.ndim != 2:
            raise ValueError("transform output must be one- or two-dimensional")
        columns = [str(i) for i in range(array.shape[1])]
        matrix = array.tolist()
    if not columns or len(matrix) != rows:
        raise ValueError(
            "transform output must have one row per test input and at least one column"
        )
    if any(not isinstance(v, str | int | float | bool | None) for row in matrix for v in row):
        raise ValueError("transform output contains unsupported scalar values")
    return {"columns": columns, "values": matrix}


def _refit_outputs(
    payload: tuple[Any, Any, list[str], tuple[int, ...], tuple[int, ...]],
) -> dict[str, Any]:
    """Worker-only callback. Never fit the supplied fitted transformer itself."""
    native, pipeline, available, train, test = payload
    if not all(
        callable(getattr(pipeline, name, None)) for name in ("fit", "transform", "get_params")
    ):
        return {"unsupported": "expected a cloneable fit/transform estimator"}
    try:
        train_ref, all_ref = clone(pipeline), clone(pipeline)
    except TypeError as exc:
        return {"unsupported": f"cannot clone transformer: {type(exc).__name__}"}
    if train_ref is pipeline or all_ref is pipeline or train_ref is all_ref:
        return {"unsupported": "clone must produce independent unfitted transformers"}
    names = getattr(pipeline, "feature_names_in_", None)
    columns = list(names) if names is not None else available
    if not columns or len(set(columns)) != len(columns) or any(c not in available for c in columns):
        return {"invalid": "fitted input columns must be available non-key feature columns"}
    if getattr(pipeline, "n_features_in_", len(columns)) != len(columns):
        return {"invalid": "fitted feature count does not match available feature columns"}
    frame = Frame.from_native(native)
    x_train = frame.take(train).feature_input(columns, named=names is not None)
    x_all = frame.take(sorted((*train, *test))).feature_input(columns, named=names is not None)
    x_test = frame.take(test).feature_input(columns, named=names is not None)
    user = pipeline.transform(copy.deepcopy(x_test))
    train_ref.fit(x_train)
    all_ref.fit(x_all)
    a = train_ref.transform(copy.deepcopy(x_test))
    b = all_ref.transform(copy.deepcopy(x_test))
    try:
        outputs = [_output(value, len(test)) for value in (user, a, b)]
    except (TypeError, ValueError) as exc:
        return {"invalid": str(exc)}
    return {
        "outputs": outputs,
        "features": [str(c) for c in columns],
        "steps": [str(name) for name, _ in getattr(pipeline, "steps", ())],
    }


def _output_hash(output: dict[str, Any]) -> str:
    return hashlib.blake2b(
        canonical_fingerprint(output).encode("utf-8"), digest_size=16
    ).hexdigest()


def _first_difference(left: dict[str, Any], right: dict[str, Any]) -> tuple[int, int] | None:
    for row, (a, b) in enumerate(zip(left["values"], right["values"], strict=True)):
        for col, (x, y) in enumerate(zip(a, b, strict=True)):
            # Keep boolean and string values distinct from numeric values.
            both_missing = is_missing(x) and is_missing(y)
            if not both_missing and (
                isinstance(x, bool) != isinstance(y, bool)
                or isinstance(x, str) != isinstance(y, str)
                or not values_equal(x, y, rtol=DEFAULT_RTOL, atol=DEFAULT_ATOL)
            ):
                return row, col
    return None


@register
class FitOrderDetector:
    """Compare the fitted user's output with two independent refit references."""

    code: ClassVar[str] = "LK102"
    requires: ClassVar[frozenset[str]] = frozenset({"pipeline", "split"})
    missing_reasons: ClassVar[dict[str, Reason]] = {
        "pipeline": Reason.NO_PIPELINE,
        "split": Reason.SPLIT_NOT_GIVEN,
    }
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        if ctx.pipeline is None:
            return undetermined(self.code, Reason.NO_PIPELINE, "A fitted pipeline is required")
        if ctx.split is None:
            return undetermined(self.code, Reason.SPLIT_NOT_GIVEN, "Split indices are required")
        if not isinstance(ctx.frame, Frame):
            return Finding(
                code=self.code,
                verdict=Verdict.OUT_OF_SCOPE,
                title="Fit-order auditing requires a tabular frame",
                reason=Reason.BACKEND_UNSUPPORTED,
            )
        features = [
            name for name in ctx.frame.columns() if name not in {ctx.target, ctx.time, ctx.entity}
        ]
        result = run_deterministic(
            _refit_outputs,
            (ctx.frame.to_native(), ctx.pipeline, features, ctx.split.train, ctx.split.test),
            timeout_s=ctx.time_budget_s,
        )
        if not result.ok:
            return undetermined(
                self.code,
                result.reason() or Reason.INTERNAL_ERROR,
                "Fit-order comparison could not complete",
                message=result.message,
            )
        data = result.value
        if "unsupported" in data:
            return _unsupported(data["unsupported"])
        if "invalid" in data:
            return undetermined(
                self.code,
                Reason.ROWS_NOT_ALIGNABLE,
                "Transformer input or output could not be aligned",
                message=data["invalid"],
            )
        user, train, all_data = data["outputs"]
        if not user["columns"] == train["columns"] == all_data["columns"]:
            return undetermined(self.code, Reason.ROWS_NOT_ALIGNABLE, "Refit output columns differ")
        difference = _first_difference(user, train)
        if _first_difference(train, all_data) is None or difference is None:
            return Finding(
                code=self.code,
                verdict=Verdict.CLEAR,
                title="No observable fit-order leakage",
                columns=tuple(data["features"]),
            )
        if _first_difference(user, all_data) is not None:
            return undetermined(
                self.code, Reason.FIT_SUBSET_UNKNOWN, "Fitted transformer matches neither reference"
            )
        row, column = difference
        return Finding(
            code=self.code,
            verdict=Verdict.LEAK,
            title="Fitted transformer matches all-data refit",
            columns=tuple(data["features"]),
            evidence=Evidence(
                kind="refit_compare",
                seed=ctx.seed,
                details={
                    "user_hash": _output_hash(user),
                    "train_hash": _output_hash(train),
                    "all_data_hash": _output_hash(all_data),
                    "test_position": ctx.split.test[row],
                    "output_column": user["columns"][column],
                    "user_value": json_key(user["values"][row][column]),
                    "train_value": json_key(train["values"][row][column]),
                    "all_data_value": json_key(all_data["values"][row][column]),
                    "step_names": data["steps"],
                    "train_rows": len(ctx.split.train),
                    "test_rows": len(ctx.split.test),
                },
            ),
            fix="Fit the transformer on training rows only, then transform the test rows.",
        )
