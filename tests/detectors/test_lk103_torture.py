"""Awkward datetime axes and feature values for the publication-lag proof."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from functools import partial
from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest

import chrona
from chrona.backends.frames import Frame
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")
START = datetime(2024, 1, 1)


def _native(backend: str, values: dict[str, Any]) -> Any:
    return pd.DataFrame(values) if backend == "pandas" else pl.DataFrame(values)


def _data(
    backend: str, times: list[datetime | None], entities: list[str | None] | None = None
) -> Any:
    return _native(
        backend,
        {
            "t": times,
            "entity": entities if entities is not None else ["A"] * len(times),
            "x": [float(i + 1) for i in range(len(times))],
            "y": [0.0] * len(times),
        },
    )


def _audit(
    data: Any,
    transform: Any,
    *,
    semantics: str = "origin",
    horizon: int = 2,
    lags: dict[str, str] | None = None,
) -> chrona.AuditReport:
    return chrona.audit(
        data,
        target="y",
        time="t",
        entity="entity",
        horizon=horizon,
        row_semantics=semantics,
        availability_lags=lags or {"x": "6h"},
        transform_fn=transform,
        detectors=["LK103"],
    )


def _shift(data: Any, steps: int, column: str = "x") -> Any:
    return (
        nw.from_native(data)
        .sort(["entity", "t"])
        .select("entity", "t", nw.col(column).shift(steps).over("entity").alias("feature"))
        .to_native()
    )


def _by_elapsed_time(data: Any, delays: dict[str, int]) -> Any:
    """Read the latest same-entity observation no later than the requested time."""
    frame = Frame(data)
    times = [t.astimezone(UTC) if t.tzinfo is not None else t for t in frame.column("t")]
    entities = frame.column("entity")
    values = frame.column("x")
    features = []
    for entity, timestamp in zip(entities, times, strict=True):
        cutoff = timestamp - timedelta(hours=delays[entity])
        positions = [
            i
            for i, (e, t) in enumerate(zip(entities, times, strict=True))
            if e == entity and t <= cutoff
        ]
        features.append(values[max(positions, key=times.__getitem__)] if positions else None)
    native = nw.from_native(data)
    return (
        native.with_columns(nw.new_series("feature", features, backend=native.implementation))
        .select("entity", "t", "feature")
        .sort(["entity", "t"])
        .to_native()
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("steps,expected", [(8, Verdict.CLEAR), (7, Verdict.LEAK)])
def test_timezone_reordered_exact_target_boundary(
    backend: str, steps: int, expected: Verdict
) -> None:
    start = START.replace(tzinfo=timezone(timedelta(hours=5, minutes=45)))
    data = _data(backend, [start + timedelta(hours=i) for i in reversed(range(32))])
    finding = _audit(data, partial(_shift, steps=steps), semantics="target").findings[0]
    assert finding.verdict is expected
    if expected is Verdict.LEAK:
        assert finding.evidence is not None
        e = finding.evidence.details
        origin = datetime.fromisoformat(e["origin"])
        start_bound = datetime.fromisoformat(e["window_start_exclusive"])
        end = datetime.fromisoformat(e["window_end_inclusive"])
        assert end - origin == timedelta(hours=2)
        assert origin - start_bound == timedelta(hours=6)
        assert origin.utcoffset() == timedelta(0)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("hours,expected", [(6, Verdict.CLEAR), (5, Verdict.LEAK)])
def test_irregular_origin_uses_elapsed_publication_delay(
    backend: str, hours: int, expected: Verdict
) -> None:
    ticks = [0, 1, 3, 5, 6, 8, 10, 11, 13, 14, 17, 19, 20, 22, 24, 25, 27, 28, 30, 31]
    data = _data(backend, [START + timedelta(hours=i) for i in reversed(ticks)])
    assert _audit(data, partial(_by_elapsed_time, delays={"A": hours})).overall is expected


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("b_delay,expected", [(10, Verdict.CLEAR), (8, Verdict.LEAK)])
def test_unequal_entity_cadence(backend: str, b_delay: int, expected: Verdict) -> None:
    times = [START + timedelta(hours=i) for i in range(24)] + [
        START + timedelta(hours=2 * i) for i in range(24)
    ]
    data = _data(backend, times, ["A"] * 24 + ["B"] * 24)
    finding = _audit(
        data, partial(_by_elapsed_time, delays={"A": 8, "B": b_delay}), semantics="target"
    ).findings[0]
    assert finding.verdict is expected
    if expected is Verdict.LEAK:
        assert finding.evidence is not None
        assert finding.evidence.details["entity"] == "B"
        assert finding.evidence.details["required_lag"] == "10:00:00"


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("steps,expected", [(6, Verdict.CLEAR), (0, Verdict.LEAK)])
def test_categorical_lag_with_missing_values(backend: str, steps: int, expected: Verdict) -> None:
    times = [START + timedelta(hours=i) for i in range(32)]
    data = _data(backend, times)
    native = nw.from_native(data)
    data = native.with_columns(
        nw.new_series(
            "category",
            [None if i % 7 == 0 else ("a" if i % 2 else "b") for i in range(32)],
            backend=native.implementation,
        ).cast(nw.Categorical)
    ).to_native()
    # Sampled origins at positions 9, 15 and 24 are nonmissing.
    assert (
        _audit(
            data, partial(_shift, steps=steps, column="category"), lags={"category": "6h"}
        ).overall
        is expected
    )


def _two_features(data: Any) -> Any:
    return (
        nw.from_native(data)
        .select(
            "entity",
            "t",
            nw.col("x").shift(6).over("entity").alias("honest"),
            nw.col("z").shift(11).over("entity").alias("late"),
        )
        .to_native()
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_multiple_lags_attribute_the_correct_column(backend: str) -> None:
    data = _data(backend, [START + timedelta(hours=i) for i in range(48)])
    data = nw.from_native(data).with_columns((nw.col("x") * 10).alias("z")).to_native()
    finding = _audit(data, _two_features, lags={"x": "6h", "z": "12h"}).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["column"] == "z"
    assert finding.evidence.details["feature"] == "late"


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(
    "problem,reason",
    [
        ("missing_time", Reason.LAG_UNRESOLVABLE),
        ("missing_entity", Reason.LAG_UNRESOLVABLE),
        ("duplicate", Reason.ROWS_NOT_ALIGNABLE),
    ],
)
def test_invalid_keys_are_inconclusive(backend: str, problem: str, reason: Reason) -> None:
    times: list[datetime | None] = [START + timedelta(hours=i) for i in range(12)]
    entities: list[str | None] = ["A"] * 12
    if problem == "missing_time":
        times[0] = None
    elif problem == "missing_entity":
        entities[0] = None
    else:
        times[1] = times[0]
    finding = _audit(_data(backend, times, entities), partial(_shift, steps=0)).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is reason


def _missing_keys(data: Any) -> Any:
    return nw.from_native(data).select(nw.col("x").alias("feature")).to_native()


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_output_keys_are_inconclusive(backend: str) -> None:
    result = _audit(_data(backend, [START + timedelta(hours=i) for i in range(12)]), _missing_keys)
    assert result.overall is Verdict.UNDETERMINED
    assert result.findings[0].reason is Reason.ROWS_NOT_ALIGNABLE


def _signed_infinity(data: Any) -> Any:
    return (
        nw.from_native(data)
        .select(
            "entity",
            "t",
            nw.when(nw.col("x") >= 0)
            .then(nw.lit(float("inf")))
            .otherwise(nw.lit(float("-inf")))
            .alias("feature"),
        )
        .to_native()
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_infinite_witness_values_are_distinguishable(backend: str) -> None:
    finding = _audit(
        _data(backend, [START + timedelta(hours=i) for i in range(24)]), _signed_infinity
    ).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["before_value"] == "+inf"
    assert finding.evidence.details["after_value"] == "-inf"


def test_outside_window_scalar_type_changes_invalidate_a_trial() -> None:
    from chrona.detectors.lk103_publication_lag import _effective_change

    assert not _effective_change([1, 2], [1.0, 3], (1,))
    assert not _effective_change([None, 2], [float("nan"), 3], (1,))
    assert _effective_change([1, 2], [1, 3], (1,))


@pytest.mark.parametrize("backend", BACKENDS)
def test_target_cadence_uses_utc_across_dst(backend: str) -> None:
    from zoneinfo import ZoneInfo

    start = datetime(2024, 3, 9, 18, tzinfo=UTC)
    zone = ZoneInfo("America/New_York")
    times = [(start + timedelta(hours=i)).astimezone(zone) for i in range(32)]
    data = _data(backend, times)
    assert _audit(data, partial(_shift, steps=8), semantics="target").overall is Verdict.CLEAR


def _global_lag(data: Any) -> Any:
    return (
        nw.from_native(data)
        .sort("t")
        .select("t", nw.col("x").shift(6).alias("feature"))
        .to_native()
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_global_series_without_entity_key(backend: str) -> None:
    data = _data(backend, [START + timedelta(hours=i) for i in range(24)])
    report = chrona.audit(
        data,
        target="y",
        time="t",
        row_semantics="origin",
        transform_fn=_global_lag,
        availability_lags={"x": "6h"},
        detectors=["LK103"],
    )
    assert report.overall is Verdict.CLEAR
