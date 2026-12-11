"""Pandas/polars parity for every Frame operation."""

from __future__ import annotations

from datetime import timedelta

import narwhals as nw
import pytest
from tests.conftest import START, pandas_frame, polars_frame

from chrona.backends._common import AlignmentError, UnsupportedBackendError
from chrona.backends.frames import Frame, _kind_of_dtype


@pytest.fixture()
def frames() -> tuple[Frame, Frame]:
    return Frame(pandas_frame()), Frame(polars_frame())


def test_columns_height_schema(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    assert pandas.columns() == polars.columns()
    assert pandas.height() == polars.height()
    assert pandas.schema() == polars.schema()


def test_row_hashes_match(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    columns = pandas.columns()
    assert pandas.row_hashes(columns) == polars.row_hashes(columns)


def test_sort_by_matches(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    columns = pandas.columns()
    left = pandas.sort_by(["entity", "t"])
    right = polars.sort_by(["entity", "t"])
    assert left.row_hashes(columns) == right.row_hashes(columns)


def test_slice_time_matches(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    cutoff = START + timedelta(hours=5)
    left = pandas.slice_time("t", before=cutoff)
    right = polars.slice_time("t", before=cutoff)
    assert left.height() == right.height()
    assert left.row_hashes(left.columns()) == right.row_hashes(right.columns())


def test_per_entity_cutoff_matches(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    left = pandas.per_entity_cutoff("entity", "t", 0.5)
    right = polars.per_entity_cutoff("entity", "t", 0.5)
    assert set(left) == set(right)
    for key in left:
        assert left[key].timestamp() == right[key].timestamp()


def test_per_entity_cutoff_without_entity(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    left = pandas.per_entity_cutoff(None, "t", 0.5)
    right = polars.per_entity_cutoff(None, "t", 0.5)
    assert left[None].timestamp() == right[None].timestamp()


def test_take_matches(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    positions = [0, 4, 7]
    assert pandas.take(positions).row_hashes(pandas.columns()) == polars.take(positions).row_hashes(
        polars.columns()
    )


def test_key_align_matches(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    reversed_polars = Frame(polars_frame().reverse())
    left, right = pandas.key_align(reversed_polars, ["entity", "t"])
    columns = left.columns()
    assert left.row_hashes(columns) == right.row_hashes(columns)


def test_key_align_rejects_duplicate_keys(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(AlignmentError, match="duplicate keys"):
        pandas.key_align(pandas, ["entity"])


def test_equal_rows_same(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    diff = pandas.equal_rows(polars, pandas.columns(), rtol=1e-9, atol=1e-12)
    assert diff.equal
    assert diff.n_diff == 0


def test_equal_rows_detects_change(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    changed = polars.alter_after(
        "t",
        {"A": START + timedelta(hours=1), "B": START + timedelta(hours=1)},
        ["y"],
        "flip",
        0,
        entity="entity",
    )
    diff = pandas.equal_rows(changed, pandas.columns(), rtol=1e-9, atol=1e-12)
    assert not diff.equal
    assert diff.first_index is not None
    assert diff.first_column == "y"


@pytest.mark.parametrize("mode", ["flip", "noise"])
def test_alter_after_matches(frames: tuple[Frame, Frame], mode: str) -> None:
    pandas, polars = frames
    cutoffs = pandas.per_entity_cutoff("entity", "t", 0.3)
    left = pandas.alter_after("t", cutoffs, ["y", "x", "cat"], mode, 42, entity="entity")  # type: ignore[arg-type]
    right = polars.alter_after("t", cutoffs, ["y", "x", "cat"], mode, 42, entity="entity")  # type: ignore[arg-type]
    assert left.row_hashes(left.columns()) == right.row_hashes(right.columns())


def test_alter_after_missing_matches_on_floats(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    cutoffs = pandas.per_entity_cutoff("entity", "t", 0.3)
    left = pandas.alter_after("t", cutoffs, ["y", "cat"], "missing", 7, entity="entity")
    right = polars.alter_after("t", cutoffs, ["y", "cat"], "missing", 7, entity="entity")
    assert left.row_hashes(["y", "cat"]) == right.row_hashes(["y", "cat"])


def test_alter_after_does_not_touch_rows_before_cutoff(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    cutoff = pandas.per_entity_cutoff("entity", "t", 0.5)
    altered = pandas.alter_after("t", cutoff, ["y"], "flip", 0, entity="entity")
    before = pandas.slice_time("t", before=min(cutoff.values()))
    after = altered.slice_time("t", before=min(cutoff.values()))
    assert before.row_hashes(before.columns()) == after.row_hashes(after.columns())


def test_empty_take(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    empty = pandas.take([])
    assert empty.is_empty()
    assert empty.height() == 0


def test_missing_column_raises(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(Exception, match="column not found"):
        pandas.column("nope")


def test_unsupported_backend_rejected() -> None:
    with pytest.raises(UnsupportedBackendError):
        Frame([1, 2, 3])


def test_row_hashes_include_categorical_and_datetime(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    assert pandas.row_hashes(["cat", "t"]) == polars.row_hashes(["cat", "t"])


def test_to_native_roundtrip(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    assert pandas.to_native() is not None
    assert polars.to_native() is not None
    assert Frame.from_native(pandas.to_native()).backend() == "pandas"
    assert Frame.from_native(polars.to_native()).backend() == "polars"


def test_schema_kind_mapping() -> None:
    assert _kind_of_dtype(nw.Boolean) == "bool"
    assert _kind_of_dtype(nw.String) == "string"
    assert _kind_of_dtype(nw.Categorical) == "categorical"
    assert _kind_of_dtype(nw.Date) == "date"
    assert _kind_of_dtype(nw.Int64) == "numeric"
    assert _kind_of_dtype(nw.Float64) == "numeric"
    assert _kind_of_dtype(nw.Duration) == "duration"


def test_slice_time_after(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    cutoff = START + timedelta(hours=5)
    left = pandas.slice_time("t", after=cutoff)
    right = polars.slice_time("t", after=cutoff)
    assert left.row_hashes(left.columns()) == right.row_hashes(right.columns())


def test_per_entity_cutoff_errors(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(Exception, match="time column not found"):
        pandas.per_entity_cutoff("entity", "nope", 0.5)
    with pytest.raises(Exception, match="entity column not found"):
        pandas.per_entity_cutoff("nope", "t", 0.5)


def test_alter_after_invalid_mode(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(Exception, match="unknown alteration mode"):
        pandas.alter_after("t", {}, ["y"], "explode", 0)  # type: ignore[arg-type]


def test_alter_after_no_matching_rows(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    future = pandas.column("t")[-1] + timedelta(days=1)
    altered = pandas.alter_after("t", {None: future}, ["y"], "flip", 0)
    assert altered.row_hashes(altered.columns()) == pandas.row_hashes(pandas.columns())


def test_alter_after_global_cutoff(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    cutoff = pandas.per_entity_cutoff(None, "t", 0.5)
    left = pandas.alter_after("t", cutoff, ["y"], "flip", 1)
    right = polars.alter_after("t", cutoff, ["y"], "flip", 1)
    assert left.row_hashes(["y"]) == right.row_hashes(["y"])
    assert left.row_hashes(["y"]) != pandas.row_hashes(["y"])


def test_alter_after_ignores_unknown_columns(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    cutoff = pandas.per_entity_cutoff(None, "t", 0.2)
    altered = pandas.alter_after("t", cutoff, ["nope"], "flip", 0)
    assert altered.row_hashes(altered.columns()) == pandas.row_hashes(pandas.columns())


def test_key_align_height_mismatch(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(AlignmentError, match="row counts"):
        pandas.key_align(pandas.take([0, 1]), ["t"])


def test_equal_rows_height_mismatch(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    diff = pandas.equal_rows(pandas.take([0, 1]), None, rtol=0, atol=0)
    assert not diff.equal
    assert diff.first_index == 2


def test_equal_rows_empty_column_selection(frames: tuple[Frame, Frame]) -> None:
    pandas, polars = frames
    assert pandas.equal_rows(polars, [], rtol=0, atol=0).equal


def test_take_out_of_range(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    with pytest.raises(Exception, match="out of range"):
        pandas.take([99])


def test_is_empty(frames: tuple[Frame, Frame]) -> None:
    pandas, _ = frames
    assert not pandas.is_empty()
    assert pandas.take([]).is_empty()
