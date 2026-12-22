"""LK203 edge cases for entity identity, split membership and evidence."""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, ids: list[Any], *, dtype: Any = None) -> Any:
    data = {"t": list(range(len(ids))), "y": [0] * len(ids)}
    if backend == "pandas":
        return pd.DataFrame({**data, "entity": pd.Series(ids, dtype=dtype)})
    return pl.DataFrame({**data, "entity": pl.Series(ids, dtype=dtype)})


def _audit(
    frame: Any,
    train: tuple[int, ...],
    test: tuple[int, ...],
    *,
    goal: str = "new_entities",
) -> chrona.AuditReport:
    return chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        split=(train, test),
        goal=goal,  # type: ignore[arg-type]
        detectors=["LK203"],
        seed=13,
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("overlap", [False, True])
def test_categorical_labels_not_category_codes(backend: str, overlap: bool) -> None:
    ids = ["z", "a", "z" if overlap else "b"]
    dtype = (
        pd.CategoricalDtype(categories=["b", "a", "unused", "z"], ordered=True)
        if backend == "pandas"
        else pl.Categorical
    )
    frame = _frame(backend, ids, dtype=dtype)
    finding = _audit(frame, (0, 1), (2,)).findings[0]
    assert finding.verdict is (Verdict.LEAK if overlap else Verdict.CLEAR)
    assert finding.evidence is not None
    assert finding.evidence.details["train_entities"] == 2
    assert finding.evidence.details["overlap_ids"] == (["z"] if overlap else [])


def test_polars_enum_uses_labels() -> None:
    frame = _frame("polars", ["z", "a", "z"], dtype=pl.Enum(["a", "z", "unused"]))
    finding = _audit(frame, (0, 1), (2,)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_ids"] == ["z"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsigned_large_ids_remain_exact(backend: str) -> None:
    dtype = "uint64" if backend == "pandas" else pl.UInt64
    frame = _frame(backend, [2**64 - 2, 2**64 - 1, 2**64 - 2], dtype=dtype)
    control = _audit(frame, (0,), (1,)).findings[0]
    assert control.verdict is Verdict.CLEAR
    leak = _audit(frame, (0,), (2,)).findings[0]
    assert leak.verdict is Verdict.LEAK
    assert leak.evidence is not None
    assert leak.evidence.details["overlap_ids"] == [2**64 - 2]


@pytest.mark.parametrize("backend", BACKENDS)
def test_numeric_entity_identity_uses_exact_values(backend: str) -> None:
    frame = _frame(backend, [1.0, math.nextafter(1.0, 2.0), 1.0])
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    assert _audit(frame, (0,), (2,)).overall is Verdict.LEAK


@pytest.mark.parametrize("backend", BACKENDS)
def test_infinity_signs_preserved_in_evidence(backend: str) -> None:
    frame = _frame(backend, [float("inf"), float("-inf"), float("inf"), float("-inf")])
    assert _audit(frame, (0,), (1,)).overall is Verdict.CLEAR
    report = _audit(frame, (0, 1), (2, 3))
    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_ids"] == ["+inf", "-inf"]
    assert json.loads(report.to_json())["findings"][0]["evidence"]["details"]["overlap_ids"] == [
        "+inf",
        "-inf",
    ]


@pytest.mark.parametrize("backend", BACKENDS)
def test_nan_and_null_ids_are_never_overlap_witnesses(backend: str) -> None:
    frame = _frame(backend, [float("nan"), None, float("nan"), None])
    for goal in ("new_entities", "future_time"):
        finding = _audit(frame, (0, 1), (2, 3), goal=goal).findings[0]
        assert finding.verdict is Verdict.UNDETERMINED
        assert finding.reason is Reason.MISSING_CONTEXT


@pytest.mark.parametrize("backend", BACKENDS)
def test_nullable_integer_and_unused_missing_keys(backend: str) -> None:
    dtype = "Int64" if backend == "pandas" else pl.Int64
    frame = _frame(backend, [1, None, 2, 1], dtype=dtype)
    assert _audit(frame, (0,), (2,)).overall is Verdict.CLEAR
    finding = _audit(frame, (0, 1), (3,)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["invalid_entity_rows"] == 1
    assert finding.evidence.details["count_is_lower_bound"] is True
    assert finding.evidence.details["overlap_ids"] == [1]


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_like_strings_are_real_ids(backend: str) -> None:
    frame = _frame(backend, ["", "missing", "__chrona_missing__", "", "missing"])
    finding = _audit(frame, (0, 1, 2), (3, 4)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_ids"] == ["", "missing"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_mixed_numeric_types_are_ambiguous_even_with_exact_witness(backend: str) -> None:
    dtype = object if backend == "pandas" else pl.Object
    frame = _frame(backend, [True, 1, "shared", "shared"], dtype=dtype)
    assert _audit(frame, (0,), (1,)).overall is Verdict.UNDETERMINED
    finding = _audit(frame, (0, 2), (1, 3)).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["ambiguous_numeric_ids"] is True
    assert finding.evidence.details["overlap_ids"] == ["shared"]
    assert _audit(frame, (0, 2), (1, 3), goal="future_time").overall is Verdict.UNDETERMINED


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsorted_split_positions_and_bounded_repeated_witnesses(backend: str) -> None:
    ids = [f"id-{i}" for i in range(15)]
    frame = _frame(backend, ids + ids + ids)
    if backend == "pandas":
        frame.index = list(range(100, 145))[::-1]
        frame["t"] = 0
    else:
        frame = frame.with_columns(pl.lit(0).alias("t"))
    before = Frame(frame)
    original_ids = before.column("entity")
    train = tuple(range(14, -1, -1)) + tuple(range(15, 30))
    test = tuple(range(44, 29, -1))
    report = _audit(frame, train, test)
    assert report.overall is Verdict.LEAK
    evidence = report.findings[0].evidence
    assert evidence is not None
    details = evidence.details
    assert details["overlap_count"] == 15
    assert details["overlap_ids"] == ids[::-1][:10]
    assert details["train_rows"] == list(train[:10])
    assert details["test_rows"] == list(test[:10])
    assert _audit(frame, train, test).to_json() == report.to_json()
    assert Frame(frame).column("entity") == original_ids


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(
    "train,test",
    [((0, 0), (1,)), ((0,), (0,)), ((0,), (3,))],
)
def test_invalid_split_refused_by_public_contract(
    backend: str, train: tuple[int, ...], test: tuple[int, ...]
) -> None:
    report = _audit(_frame(backend, ["A", "B"]), train, test)
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert all(finding.reason is Reason.SPLIT_INVALID for finding in report.findings)
    assert report.scope["detectors_run"] == []


@pytest.mark.parametrize("backend", BACKENDS)
def test_nanosecond_temporal_ids_do_not_alias(backend: str) -> None:
    times = [1_700_000_000_000_000_000, 1_700_000_000_000_000_001]
    if backend == "pandas":
        frame = _frame(backend, list(pd.to_datetime(times, unit="ns")))
    else:
        frame = _frame(backend, times).with_columns(pl.col("entity").cast(pl.Datetime("ns")))
    finding = _audit(frame, (0,), (1,)).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT


def test_numpy_array_wrappers_remain_unknown() -> None:
    frame = _frame("pandas", [np.array([1]), np.array(1)], dtype=object)
    assert _audit(frame, (0,), (1,)).overall is Verdict.UNDETERMINED
