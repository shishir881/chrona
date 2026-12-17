"""Pandas/polars parity for alteration orchestration."""

from __future__ import annotations

from datetime import datetime

from tests.conftest import pandas_frame, polars_frame

from chrona.backends.frames import Frame
from chrona.perturb import alter_at_cutoffs, select_cutoffs


def _stamp(value: datetime) -> float:
    return value.timestamp()


def test_trials_match_across_backends() -> None:
    pandas = Frame(pandas_frame())
    polars = Frame(polars_frame())
    pandas_before = pandas.row_hashes(pandas.columns())
    polars_before = polars.row_hashes(polars.columns())

    pandas_cutoffs = select_cutoffs(pandas, entity="entity", time="t", quantiles=(0.3, 0.5, 0.8))
    polars_cutoffs = select_cutoffs(polars, entity="entity", time="t", quantiles=(0.3, 0.5, 0.8))
    pandas_trials = alter_at_cutoffs(
        pandas,
        pandas_cutoffs,
        time="t",
        entity="entity",
        columns=["y", "cat"],
        seed=11,
    )
    polars_trials = alter_at_cutoffs(
        polars,
        polars_cutoffs,
        time="t",
        entity="entity",
        columns=["y", "cat"],
        seed=11,
    )

    assert len(pandas_trials) == len(polars_trials) == len(pandas_cutoffs) * 3
    for left, right in zip(pandas_trials, polars_trials, strict=True):
        assert left.entity == right.entity
        assert _stamp(left.cutoff) == _stamp(right.cutoff)
        assert left.quantile == right.quantile
        assert left.mode == right.mode
        assert left.seed == right.seed
        assert left.frame.row_hashes(left.frame.columns()) == right.frame.row_hashes(
            right.frame.columns()
        )

    assert pandas.row_hashes(pandas.columns()) == pandas_before
    assert polars.row_hashes(polars.columns()) == polars_before


def test_global_alteration_trials_match_across_backends() -> None:
    pandas = Frame(pandas_frame())
    polars = Frame(polars_frame())
    pandas_cutoffs = select_cutoffs(pandas, entity=None, time="t", quantiles=(0.5,))
    polars_cutoffs = select_cutoffs(polars, entity=None, time="t", quantiles=(0.5,))
    pandas_trials = alter_at_cutoffs(
        pandas,
        pandas_cutoffs,
        time="t",
        entity=None,
        columns=["y", "cat"],
        modes=("flip", "missing", "noise"),
        seed=4,
    )
    polars_trials = alter_at_cutoffs(
        polars,
        polars_cutoffs,
        time="t",
        entity=None,
        columns=["y", "cat"],
        modes=("flip", "missing", "noise"),
        seed=4,
    )

    assert len(pandas_trials) == len(polars_trials) == 3
    assert [trial.mode for trial in pandas_trials] == ["noise", "flip", "missing"]
    for left, right in zip(pandas_trials, polars_trials, strict=True):
        assert left.entity is None is right.entity
        assert _stamp(left.cutoff) == _stamp(right.cutoff)
        assert left.quantile == right.quantile
        assert left.mode == right.mode
        assert left.seed == right.seed
        assert left.frame.row_hashes(left.frame.columns()) == right.frame.row_hashes(
            right.frame.columns()
        )


def test_empty_columns_and_invalid_modes_match() -> None:
    pandas = Frame(pandas_frame())
    polars = Frame(polars_frame())
    pandas_cutoffs = select_cutoffs(pandas, entity="entity", time="t", quantiles=(0.5,))
    polars_cutoffs = select_cutoffs(polars, entity="entity", time="t", quantiles=(0.5,))
    assert (
        alter_at_cutoffs(
            pandas,
            pandas_cutoffs,
            time="t",
            entity="entity",
            columns=[],
        )
        == alter_at_cutoffs(
            polars,
            polars_cutoffs,
            time="t",
            entity="entity",
            columns=[],
        )
        == ()
    )
