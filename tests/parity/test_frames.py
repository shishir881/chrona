"""Pandas/polars parity for every Frame operation."""

from __future__ import annotations

from datetime import timedelta

import pytest

from chrona.backends._common import AlignmentError
from chrona.backends.frames import Frame
from tests.conftest import START, pandas_frame, polars_frame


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
    assert pandas.take(positions).row_hashes(pandas.columns()) == polars.take(
        positions
    ).row_hashes(polars.columns())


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
        "t", {"A": START + timedelta(hours=1), "B": START + timedelta(hours=1)},
        ["y"], "flip", 0, entity="entity",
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
