"""NumPy array adapter tests."""

from __future__ import annotations

import numpy as np
import pytest

from chrona.backends.arrays import ArrayFrame, is_array_like


def _array_frame() -> ArrayFrame:
    values = np.array(
        [
            [0.0, 0.0, 1.0],
            [1.0, 0.0, 2.0],
            [2.0, 0.0, 3.0],
            [3.0, 1.0, 4.0],
            [4.0, 1.0, 5.0],
        ]
    )
    return ArrayFrame(values, columns=["t", "entity", "y"])


def test_basic_metadata() -> None:
    frame = _array_frame()
    assert frame.backend() == "numpy"
    assert frame.columns() == ["t", "entity", "y"]
    assert frame.height() == 5
    assert not frame.is_empty()
    assert frame.schema() == {"t": "numeric", "entity": "numeric", "y": "numeric"}
    assert frame.column("y") == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert is_array_like(frame.to_native())
    assert not is_array_like([1, 2])


def test_default_columns_and_validation() -> None:
    frame = ArrayFrame(np.arange(6).reshape(3, 2))
    assert frame.columns() == ["c0", "c1"]
    one_dimensional = ArrayFrame(np.arange(3))
    assert one_dimensional.columns() == ["c0"]
    with pytest.raises(Exception, match="column count"):
        ArrayFrame(np.zeros((2, 2)), columns=["a"])
    with pytest.raises(Exception, match="duplicate column"):
        ArrayFrame(np.zeros((2, 2)), columns=["a", "a"])
    with pytest.raises(Exception, match="1-D or 2-D"):
        ArrayFrame(np.zeros((2, 2, 2)))


def test_take_sort_slice() -> None:
    frame = _array_frame()
    assert frame.take([0, 4]).column("y") == [1.0, 5.0]
    assert frame.take([]).is_empty()
    assert frame.sort_by(["entity"]).column("t") == [0.0, 1.0, 2.0, 3.0, 4.0]
    sliced = frame.slice_time("t", before=2.0)
    assert sliced.column("t") == [0.0, 1.0, 2.0]
    sliced_after = frame.slice_time("t", after=2.0)
    assert sliced_after.column("t") == [3.0, 4.0]
    with pytest.raises(Exception, match="out of range"):
        frame.take([99])


def test_per_entity_cutoff() -> None:
    frame = _array_frame()
    cutoffs = frame.per_entity_cutoff("entity", "t", 0.5)
    assert cutoffs == {0.0: 1.0, 1.0: 3.0}
    global_cutoff = frame.per_entity_cutoff(None, "t", 0.5)
    assert global_cutoff == {None: 2.0}


def test_alter_after() -> None:
    frame = _array_frame()
    altered = frame.alter_after("t", {0.0: 1.0, 1.0: 3.0}, ["y"], "flip", 0, entity="entity")
    assert altered.column("y") == [1.0, 2.0, -3.0, 4.0, -5.0]
    missing = frame.alter_after("t", {0.0: 1.0, 1.0: 3.0}, ["y"], "missing", 0, entity="entity")
    assert missing.column("y")[2] is None


def test_key_align_and_equal_rows() -> None:
    frame = _array_frame()
    reversed_frame = frame.take([4, 3, 2, 1, 0])
    left, right = frame.key_align(reversed_frame, ["t", "y"])
    assert left.column("y") == right.column("y")
    diff = frame.equal_rows(right, ["t", "y"], rtol=1e-9, atol=1e-12)
    assert diff.equal
    changed = frame.alter_after("t", {0.0: 1.0, 1.0: 3.0}, ["y"], "flip", 0, entity="entity")
    assert not frame.equal_rows(changed, ["y"], rtol=1e-9, atol=1e-12).equal


def test_key_align_errors() -> None:
    frame = _array_frame()
    with pytest.raises(Exception, match="duplicate keys"):
        frame.key_align(frame, ["entity"])
    with pytest.raises(Exception, match="row counts"):
        frame.key_align(frame.take([0, 1]), ["t"])
    different = frame.to_native().copy()
    different[0, 0] = 99.0
    with pytest.raises(Exception, match="key sets differ"):
        frame.key_align(ArrayFrame(different, columns=frame.columns()), ["t"])


def test_row_hashes_stable() -> None:
    frame = _array_frame()
    assert frame.row_hashes(["t", "y"]) == frame.row_hashes(["t", "y"])


def test_missing_column() -> None:
    with pytest.raises(Exception, match="column not found"):
        _array_frame().column("nope")


def test_engine_accepts_numpy_input() -> None:
    import chrona

    frame = _array_frame()
    report = chrona.audit(frame.to_native(), target="y", time="t", entity="entity")
    assert report.scope["backend"] == "numpy"


from chrona.backends.arrays import _kind_of_array  # noqa: E402


def test_kind_of_array() -> None:
    import numpy as np

    assert _kind_of_array(np.dtype(bool)) == "bool"
    assert _kind_of_array(np.dtype("int64")) == "numeric"
    assert _kind_of_array(np.dtype("float64")) == "numeric"
    assert _kind_of_array(np.dtype("datetime64[ns]")) == "datetime"
    assert _kind_of_array(np.dtype("timedelta64[ns]")) == "duration"
    assert _kind_of_array(np.dtype("U3")) == "string"
    assert _kind_of_array(np.dtype("O")) == "string"
    assert _kind_of_array(np.dtype("V4")) == "other"


def test_from_native() -> None:
    frame = ArrayFrame.from_native(np.arange(4).reshape(2, 2))
    assert frame.height() == 2
    assert frame.backend() == "numpy"


def test_string_column_alteration() -> None:
    frame = ArrayFrame(
        np.array([[0.0, "a"], [1.0, "b"], [2.0, "a"]], dtype=object),
        columns=["t", "s"],
    )
    altered = frame.alter_after("t", {None: 0.0}, ["s"], "flip", 0)
    assert altered.column("s") == ["a", "a", "b"]


def test_alter_invalid_mode_and_no_rows() -> None:
    frame = _array_frame()
    with pytest.raises(Exception, match="unknown alteration mode"):
        frame.alter_after("t", {}, ["y"], "explode", 0)  # type: ignore[arg-type]
    unchanged = frame.alter_after("t", {None: 99.0}, ["y"], "flip", 0)
    assert unchanged.column("y") == frame.column("y")


def test_alter_missing_column() -> None:
    with pytest.raises(Exception, match="column not found"):
        _array_frame().alter_after("t", {None: 0.0}, ["nope"], "flip", 0)


def test_per_entity_cutoff_errors() -> None:
    frame = _array_frame()
    with pytest.raises(Exception, match="column not found"):
        frame.per_entity_cutoff("entity", "nope", 0.5)
    with pytest.raises(Exception, match="column not found"):
        frame.per_entity_cutoff("nope", "t", 0.5)


def test_equal_rows_none_and_empty_columns() -> None:
    frame = _array_frame()
    assert frame.equal_rows(frame, None, rtol=0, atol=0).equal
    assert frame.equal_rows(frame, [], rtol=0, atol=0).equal
    diff = frame.equal_rows(frame.take([0, 1]), ["y"], rtol=0, atol=0)
    assert diff.first_index == 2
    assert diff.n_diff == 3
