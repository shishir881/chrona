"""Alteration orchestration: modes, cutoffs, seeds, metadata, and immutability."""

from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd
import pytest
from tests.conftest import START, pandas_frame

from chrona.backends._common import values_equal
from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.perturb import (
    DEFAULT_MODES,
    AlterationTrial,
    alter_at_cutoffs,
    select_cutoffs,
)
from chrona.perturb.cutoffs import CutoffSpec


def _rows() -> list[tuple[Any, ...]]:
    return [
        ("A", START + timedelta(hours=index), float(index + 1), index * 10) for index in range(6)
    ]


def _frame(rows: list[tuple[Any, ...]] | None = None) -> Frame:
    return Frame(
        pd.DataFrame(
            _rows() if rows is None else rows,
            columns=["entity", "t", "y", "x"],
        )
    )


def _cutoff(time: Any, quantile: float = 0.5, entity: Any = "A") -> CutoffSpec:
    return CutoffSpec(entity=entity, time=time, quantile=quantile)


def _hashes(frame: Frame, columns: list[str] | None = None) -> list[int]:
    return frame.row_hashes(frame.columns() if columns is None else columns)


def test_default_modes_are_playbook_order() -> None:
    assert DEFAULT_MODES == ("noise", "flip", "missing")


def test_all_modes_and_trial_metadata() -> None:
    frame = _frame()
    cutoff_time = START + timedelta(hours=2)
    cutoff = _cutoff(cutoff_time)
    original_hashes = _hashes(frame)

    trials = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y"],
        seed=7,
    )

    assert len(trials) == 3
    assert all(isinstance(trial, AlterationTrial) for trial in trials)
    assert [trial.mode for trial in trials] == ["noise", "flip", "missing"]
    assert [trial.seed for trial in trials] == [7, 8, 9]
    assert [trial.cutoff for trial in trials] == [cutoff_time] * 3
    assert [trial.entity for trial in trials] == ["A"] * 3
    assert [trial.quantile for trial in trials] == [0.5] * 3

    before = frame.slice_time("t", before=cutoff_time)
    for trial in trials:
        assert trial.frame is not frame
        assert _hashes(trial.frame, ["t", "entity", "x"]) == _hashes(frame, ["t", "entity", "x"])
        assert _hashes(trial.frame.slice_time("t", before=cutoff_time)) == _hashes(before)
        assert _hashes(trial.frame, ["y"]) != _hashes(frame, ["y"])

    assert [trial.frame.column("y")[3:] for trial in trials][1] == [-4.0, -5.0, -6.0]
    missing = trials[2].frame.column("y")[3:]
    assert all(
        value is None or (isinstance(value, float) and math.isnan(value)) for value in missing
    )
    assert _hashes(frame) == original_hashes


def test_multiple_cutoffs_and_entities_are_isolated() -> None:
    frame = Frame(pandas_frame())
    cutoffs = select_cutoffs(frame, entity="entity", time="t", quantiles=(0.5,))
    assert [spec.entity for spec in cutoffs] == ["A", "B"]

    trials = alter_at_cutoffs(
        frame,
        cutoffs,
        time="t",
        entity="entity",
        columns=["y"],
        modes=("flip",),
        seed=20,
    )

    assert len(trials) == 2
    assert [trial.entity for trial in trials] == ["A", "B"]
    assert [trial.seed for trial in trials] == [20, 21]

    original_t = frame.column("t")
    original_entity = frame.column("entity")
    original_y = frame.column("y")
    original_x = frame.column("x")
    for trial in trials:
        altered_y = trial.frame.column("y")
        for index in range(frame.height()):
            should_flip = (
                original_entity[index] == trial.entity and original_t[index] > trial.cutoff
            )
            if should_flip:
                assert altered_y[index] == -original_y[index]
            else:
                assert values_equal(
                    altered_y[index],
                    original_y[index],
                    rtol=0.0,
                    atol=0.0,
                )
        assert trial.frame.column("x") == original_x
        assert trial.frame.column("t") == original_t
        assert trial.frame.column("entity") == original_entity


