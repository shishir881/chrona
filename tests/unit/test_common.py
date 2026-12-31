"""Shared primitive tests: encoding, comparison, fingerprints, durations."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from tests.conftest import pandas_frame, polars_frame

from chrona.backends._common import (
    AlignmentError,
    FrameError,
    RowDiff,
    canonical_fingerprint,
    encode_value,
    freeze,
    hash_values,
    is_missing,
    quantile_index,
    unique_in_order,
    values_equal,
)
from chrona.duration import parse_duration


def test_missing_detection() -> None:
    assert is_missing(None)
    assert is_missing(float("nan"))
    assert is_missing(np.nan)
    assert not is_missing(0)
    assert not is_missing("")


def test_values_equal_missing_and_nan() -> None:
    assert values_equal(None, float("nan"), rtol=0, atol=0)
    assert values_equal(float("nan"), float("nan"), rtol=0, atol=0)
    assert not values_equal(None, 0.0, rtol=0, atol=0)


def test_values_equal_tolerance() -> None:
    assert values_equal(1.0, 1.0 + 1e-12, rtol=1e-9, atol=1e-12)
    assert not values_equal(1.0, 1.1, rtol=1e-9, atol=1e-12)
    assert values_equal(-0.0, 0.0, rtol=0, atol=0)
    assert values_equal(1, 1.0, rtol=0, atol=0)


def test_values_equal_datetime_timezone_awareness() -> None:
    aware = datetime(2024, 1, 1, tzinfo=UTC)
    naive = datetime(2024, 1, 1)
    assert values_equal(aware, aware, rtol=0, atol=0)
    assert not values_equal(aware, naive, rtol=0, atol=0)


def test_encode_value_is_type_aware() -> None:
    assert encode_value(1) != encode_value(1.0)
    assert encode_value(1) != encode_value(True)
    assert encode_value("1") != encode_value(1)
    assert encode_value(None) == encode_value(float("nan"))
    assert encode_value(-0.0) == encode_value(0.0)


def test_encode_value_temporal() -> None:
    assert encode_value(datetime(2024, 1, 1)) != encode_value(datetime(2024, 1, 2))
    assert encode_value(date(2024, 1, 1)) != encode_value(date(2024, 1, 2))
    assert encode_value(timedelta(hours=1)) != encode_value(timedelta(hours=2))


def test_hash_values_is_stable() -> None:
    row = [1, "a", 2.5, None, True]
    assert hash_values(row) == hash_values(row)
    assert hash_values(row) != hash_values([1, "a", 2.5, None, False])


def test_freeze_handles_containers() -> None:
    assert freeze([1, 2]) == (1, 2)
    assert freeze({"b": 2, "a": 1}) == (("a", 1), ("b", 2))
    with pytest.raises(AlignmentError):
        freeze({1, 2})


def test_quantile_index() -> None:
    assert quantile_index(10, 0.0) == 0
    assert quantile_index(10, 1.0) == 9
    assert quantile_index(10, 0.5) == 4
    assert quantile_index(1, 0.9) == 0
    with pytest.raises(FrameError):
        quantile_index(0, 0.5)
    with pytest.raises(FrameError):
        quantile_index(10, 2.0)


def test_unique_in_order() -> None:
    assert unique_in_order(["a", "b", "a", None, None]) == ["a", "b", None]


def test_negative_zero_normalisation() -> None:
    assert hash_values([-0.0]) == hash_values([0.0])


def test_row_diff_same() -> None:
    diff = RowDiff.same()
    assert diff.equal
    assert diff.first_index is None


def test_fingerprint_ndarray() -> None:
    left = np.array([1.0, 2.0])
    right = np.array([1.0, 2.0])
    assert canonical_fingerprint(left) == canonical_fingerprint(right)
    assert canonical_fingerprint(left) != canonical_fingerprint(np.array([1.0, 3.0]))
    assert canonical_fingerprint(None) == "none"


def test_fingerprint_frames_are_backend_independent() -> None:
    assert canonical_fingerprint(pandas_frame()) == canonical_fingerprint(polars_frame())


def test_fingerprint_containers() -> None:
    assert canonical_fingerprint([1, 2]) == canonical_fingerprint((1, 2))
    assert canonical_fingerprint({"a": 1}) == canonical_fingerprint({"a": 1})


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("30s", timedelta(seconds=30)),
        ("15m", timedelta(minutes=15)),
        ("6h", timedelta(hours=6)),
        ("1D", timedelta(days=1)),
        ("2w", timedelta(weeks=2)),
        ("1.5h", timedelta(hours=1.5)),
        ("0.000001s", timedelta(microseconds=1)),
        ("0.0000005m", timedelta(microseconds=30)),
    ],
)
def test_parse_duration(text: str, expected: timedelta) -> None:
    assert parse_duration(text) == expected


def test_parse_duration_accepts_timedelta_and_number() -> None:
    assert parse_duration(timedelta(hours=1)) == timedelta(hours=1)
    assert parse_duration(90) == timedelta(seconds=90)
    assert parse_duration(0.000001) == timedelta(microseconds=1)


@pytest.mark.parametrize("bad", ["", "six hours", "-1h", "1y"])
def test_parse_duration_rejects_bad_values(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_duration(bad)


def test_encode_value_rejects_overflow() -> None:
    from chrona.backends._common import UnhashableError

    with pytest.raises(UnhashableError):
        encode_value(2**100)


def test_is_missing_pandas_nat() -> None:
    import pandas as pd

    assert is_missing(pd.NaT)


def test_freeze_unwraps_numpy_and_pandas_scalars() -> None:
    import pandas as pd

    assert freeze(np.int64(3)) == 3
    assert freeze(pd.Timestamp("2024-01-01")) == datetime(2024, 1, 1)


def test_fingerprint_scalar_fallback() -> None:
    assert canonical_fingerprint("x") != canonical_fingerprint("y")
    assert canonical_fingerprint({"a": 1, "b": 2}) == canonical_fingerprint({"b": 2, "a": 1})


def test_parse_duration_rejects_negative_number() -> None:
    with pytest.raises(ValueError):
        parse_duration(-1)
