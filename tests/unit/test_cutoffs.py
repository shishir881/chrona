"""Cutoff selection: per-entity quantiles, determinism, and deduplication."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import polars as pl
import pytest
from tests.conftest import START, pandas_frame, polars_frame

from chrona.backends.frames import Frame
from chrona.perturb import DEFAULT_QUANTILES, CutoffSpec, select_cutoffs
from chrona.perturb.cutoffs import plan_lookahead_cutoffs


def _frame(backend: str, rows: list[tuple[object, str, float]]) -> Frame:
    data = {
        "t": [row[0] for row in rows],
        "entity": [row[1] for row in rows],
        "y": [row[2] for row in rows],
    }
    if backend == "pandas":
        return Frame(pd.DataFrame(data))
    return Frame(pl.DataFrame(data))


def _keys(specs: tuple[CutoffSpec, ...]) -> list[tuple[object, object, float]]:
    return [(spec.entity, spec.time, spec.quantile) for spec in specs]


def test_default_quantiles_are_the_playbook_values() -> None:
    assert DEFAULT_QUANTILES == (0.3, 0.5, 0.8)


def test_per_entity_cutoffs_use_each_entity_axis() -> None:
    frame = Frame(pandas_frame())
    specs = select_cutoffs(frame, entity="entity", time="t")

    assert len(specs) == 6
    assert [(spec.entity, spec.quantile) for spec in specs] == [
        ("A", 0.3),
        ("B", 0.3),
        ("A", 0.5),
        ("B", 0.5),
        ("A", 0.8),
        ("B", 0.8),
    ]
    # Entity A has times 00, 02, 04, 06, 08, 10.
    assert specs[0].time == START + timedelta(hours=2)
    assert specs[2].time == START + timedelta(hours=4)
    assert specs[4].time == START + timedelta(hours=8)
    # Entity B has times 01, 03, 05, 07, 09, 11.
    assert specs[1].time == START + timedelta(hours=3)
    assert specs[3].time == START + timedelta(hours=5)
    assert specs[5].time == START + timedelta(hours=9)


def test_global_cutoffs_when_entity_is_absent() -> None:
    frame = Frame(pandas_frame())
    specs = select_cutoffs(frame, entity=None, time="t")

    assert len(specs) == 3
    assert [spec.entity for spec in specs] == [None, None, None]
    assert [spec.quantile for spec in specs] == [0.3, 0.5, 0.8]
    assert specs[0].time == START + timedelta(hours=3)
    assert specs[1].time == START + timedelta(hours=5)
    assert specs[2].time == START + timedelta(hours=8)


def test_reversed_rows_produce_the_same_cutoffs() -> None:
    normal = Frame(pandas_frame())
    reversed_frame = Frame(pandas_frame().iloc[::-1])
    normal_specs = select_cutoffs(normal, entity="entity", time="t")
    reversed_specs = select_cutoffs(reversed_frame, entity="entity", time="t")

    assert sorted(_keys(normal_specs), key=str) == sorted(_keys(reversed_specs), key=str)


def test_duplicate_cutoffs_are_collapsed() -> None:
    rows = [
        (START, "A", 0.0),
        (START + timedelta(hours=1), "A", 1.0),
        (START + timedelta(hours=2), "A", 2.0),
    ]
    specs = select_cutoffs(_frame("pandas", rows), entity="entity", time="t")

    assert [spec.quantile for spec in specs] == [0.3, 0.5]
    assert specs[0].time == START
    assert specs[1].time == START + timedelta(hours=1)


def test_single_row_entity_has_one_cutoff() -> None:
    rows = [(START, "A", 0.0)]
    specs = select_cutoffs(_frame("pandas", rows), entity="entity", time="t")

    assert len(specs) == 1
    assert specs[0].time == START
    assert specs[0].quantile == 0.3


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_missing_timestamps_are_ignored(backend: str) -> None:
    missing = pd.NaT if backend == "pandas" else None
    rows = [
        (START, "A", 0.0),
        (missing, "A", 1.0),
        (START + timedelta(hours=1), "A", 2.0),
        (START + timedelta(hours=2), "A", 3.0),
        (START + timedelta(hours=3), "A", 4.0),
    ]
    frame = _frame(backend, rows)
    specs = select_cutoffs(frame, entity="entity", time="t")

    assert [spec.time for spec in specs] == [
        START,
        START + timedelta(hours=1),
        START + timedelta(hours=2),
    ]


def test_entities_without_timestamps_are_skipped() -> None:
    missing = pd.NaT
    rows = [
        (missing, "A", 0.0),
        (START, "B", 1.0),
        (START + timedelta(hours=1), "B", 2.0),
        (START + timedelta(hours=2), "B", 3.0),
    ]
    specs = select_cutoffs(_frame("pandas", rows), entity="entity", time="t")

    assert {spec.entity for spec in specs} == {"B"}


def test_pandas_and_polars_match() -> None:
    pandas_specs = select_cutoffs(Frame(pandas_frame()), entity="entity", time="t")
    polars_specs = select_cutoffs(Frame(polars_frame()), entity="entity", time="t")

    assert len(pandas_specs) == len(polars_specs)
    for left, right in zip(pandas_specs, polars_specs, strict=True):
        assert left.entity == right.entity
        assert left.quantile == right.quantile
        assert left.time == right.time


def test_repeated_calls_are_deterministic() -> None:
    frame = Frame(pandas_frame())
    first = select_cutoffs(frame, entity="entity", time="t")
    second = select_cutoffs(frame, entity="entity", time="t")
    assert first == second


def test_custom_quantiles_are_honoured() -> None:
    specs = select_cutoffs(Frame(pandas_frame()), entity="entity", time="t", quantiles=(0.0, 1.0))
    assert [spec.quantile for spec in specs] == [0.0, 0.0, 1.0, 1.0]
    assert specs[0].time == START
    assert specs[-1].time == START + timedelta(hours=11)


def test_empty_quantiles_returns_nothing() -> None:
    assert select_cutoffs(Frame(pandas_frame()), entity="entity", time="t", quantiles=()) == ()


def test_empty_frame_returns_nothing() -> None:
    frame = Frame(pandas_frame().iloc[0:0])
    assert select_cutoffs(frame, entity="entity", time="t") == ()


def test_invalid_quantile_raises() -> None:
    with pytest.raises(Exception, match="quantile out of range"):
        select_cutoffs(Frame(pandas_frame()), entity="entity", time="t", quantiles=(1.5,))


def test_missing_columns_raise() -> None:
    frame = Frame(pandas_frame())
    with pytest.raises(Exception, match="time column not found"):
        select_cutoffs(frame, entity="entity", time="nope")
    with pytest.raises(Exception, match="entity column not found"):
        select_cutoffs(frame, entity="nope", time="t")


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_lookahead_plan_covers_tail_and_rare_origins_per_entity(backend: str) -> None:
    rows = [
        (i * cadence, entity, 1000.0 if i == 41 else float(i))
        for entity, cadence in (("A", 1), ("B", 2))
        for i in reversed(range(100))
    ]
    frame = _frame(backend, rows)
    kwargs = dict(entity="entity", time="t", columns=("y",), seed=7, time_budget_s=60)
    plan = plan_lookahead_cutoffs(frame, **kwargs)
    assert plan == plan_lookahead_cutoffs(frame, **kwargs)
    assert plan.base == select_cutoffs(frame, entity="entity", time="t")
    assert plan.eligible_boundaries == 198
    assert len(plan.supplemental) == 12
    selected = {(spec.entity, spec.time) for spec in plan.supplemental}
    assert {("A", 98), ("B", 196), ("A", 41), ("B", 82)} <= selected
    assert len(selected) == len(plan.supplemental)
    assert not selected.intersection((spec.entity, spec.time) for spec in plan.base)
    assert plan != plan_lookahead_cutoffs(frame, **{**kwargs, "seed": 8})
    short = plan_lookahead_cutoffs(frame, **{**kwargs, "time_budget_s": 10})
    assert len(short.supplemental) == 6
    assert {("A", 98), ("B", 196), ("A", 41), ("B", 82)} <= {
        (spec.entity, spec.time) for spec in short.supplemental
    }


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_lookahead_plan_preserves_exact_final_usable_nanosecond(backend: str) -> None:
    ticks = [pd.Timestamp(START).value + index for index in range(24)]
    if backend == "pandas":
        native = pd.DataFrame({"t": pd.to_datetime(ticks, unit="ns"), "x": range(24)})
    else:
        native = pl.DataFrame({"t": pl.Series(ticks).cast(pl.Datetime("ns")), "x": range(24)})
    frame = Frame(native)
    plan = plan_lookahead_cutoffs(
        frame, entity=None, time="t", columns=("x",), seed=0, time_budget_s=60
    )
    assert plan.eligible_boundaries == 23
    assert plan.supplemental[0].time == frame.time_values("t")[22]
    assert str(plan.supplemental[0].time) == "2024-01-01T00:00:00.000000022"