def test_global_cutoff_applies_to_all_entities() -> None:
    frame = Frame(pandas_frame())
    cutoffs = select_cutoffs(frame, entity=None, time="t", quantiles=(0.5,))
    assert len(cutoffs) == 1
    assert cutoffs[0].entity is None

    trials = alter_at_cutoffs(
        frame,
        cutoffs,
        time="t",
        entity=None,
        columns=["y"],
        modes=("flip",),
        seed=0,
    )
    assert len(trials) == 1
    cutoff = trials[0].cutoff
    original_t = frame.column("t")
    original_y = frame.column("y")
    altered_y = trials[0].frame.column("y")
    for index in range(frame.height()):
        if original_t[index] > cutoff:
            assert altered_y[index] == -original_y[index]
        else:
            assert values_equal(
                altered_y[index],
                original_y[index],
                rtol=0.0,
                atol=0.0,
            )


def test_modes_are_canonical_and_deduplicated() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    trials = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y"],
        modes=("missing", "noise", "missing"),
        seed=3,
    )
    assert [trial.mode for trial in trials] == ["noise", "missing"]
    assert [trial.seed for trial in trials] == [3, 4]


def test_empty_modes_produce_no_trials() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    assert (
        alter_at_cutoffs(
            frame,
            (cutoff,),
            time="t",
            entity="entity",
            columns=["y"],
            modes=(),
        )
        == ()
    )


def test_empty_cutoffs_produce_no_trials() -> None:
    frame = _frame()
    assert (
        alter_at_cutoffs(
            frame,
            (),
            time="t",
            entity="entity",
            columns=["y"],
        )
        == ()
    )


def test_empty_columns_skip_all_modes() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    for columns in ([], ()):
        assert (
            alter_at_cutoffs(
                frame,
                (cutoff,),
                time="t",
                entity="entity",
                columns=columns,
            )
            == ()
        )


def test_invalid_mode_raises_even_with_empty_columns() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    with pytest.raises(ValueError, match="unknown alteration mode: explode"):
        alter_at_cutoffs(
            frame,
            (cutoff,),
            time="t",
            entity="entity",
            columns=["y"],
            modes=("flip", "explode"),  # type: ignore[arg-type]
        )
    with pytest.raises(ValueError, match="unknown alteration mode: explode"):
        alter_at_cutoffs(
            frame,
            (cutoff,),
            time="t",
            entity="entity",
            columns=[],
            modes=("explode",),  # type: ignore[arg-type]
        )


def test_repeated_calls_are_deterministic() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    first = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y", "x"],
        seed=12,
    )
    second = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y", "x"],
        seed=12,
    )

    assert len(first) == len(second)
    for left, right in zip(first, second, strict=True):
        assert left.cutoff == right.cutoff
        assert left.entity == right.entity
        assert left.quantile == right.quantile
        assert left.mode == right.mode
        assert left.seed == right.seed
        assert _hashes(left.frame) == _hashes(right.frame)


def test_base_seed_shifts_every_trial_seed() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=2))
    first = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y"],
        seed=5,
    )
    second = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y"],
        seed=6,
    )

    assert [trial.seed for trial in first] == [5, 6, 7]
    assert [trial.seed for trial in second] == [6, 7, 8]
    assert _hashes(first[0].frame) != _hashes(second[0].frame)
    assert _hashes(first[1].frame) == _hashes(second[1].frame)
    assert _hashes(first[2].frame) == _hashes(second[2].frame)


def test_cutoff_at_or_after_last_row_changes_nothing() -> None:
    frame = _frame()
    cutoff = _cutoff(START + timedelta(hours=5))
    trials = alter_at_cutoffs(
        frame,
        (cutoff,),
        time="t",
        entity="entity",
        columns=["y"],
        seed=0,
    )
    assert len(trials) == 3
    for trial in trials:
        assert trial.frame is not frame
        assert _hashes(trial.frame) == _hashes(frame)


