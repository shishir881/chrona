"""LK203 core verdicts and reproducible entity-overlap evidence."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore, SplitIndices
from chrona.detectors.lk203_entity_overlap import EntityOverlapDetector
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, entities: list[Any]) -> Any:
    data = {"entity": entities, "t": list(range(len(entities))), "y": [0] * len(entities)}
    return pd.DataFrame(data) if backend == "pandas" else pl.DataFrame(data)


def _audit(data: Any, split: SplitIndices | None, **kwargs: Any) -> chrona.AuditReport:
    options = {"goal": "new_entities", "entity": "entity", **kwargs}
    return chrona.audit(data, target="y", time="t", split=split, detectors=["LK203"], **options)


def _split(train: tuple[int, ...], test: tuple[int, ...]) -> SplitIndices:
    return SplitIndices.from_positions(train, test)


@pytest.mark.parametrize("backend", BACKENDS)
def test_shared_entities_prove_leak(backend: str) -> None:
    data = _frame(backend, ["B", "A", "B", "C", "A", "B", "D"])
    split = _split((0, 1, 2, 3), (4, 5, 6))
    report = _audit(data, split, seed=42)
    finding = report.findings[0]
    assert report.overall is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.kind == "entity_overlap"
    assert finding.evidence.seed == 42
    assert finding.evidence.details["overlap_count"] == 2
    assert finding.evidence.details["overlap_ids"] == ["B", "A"]
    assert finding.evidence.details["overlap_id_types"] == ["str", "str"]
    assert finding.evidence.details["train_rows"] == [0, 1]
    assert finding.evidence.details["test_rows"] == [5, 4]
    assert finding.evidence.details["count_is_lower_bound"] is False
    assert report.to_json() == _audit(data, split, seed=42).to_json()


@pytest.mark.parametrize("backend", BACKENDS)
def test_disjoint_entities_clear(backend: str) -> None:
    data = _frame(backend, ["A", "A", "B", "C", "A"])
    # The unused final row belongs to a training entity.
    finding = _audit(data, _split((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.CLEAR
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_count"] == 0


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("test_entity", ["A", "B"])
def test_future_time_overlap_is_informational(backend: str, test_entity: str) -> None:
    data = _frame(backend, ["A", test_entity])
    finding = _audit(data, _split((0,), (1,)), goal="future_time").findings[0]
    assert finding.verdict is Verdict.CLEAR
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_count"] == int(test_entity == "A")
    assert finding.fix is None


@pytest.mark.parametrize("backend", BACKENDS)
def test_sample_is_capped_but_count_is_complete(backend: str) -> None:
    ids = list(range(12))
    data = _frame(backend, ids + ids[::-1])
    finding = _audit(data, _split(tuple(range(12)), tuple(range(12, 24)))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_count"] == 12
    assert finding.evidence.details["overlap_ids"] == list(range(10))


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("goal", ["new_entities", "future_time"])
def test_missing_keys_without_proof_are_undetermined(backend: str, goal: str) -> None:
    data = _frame(backend, ["A", None, "B", None])
    finding = _audit(data, _split((0, 1), (2, 3)), goal=goal).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT


@pytest.mark.parametrize("backend", BACKENDS)
def test_known_overlap_wins_over_missing_keys(backend: str) -> None:
    data = _frame(backend, ["A", None, "A", None])
    finding = _audit(data, _split((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_count"] == 1
    assert finding.evidence.details["invalid_entity_rows"] == 2
    assert finding.evidence.details["count_is_lower_bound"] is True


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsupported_composite_ids_are_undetermined(backend: str) -> None:
    data = _frame(backend, [[1], [1]])
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT


@pytest.mark.parametrize("backend", BACKENDS)
def test_byte_ids_prove_exact_overlap(backend: str) -> None:
    data = _frame(backend, [b"A", b"A"])
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_id_types"] == ["bytes"]


def test_numpy_scalar_and_python_integer_share_identity() -> None:
    data = _frame("pandas", [1, 1])
    data["entity"] = pd.Series([np.int64(1), 1], dtype=object)
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["overlap_ids"] == [1]


def test_single_element_ndarrays_are_not_scalar_entity_ids() -> None:
    data = _frame("pandas", [np.array([1]), 1])
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT


def test_mixed_numeric_id_collision_is_undetermined() -> None:
    data = _frame("pandas", [True, 1, "1", False])
    finding = _audit(data, _split((0, 3), (1, 2))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT


@pytest.mark.parametrize("backend", BACKENDS)
def test_temporal_ids_are_undetermined_without_exact_representation(backend: str) -> None:
    data = _frame(backend, [datetime(2024, 1, 1)] * 2)
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED


def test_distinct_string_and_numeric_ids_do_not_collide() -> None:
    data = _frame("pandas", ["1", 1])
    finding = _audit(data, _split((0,), (1,))).findings[0]
    assert finding.verdict is Verdict.CLEAR


def test_missing_context() -> None:
    data = _frame("pandas", ["A", "B"])
    assert _audit(data, None).findings[0].reason is Reason.SPLIT_NOT_GIVEN
    finding = _audit(data, _split((0,), (1,)), entity=None, goal="future_time").findings[0]
    assert finding.reason is Reason.NO_ENTITY_COLUMN


def test_defensive_context_validation() -> None:
    ctx = AuditContext(
        frame=Frame(_frame("pandas", ["A", "B"])),
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        row_semantics="origin",
        goal="new_entities",
        split=_split((0,), (1,)),
        transform_fn=None,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=30,
        evidence=EvidenceStore(),
    )
    detector = EntityOverlapDetector()
    assert detector.run(replace(ctx, entity=None)).reason is Reason.NO_ENTITY_COLUMN
    assert detector.run(replace(ctx, entity="missing")).reason is Reason.NO_ENTITY_COLUMN
    assert detector.run(replace(ctx, split=None)).reason is Reason.SPLIT_NOT_GIVEN
    assert detector.run(replace(ctx, goal="bad")).reason is Reason.GOAL_NOT_GIVEN
    for split in (_split((0,), (2,)), _split((0,), (0,)), _split((0, 0), (1,))):
        assert detector.run(replace(ctx, split=split)).reason is Reason.SPLIT_INVALID
