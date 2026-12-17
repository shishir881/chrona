"""Pandas/polars parity for output alignment and comparison."""

from __future__ import annotations

import math
from datetime import timedelta
from typing import Any

import pandas as pd
import polars as pl
import pytest
from tests.conftest import START, pandas_frame, polars_frame

from chrona.perturb import ComparisonResult, compare_outputs
from chrona.report import Reason

KEYS = ["entity", "t"]


def _small_pandas(values: list[Any]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "t": [START + timedelta(hours=index) for index in range(len(values))],
            "entity": ["A"] * len(values),
            "y": values,
        }
    )


def _small_polars(values: list[Any]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "t": [START + timedelta(hours=index) for index in range(len(values))],
            "entity": ["A"] * len(values),
            "y": pl.Series(values, dtype=pl.Float64),
        }
    )


def test_equal_and_reordered_parity() -> None:
    pandas_result = compare_outputs(
        pandas_frame(),
        pandas_frame().iloc[::-1],
        keys=KEYS,
    )
    polars_result = compare_outputs(
        polars_frame(),
        polars_frame().reverse(),
        keys=KEYS,
    )
    cross_result = compare_outputs(pandas_frame(), polars_frame(), keys=KEYS)

    assert pandas_result == polars_result == cross_result == ComparisonResult(equal=True)


def test_changed_values_parity_after_reordering() -> None:
    target = START + timedelta(hours=5)
    pandas_changed = pandas_frame()
    pandas_changed.loc[pandas_changed["t"] == target, "y"] = 999.0
    pandas_changed.loc[pandas_changed["t"] == target, "x"] = 999

    polars_changed = polars_frame().with_columns(
        pl.when(pl.col("t") == target).then(999.0).otherwise(pl.col("y")).alias("y"),
        pl.when(pl.col("t") == target).then(999).otherwise(pl.col("x")).alias("x"),
    )

    pandas_result = compare_outputs(
        pandas_frame(),
        pandas_changed.iloc[::-1],
        keys=KEYS,
        columns=["x", "y"],
    )
    polars_result = compare_outputs(
        polars_frame(),
        polars_changed.reverse(),
        keys=KEYS,
        columns=["x", "y"],
    )
    cross_result = compare_outputs(
        pandas_frame(),
        polars_changed,
        keys=KEYS,
        columns=["x", "y"],
    )

    assert pandas_result == polars_result == cross_result
    assert not pandas_result.equal
    assert pandas_result.alignable
    assert pandas_result.reason is None
    assert pandas_result.first_index == 5
    assert pandas_result.first_column == "x"
    assert pandas_result.n_diff == 1


def test_missing_and_nan_parity() -> None:
    left = [1.0, None, math.nan, 4.0]
    right = [1.0, math.nan, None, 4.0]

    pandas_result = compare_outputs(
        _small_pandas(left),
        _small_pandas(right),
        keys=KEYS,
        columns=["y"],
    )
    polars_result = compare_outputs(
        _small_polars(left),
        _small_polars(right),
        keys=KEYS,
        columns=["y"],
    )
    cross_result = compare_outputs(
        _small_pandas(left),
        _small_polars(right),
        keys=KEYS,
        columns=["y"],
    )

    assert pandas_result == polars_result == cross_result == ComparisonResult(equal=True)

    pandas_missing = compare_outputs(
        _small_pandas(left),
        _small_pandas([1.0, 0.0, math.nan, 4.0]),
        keys=KEYS,
        columns=["y"],
    )
    polars_missing = compare_outputs(
        _small_polars(left),
        _small_polars([1.0, 0.0, math.nan, 4.0]),
        keys=KEYS,
        columns=["y"],
    )
    assert pandas_missing == polars_missing
    assert pandas_missing.first_index == 1
    assert pandas_missing.first_column == "y"
    assert pandas_missing.n_diff == 1


def test_tolerance_parity() -> None:
    left = [1.0, 2.0]
    close = [1.0 + 5e-10, 2.0]
    pandas_result = compare_outputs(
        _small_pandas(left),
        _small_pandas(close),
        keys=KEYS,
        columns=["y"],
    )
    polars_result = compare_outputs(
        _small_polars(left),
        _small_polars(close),
        keys=KEYS,
        columns=["y"],
    )
    assert pandas_result == polars_result
    assert pandas_result.equal

    pandas_tight = compare_outputs(
        _small_pandas(left),
        _small_pandas(close),
        keys=KEYS,
        columns=["y"],
        rtol=0.0,
        atol=1e-12,
    )
    polars_tight = compare_outputs(
        _small_polars(left),
        _small_polars(close),
        keys=KEYS,
        columns=["y"],
        rtol=0.0,
        atol=1e-12,
    )
    assert pandas_tight == polars_tight
    assert not pandas_tight.equal
    assert pandas_tight.reason is None


@pytest.mark.parametrize("scenario", ["height", "duplicate", "missing_key", "schema"])
def test_unalignable_results_have_parity(scenario: str) -> None:
    pandas_left = pandas_frame()
    polars_left = polars_frame()
    if scenario == "height":
        pandas_right = pandas_left.iloc[:-1]
        polars_right = polars_left.head(pandas_left.shape[0] - 1)
        keys = KEYS
        columns = None
    elif scenario == "duplicate":
        pandas_right = pandas_left
        polars_right = polars_left
        keys = ["entity"]
        columns = None
    elif scenario == "missing_key":
        pandas_right = pandas_left.drop(columns=["x"])
        polars_right = polars_left.drop("x")
        keys = ["x"]
        columns = None
    else:
        pandas_right = pandas_left.drop(columns=["x"]).assign(z=1)
        polars_right = polars_left.drop("x").with_columns(pl.lit(1).alias("z"))
        keys = KEYS
        columns = None

    pandas_result = compare_outputs(
        pandas_left,
        pandas_right,
        keys=keys,
        columns=columns,
    )
    polars_result = compare_outputs(
        polars_left,
        polars_right,
        keys=keys,
        columns=columns,
    )

    assert pandas_result == polars_result
    assert not pandas_result.equal
    assert pandas_result.reason is Reason.ROWS_NOT_ALIGNABLE
    assert pandas_result.message