def test_array_frame_is_supported() -> None:
    frame = ArrayFrame(
        np.array(
            [
                [0.0, 0.0, 1.0],
                [1.0, 0.0, 2.0],
                [2.0, 0.0, 3.0],
                [3.0, 1.0, 4.0],
                [4.0, 1.0, 5.0],
            ]
        ),
        columns=["t", "entity", "y"],
    )
    cutoffs = select_cutoffs(frame, entity="entity", time="t", quantiles=(0.5,))
    trials = alter_at_cutoffs(
        frame,
        cutoffs,
        time="t",
        entity="entity",
        columns=["y"],
        modes=("flip",),
        seed=0,
    )
    assert [trial.entity for trial in trials] == [0.0, 1.0]
    assert trials[0].frame.column("y") == [1.0, 2.0, -3.0, 4.0, 5.0]
    assert trials[1].frame.column("y") == [1.0, 2.0, 3.0, 4.0, -5.0]


@pytest.mark.parametrize("backend", ["pandas", "polars"])
def test_native_global_trials_match_scalar_path(
    backend: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import polars as pl

    start = START.replace(tzinfo=None)
    data = {
        "t": [
            start + timedelta(hours=2),
            start,
            None,
            start + timedelta(hours=1),
            start + timedelta(hours=3),
        ],
        "y": [2.5, -0.0, 4.0, 1.5, None],
    }
    frame = Frame(pd.DataFrame(data) if backend == "pandas" else pl.DataFrame(data))
    cutoff = CutoffSpec(entity=None, time=start, quantile=0.3)
    kwargs = dict(time="t", entity=None, columns=["y"], seed=12, preserve_schema=True)
    native = alter_at_cutoffs(frame, (cutoff,), **kwargs)
    monkeypatch.setattr(Frame, "time_positions", lambda *_args: None)
    scalar = alter_at_cutoffs(frame, (cutoff,), **kwargs)
    for left, right in zip(native, scalar, strict=True):
        assert left.future_rows == right.future_rows
        assert left.changed_columns == right.changed_columns
        assert left.seed == right.seed
        a, b = left.frame.to_native(), right.frame.to_native()
        if backend == "pandas":
            pd.testing.assert_frame_equal(a, b, check_exact=True)
        else:
            assert a.equals(b)
        assert a["y"].to_numpy().tobytes() == b["y"].to_numpy().tobytes()


@pytest.mark.parametrize("backend", ["pandas", "polars"])
@pytest.mark.parametrize("mode", DEFAULT_MODES)
def test_finite_float_alteration_matches_scalar_path(
    backend: str, mode: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    import polars as pl

    values = np.random.default_rng(2).normal(size=1024).tolist()
    values[1] = -0.0
    values[5] = 0.0
    data = {"t": list(range(len(values))), "x": values}
    frame = Frame(pd.DataFrame(data) if backend == "pandas" else pl.DataFrame(data))
    positions = list(range(3, len(values), 5))
    batched = frame.alter_rows(positions, ["x"], mode, 42)
    monkeypatch.setattr(Frame, "_finite_float_alteration", lambda *_args: None)
    scalar = frame.alter_rows(positions, ["x"], mode, 42)
    left, right = batched.to_native(), scalar.to_native()
    if backend == "pandas":
        pd.testing.assert_frame_equal(left, right, check_exact=True)
    else:
        assert left.equals(right)
    assert left["x"].to_numpy().tobytes() == right["x"].to_numpy().tobytes()
    assert frame.column("x") == values


def test_missing_entity_scope_retains_guarded_fallback() -> None:
    frame = Frame(
        pd.DataFrame(
            {"t": [0, 1, 0, 1], "entity": [None, None, "A", "A"], "x": [1.0, 2.0, 3.0, 4.0]}
        )
    )
    trials = alter_at_cutoffs(
        frame,
        (CutoffSpec(entity=None, time=0, quantile=0.0),),
        time="t",
        entity="entity",
        columns=["x"],
        modes=("flip",),
        preserve_schema=True,
    )
    assert trials[0].future_rows == 1
    assert trials[0].changed_columns == ()
    assert trials[0].frame.column("x") == frame.column("x")
