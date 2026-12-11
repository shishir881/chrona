"""Context, split, evidence store, and detector protocol tests."""

from __future__ import annotations

from typing import Any

import pytest

from chrona.context import AuditContext, EvidenceStore, FittedPipeline, SplitIndices
from chrona.detectors.lk000_fake import FakeDetector


def test_split_indices_accepts_positions() -> None:
    split = SplitIndices.from_positions([0, 1], [2, 3])
    assert split.train == (0, 1)
    assert split.test == (2, 3)
    assert split.as_dict() == {"train_rows": 2, "test_rows": 2}


@pytest.mark.parametrize(
    ("train", "test"),
    [
        ((), (1,)),
        ((0,), ()),
        ((-1,), (1,)),
        ((0.0,), (1,)),  # type: ignore[arg-type]
    ],
)
def test_split_indices_rejects_bad_input(train: Any, test: Any) -> None:
    with pytest.raises(ValueError):
        SplitIndices(train, test)


def test_evidence_store_roundtrip() -> None:
    store = EvidenceStore()
    assert store.get("missing") is None
    assert store.get("missing", 7) == 7
    store.set("lookahead_depth", 3)
    assert store.get("lookahead_depth") == 3
    assert store.as_dict() == {"lookahead_depth": 3}


def test_fake_detector_is_a_detector() -> None:
    detector = FakeDetector()
    assert detector.code == "LK000"
    assert detector.requires == frozenset()
    assert detector.can_leak is True


class _Pipeline:
    def get_params(self, deep: bool = True) -> dict[str, Any]:
        del deep
        return {}

    def fit(self, X: Any, y: Any = None) -> _Pipeline:
        del X, y
        return self

    def predict(self, X: Any) -> list[int]:
        return [0 for _ in X]


def test_fitted_pipeline_protocol() -> None:
    assert isinstance(_Pipeline(), FittedPipeline)


def test_audit_context_is_frozen() -> None:
    from dataclasses import FrozenInstanceError

    from tests.conftest import pandas_frame

    from chrona.backends.frames import Frame

    context = AuditContext(
        frame=Frame(pandas_frame()),
        target="y",
        time="t",
        entity="entity",
        horizon=1,
        row_semantics="origin",
        goal="future_time",
        split=None,
        transform_fn=None,
        pipeline=None,
        availability_lags={},
        seed=0,
        time_budget_s=1.0,
        evidence=EvidenceStore(),
    )
    with pytest.raises(FrozenInstanceError):
        context.seed = 1  # type: ignore[misc]
