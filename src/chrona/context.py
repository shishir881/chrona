"""Audit context, split indices, and the detector protocol."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, ClassVar, Literal, Protocol, runtime_checkable

from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.report import Finding

FrameLike = Frame | ArrayFrame
Goal = Literal["future_time", "new_entities"]
RowSemantics = Literal["origin", "target"]


@dataclass(frozen=True, slots=True)
class SplitIndices:
    """Row positions for the train and test partitions of the original frame."""

    train: tuple[int, ...]
    test: tuple[int, ...]

    def __post_init__(self) -> None:
        for name, positions in (("train", self.train), ("test", self.test)):
            if not positions:
                raise ValueError(f"{name} split is empty")
            if any(not isinstance(position, int) or position < 0 for position in positions):
                raise ValueError(f"{name} split contains invalid positions")

    @classmethod
    def from_positions(
        cls,
        train: Sequence[int],
        test: Sequence[int],
    ) -> SplitIndices:
        return cls(tuple(train), tuple(test))

    def as_dict(self) -> dict[str, int]:
        return {"train_rows": len(self.train), "test_rows": len(self.test)}


@runtime_checkable
class FittedPipeline(Protocol):
    """Common estimator protocol; LK102 additionally requires transform at runtime."""

    def get_params(self, deep: bool = ...) -> Mapping[str, Any]: ...

    def fit(self, X: Any, y: Any = ...) -> Any: ...


@dataclass(slots=True)
class EvidenceStore:
    """Mutable measurement bag shared between detectors.

    Detectors are pure with respect to user data, but they may publish
    measurements (for example LK101's look-ahead depth) for later detectors.
    The engine serialises this store into the report's ``scope`` on request.
    """

    values: dict[str, Any] = field(default_factory=dict)

    def set(self, key: str, value: Any) -> None:
        self.values[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    def as_dict(self) -> dict[str, Any]:
        return dict(self.values)


@dataclass(frozen=True, slots=True)
class AuditContext:
    """Everything a detector is allowed to read."""

    frame: FrameLike
    target: str
    time: str
    entity: str | None
    horizon: int
    row_semantics: RowSemantics | None
    goal: Goal
    split: SplitIndices | None
    transform_fn: Callable[[Any], Any] | None
    pipeline: FittedPipeline | None
    availability_lags: Mapping[str, timedelta]
    seed: int
    time_budget_s: float
    evidence: EvidenceStore
    split_scope: Literal["global", "entity"] | None = None


@runtime_checkable
class Detector(Protocol):
    """A pure check: read the context, return exactly one finding."""

    code: ClassVar[str]
    requires: ClassVar[frozenset[str]]
    can_leak: ClassVar[bool]

    def run(self, ctx: AuditContext) -> Finding: ...
