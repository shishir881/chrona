"""LK205 edge cases for panel layout, entity identity, alignment and failures."""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import partial
from typing import Any

import narwhals as nw
import pandas as pd
import polars as pl
import pytest
from benchmarks.recipes.lk205 import FUTURE_LEAK

import chrona
from chrona.backends.frames import Frame
from chrona.report import Reason, Verdict

BACKENDS = ("pandas", "polars")


def _frame(backend: str, rows: list[dict[str, Any]], *, dtype: Any = None) -> Any:
    data = {name: [row[name] for row in rows] for name in rows[0]}
    if dtype is not None:
        data["entity"] = data["entity"]
        if backend == "pandas":
            return pd.DataFrame({**data, "entity": pd.Series(data["entity"], dtype=dtype)})
        return pl.DataFrame({**data, "entity": pl.Series(data["entity"], dtype=dtype)})
    return pd.DataFrame(data) if backend == "pandas" else pl.DataFrame(data)


def _audit(
    frame: Any,
    transform: Any,
    *,
    split: tuple[tuple[int, ...], tuple[int, ...]] = ((0, 1), (2,)),
    goal: str = "future_time",
    seed: int = 5,
    **kwargs: Any,
) -> chrona.AuditReport:
    return chrona.audit(
        frame,
        target="y",
        time="t",
        entity="entity",
        goal=goal,  # type: ignore[arg-type]
        split=split,
        transform_fn=transform,
        detectors=["LK205"],
        seed=seed,
        **kwargs,
    )


def _with_feature(df: Any, features: list[float]) -> Any:
    return (
        df.select("entity", "t")
        .with_columns(
            nw.new_series(
                "feature",
                features,
                dtype=nw.Float64,
                backend=nw.get_native_namespace(df),
            )
        )
        .to_native()
    )


def _identity(data: Any) -> Any:
    return nw.from_native(data).select("entity", "t", "x").to_native()


def _cross_future(data: Any) -> Any:
    df = nw.from_native(data)
    entities = df.get_column("entity").to_list()
    times = df.get_column("t").to_list()
    values = df.get_column("x").to_list()
    features: list[float] = []
    for i in range(len(entities)):
        later = [
            values[j]
            for j in range(len(entities))
            if entities[j] != entities[i] and times[j] > times[i]
        ]
        features.append(float(max(later)) if later else float("nan"))
    return _with_feature(df, features)


def _peer(data: Any, *, future: bool) -> Any:
    frame = nw.from_native(data).select("entity", "t", "x").sort(["entity", "t"])
    source = nw.col("x").shift(-1).over("entity") if future else nw.col("x")
    peers = frame.select("t", nw.col("entity").alias("source_entity"), source.alias("peer_x"))
    return (
        frame.select("entity", "t")
        .join(peers, on="t", how="inner")
        .filter(nw.col("entity") != nw.col("source_entity"))
        .group_by("entity", "t")
        .agg(nw.col("peer_x").mean().alias("feature"))
        .sort(["entity", "t"])
        .to_native()
    )


def _peer_future(data: Any) -> Any:
    return _peer(data, future=True)


def _peer_current(data: Any) -> Any:
    return _peer(data, future=False)


def _dtype_signature(data: Any) -> Any:
    df = nw.from_native(data)
    schema = df.schema
    signature = "|".join(f"{name}:{schema[name]}" for name in df.columns)
    return df.select("entity", "t").with_columns(nw.lit(signature).alias("feature")).to_native()


def _snapshot_heldout(data: Any) -> Any:
    df = nw.from_native(data)
    first = df.get_column("t").min()
    value = (
        df.filter((nw.col("t") == first) & (nw.col("entity") == "B")).get_column("x").to_list()[0]
    )
    return df.select("entity", "t").with_columns(nw.lit(float(value)).alias("feature")).to_native()


def _snapshot_training(data: Any) -> Any:
    df = nw.from_native(data)
    first = df.get_column("t").min()
    value = (
        df.filter((nw.col("t") == first) & (nw.col("entity") == "A")).get_column("x").to_list()[0]
    )
    return df.select("entity", "t").with_columns(nw.lit(float(value)).alias("feature")).to_native()


def _reverse_outputs(transform: Any, data: Any) -> Any:
    out = transform(data)
    if isinstance(out, pd.DataFrame):
        return out.iloc[::-1].reset_index(drop=True)
    return out[::-1]


def _crash_after_alteration(data: Any) -> Any:
    df = nw.from_native(data)
    if df.get_column("x").min() < 0:
        raise RuntimeError("altered crash")
    return df.select("entity", "t", "x").to_native()


def _drop_last_row(data: Any) -> Any:
    out = nw.from_native(data).select("entity", "t", "x").to_native()
    if isinstance(out, pd.DataFrame):
        return out.iloc[:-1]
    return out[:-1]


def _constant_time(data: Any) -> Any:
    out = nw.from_native(data).select("entity", "t", "x").to_native()
    if isinstance(out, pd.DataFrame):
        out["t"] = 0
        return out
    return out.with_columns(pl.lit(0).cast(out.schema["t"]).alias("t"))


def _missing_entity_output(data: Any) -> Any:
    return nw.from_native(data).select("t", "x").to_native()


def _list_feature(data: Any) -> Any:
    df = nw.from_native(data)
    keys = df.select("entity", "t").to_native()
    values = [[i] for i in range(df.shape[0])]
    if isinstance(keys, pd.DataFrame):
        keys["feature"] = pd.Series(values, dtype=object)
        return keys
    return keys.with_columns(pl.Series("feature", values))


def _shifted_output_key(data: Any) -> Any:
    out = nw.from_native(data).select("entity", "t", "x").to_native()
    if isinstance(out, pd.DataFrame):
        shifted = out.copy()
        shifted["t"] = shifted["t"] + pd.Timedelta(1, unit="ns")
        return shifted
    return out.with_columns(pl.col("t") + pl.duration(nanoseconds=1))


def _with_list_column(backend: str, frame: Any) -> Any:
    values = [[i] for i in range(Frame(frame).height())]
    if backend == "pandas":
        result = frame.copy()
        result["bad"] = pd.Series(values, dtype=object)
        return result
    return frame.with_columns(pl.Series("bad", values))


@pytest.mark.parametrize("backend", BACKENDS)
def test_irregular_unsorted_datetime_panel_leak_and_control(backend: str) -> None:
    base = datetime(2024, 1, 1)
    times = {
        "A": [
            base + timedelta(hours=7),
            base + timedelta(hours=1),
            base + timedelta(hours=20),
            base + timedelta(hours=3),
        ],
        "B": [
            base + timedelta(hours=2),
            base + timedelta(hours=9),
            base + timedelta(hours=15),
            base + timedelta(hours=30),
        ],
    }
    order = [
        ("A", times["A"][0]),
        ("B", times["B"][0]),
        ("A", times["A"][1]),
        ("B", times["B"][1]),
        ("A", times["A"][2]),
        ("B", times["B"][2]),
        ("A", times["A"][3]),
        ("B", times["B"][3]),
    ]
    rows = [
        {"entity": entity, "t": stamp, "x": float(i + 1), "y": 0.0}
        for i, (entity, stamp) in enumerate(order)
    ]
    frame = _frame(backend, rows)
    if backend == "pandas":
        frame.index = list(range(100, 100 + len(frame)))[::-1]
    before = Frame(frame)
    snapshot = {name: before.column(name) for name in before.columns()}
    dtypes = {name: before.column_dtype(name) for name in before.columns()}
    split = ((0, 1, 2, 3), (4, 5, 6, 7))

    report = _audit(frame, _cross_future, split=split)
    finding = report.findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.kind == "cross_entity_perturbation"
    details = finding.evidence.details
    assert details["source_entity"] in {"A", "B"}
    assert details["affected_entity"] in {"A", "B"}
    assert details["source_entity"] != details["affected_entity"]
    assert 0 <= int(details["affected_row"]) < len(frame)
    assert details["before_key"] != details["after_key"]
    assert details["windows_planned"] == 6

    control = _audit(frame, _identity, split=split).findings[0]
    assert control.verdict is Verdict.CLEAR
    assert control.evidence is not None
    assert control.evidence.kind == "cross_entity_sampling"
    assert control.evidence.details["windows_completed"] == 6
    assert control.evidence.details["n_compared"] > 0

    after = Frame(frame)
    assert after.columns() == before.columns()
    for name in before.columns():
        assert after.column(name) == snapshot[name]
        assert after.column_dtype(name) == dtypes[name]
    assert _audit(frame, _cross_future, split=split).to_json() == report.to_json()


@pytest.mark.parametrize("backend", BACKENDS)
def test_disjoint_temporal_ranges_keep_source_direction(backend: str) -> None:
    rows = [
        *[{"entity": "A", "t": stamp, "x": float(stamp + 1), "y": 0.0} for stamp in range(4)],
        *[{"entity": "B", "t": stamp, "x": float(stamp + 1), "y": 0.0} for stamp in range(4, 8)],
    ]
    frame = _frame(backend, rows)
    split = ((0, 1), (2, 3))
    finding = _audit(frame, _cross_future, split=split).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["possible_pairs"] == 2
    assert details["eligible_pairs"] == 1
    assert details["sampled_pairs"] == 1
    assert details["sampled"] is False
    assert details["source_entities"] == ["B"]
    assert details["source_entity"] == "B"
    assert details["affected_entity"] == "A"
    assert details["cutoff"] == 0
    time_keys = Frame(frame).exact_column_keys("t")
    assert details["cutoff_key"] == time_keys[int(details["cutoff_row"])].hex()

    control = _audit(frame, _identity, split=split).findings[0]
    assert control.verdict is Verdict.CLEAR
    assert control.evidence is not None
    assert control.evidence.details["windows_planned"] == 3
    assert control.evidence.details["windows_completed"] == 3


@pytest.mark.parametrize("backend", BACKENDS)
def test_singleton_entity_and_single_entity_panels(backend: str) -> None:
    rows = [
        *[{"entity": "A", "t": stamp, "x": float(stamp + 1), "y": 0.0} for stamp in range(4)],
        {"entity": "C", "t": 5, "x": 9.0, "y": 0.0},
    ]
    frame = _frame(backend, rows)
    split = ((0, 1), (2, 3))
    finding = _audit(frame, _cross_future, split=split).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["source_entities"] == ["C"]
    assert details["source_entity"] == "C"
    assert details["affected_entity"] == "A"
    assert details["possible_pairs"] == 2
    assert details["eligible_pairs"] == 1

    content = _audit(frame, _identity, split=split).findings[0]
    assert content.verdict is Verdict.CLEAR
    assert content.evidence is not None
    assert content.evidence.details["windows_completed"] == 3

    single = _frame(backend, rows[:4])
    single_split = ((0, 1), (2, 3))
    no_pair = _audit(single, _cross_future, split=single_split).findings[0]
    assert no_pair.verdict is Verdict.UNDETERMINED
    assert no_pair.reason is Reason.NOT_APPLICABLE
    assert "at least two entities" in (no_pair.message or "")
    heldout = _audit(single, _identity, split=single_split, goal="new_entities").findings[0]
    assert heldout.verdict is Verdict.UNDETERMINED
    assert heldout.reason is Reason.MISSING_CONTEXT
    assert "disjoint" in (heldout.message or "")


@pytest.mark.parametrize("backend", BACKENDS)
def test_missing_entity_or_time_keys_are_undetermined(backend: str) -> None:
    base = [
        {"entity": "A", "t": 0, "x": 1.0, "y": 0.0},
        {"entity": "B", "t": 1, "x": 2.0, "y": 0.0},
        {"entity": "A", "t": 2, "x": 3.0, "y": 0.0},
        {"entity": "B", "t": 3, "x": 4.0, "y": 0.0},
    ]
    missing_entity = [
        *base[:3],
        {"entity": None, "t": 3, "x": 4.0, "y": 0.0},
    ]
    finding = _audit(_frame(backend, missing_entity), _identity, split=((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT
    assert "entity key" in (finding.message or "")

    missing_time = [
        *base[:2],
        {"entity": "A", "t": None, "x": 3.0, "y": 0.0},
        base[3],
    ]
    finding = _audit(_frame(backend, missing_time), _identity, split=((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.MISSING_CONTEXT
    assert "time key" in (finding.message or "")

    missing_output_key = _audit(
        _frame(backend, base), _missing_entity_output, split=((0, 1), (2, 3))
    ).findings[0]
    assert missing_output_key.verdict is Verdict.UNDETERMINED
    assert missing_output_key.reason is Reason.ROWS_NOT_ALIGNABLE


@pytest.mark.parametrize("backend", BACKENDS)
def test_mixed_ids_are_exact_and_ambiguous_numeric_types_are_rejected(backend: str) -> None:
    dtype = object if backend == "pandas" else pl.Object
    rows = [
        {"entity": True, "t": 0, "x": 1.0, "y": 0.0},
        {"entity": 1, "t": 1, "x": 2.0, "y": 0.0},
        {"entity": True, "t": 2, "x": 3.0, "y": 0.0},
        {"entity": 1, "t": 3, "x": 4.0, "y": 0.0},
    ]
    frame = _frame(backend, rows, dtype=dtype)
    ambiguous = _audit(frame, _identity, split=((0, 1), (2, 3))).findings[0]
    assert ambiguous.verdict is Verdict.UNDETERMINED
    assert ambiguous.reason is Reason.MISSING_CONTEXT
    assert "ambiguous mixed numeric identity" in (ambiguous.message or "")

    string_rows: list[dict[str, Any]] = []
    for stamp in range(4):
        for entity in ("1", "01"):
            string_rows.append(
                {
                    "entity": entity,
                    "t": stamp,
                    "x": float(stamp + 1 + (0 if entity == "1" else 10)),
                    "y": 0.0,
                }
            )
    string_frame = _frame(backend, string_rows)
    finding = _audit(string_frame, _cross_future, split=((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["source_entity"] in {"1", "01"}
    assert details["affected_entity"] in {"1", "01"}
    assert details["source_entity"] != details["affected_entity"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_categorical_entity_labels_are_compared_as_labels(backend: str) -> None:
    dtype = (
        pd.CategoricalDtype(categories=["z", "a", "unused"], ordered=True)
        if backend == "pandas"
        else pl.Categorical
    )
    rows: list[dict[str, Any]] = []
    for stamp in range(4):
        for entity in ("z", "a"):
            rows.append(
                {
                    "entity": entity,
                    "t": stamp,
                    "x": float(stamp + 1 + (0 if entity == "z" else 10)),
                    "y": 0.0,
                }
            )
    frame = _frame(backend, rows, dtype=dtype)
    finding = _audit(frame, _cross_future, split=((0, 1), (2, 3))).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    assert finding.evidence.details["source_entity"] in {"z", "a"}
    assert finding.evidence.details["affected_entity"] in {"z", "a"}


@pytest.mark.parametrize("backend", BACKENDS)
def test_one_row_test_set_alters_entire_heldout_entity(backend: str) -> None:
    rows = [
        {"entity": "A", "t": 0, "x": 1.0, "y": 0.0},
        {"entity": "B", "t": 0, "x": 11.0, "y": 0.0},
        {"entity": "A", "t": 1, "x": 2.0, "y": 0.0},
        {"entity": "B", "t": 1, "x": 12.0, "y": 0.0},
        {"entity": "A", "t": 2, "x": 3.0, "y": 0.0},
    ]
    frame = _frame(backend, rows)
    split = ((0, 2, 4), (3,))
    finding = _audit(frame, _snapshot_heldout, split=split, goal="new_entities").findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    assert details["goal"] == "new_entities"
    assert details["source_entity"] == "B"
    assert details["source_rows"] == 2
    assert details["affected_entity"] == "A"
    assert details["affected_row"] in {0, 2, 4}
    assert details["cutoff"] is None
    assert details["cutoff_key"] is None
    assert details["possible_pairs"] == 1
    assert details["eligible_pairs"] == 1
    assert details["sampled_pairs"] == 1
    assert details["sampled"] is False

    control = _audit(frame, _snapshot_training, split=split, goal="new_entities").findings[0]
    assert control.verdict is Verdict.CLEAR
    assert control.evidence is not None
    assert control.evidence.details["windows_planned"] == 1
    assert control.evidence.details["windows_completed"] == 1
    assert control.evidence.details["n_compared"] == 9


@pytest.mark.parametrize("backend", BACKENDS)
def test_schema_preserving_schema_only_and_nullable_value_checks(backend: str) -> None:
    rows: list[dict[str, Any]] = []
    for stamp in range(4):
        for entity in ("A", "B"):
            value: int | None = None if (entity == "B" and stamp == 2) else stamp + 1
            if entity == "B":
                value = None if value is None else value + 10
            rows.append({"entity": entity, "t": stamp, "x": value, "y": 0.0})
    frame = _frame(backend, rows)
    if backend == "pandas":
        frame["x"] = pd.Series(frame["x"], dtype="Int64")
    else:
        frame = frame.with_columns(pl.col("x").cast(pl.Int64))
    split = ((0, 1), (2, 3))
    for transform in (_dtype_signature, _identity):
        finding = _audit(frame, transform, split=split).findings[0]
        assert finding.verdict is Verdict.CLEAR
        assert finding.evidence is not None
        assert finding.evidence.details["windows_completed"] == 6
        assert finding.evidence.details["effective_trials"] == 18


@pytest.mark.parametrize("backend", BACKENDS)
def test_native_nanosecond_keys_and_reordered_outputs_align(backend: str) -> None:
    ticks = [1_700_000_000_123_456_789 + i for i in range(4)]
    rows: list[dict[str, Any]] = []
    for index, stamp in enumerate(ticks):
        for entity in ("A", "B"):
            rows.append(
                {
                    "entity": entity,
                    "t": stamp,
                    "x": float(index + 1 + (0 if entity == "A" else 10)),
                    "y": 0.0,
                }
            )
    rows = rows[::-1]
    if backend == "pandas":
        frame = pd.DataFrame(rows, columns=["entity", "t", "x", "y"])
        frame["t"] = pd.to_datetime(frame["t"], unit="ns")
    else:
        schema = {"entity": pl.String, "t": pl.Int64, "x": pl.Float64, "y": pl.Float64}
        frame = pl.DataFrame(rows, schema=schema)
        frame = frame.with_columns(pl.col("t").cast(pl.Datetime("ns")))
    transform = FUTURE_LEAK.build(0, backend).kwargs["transform_fn"]
    split = (tuple(range(0, 8, 2)), tuple(range(1, 8, 2)))
    finding = _audit(frame, partial(_reverse_outputs, transform), split=split).findings[0]
    assert finding.verdict is Verdict.LEAK
    assert finding.evidence is not None
    details = finding.evidence.details
    time_keys = Frame(frame).exact_column_keys("t")
    cutoff_row = int(details["cutoff_row"])
    affected_row = int(details["affected_row"])
    assert 0 <= cutoff_row < len(frame)
    assert 0 <= affected_row < len(frame)
    assert details["cutoff_key"] == time_keys[cutoff_row].hex()
    assert details["affected_time_key"] == time_keys[affected_row].hex()
    assert details["cutoff_key"] == details["affected_time_key"]
    assert details["cutoff_row"] == details["affected_row"]
    assert ".123456" in str(details["cutoff"])
    assert details["before_key"] != details["after_key"]
    assert details["source_entity"] != details["affected_entity"]
    report = _audit(frame, partial(_reverse_outputs, transform), split=split)
    assert (
        report.to_json()
        == _audit(frame, partial(_reverse_outputs, transform), split=split).to_json()
    )


@pytest.mark.parametrize("backend", BACKENDS)
def test_unsupported_cells_are_conservative_but_do_not_hide_proofs(backend: str) -> None:
    rows = [
        *[{"entity": "A", "t": stamp, "x": float(stamp + 1), "y": 0.0} for stamp in range(4)],
        *[{"entity": "B", "t": stamp, "x": float(stamp + 1), "y": 0.0} for stamp in range(4, 8)],
    ]
    frame = _with_list_column(backend, _frame(backend, rows))
    split = ((0, 1), (2, 3))
    proof = _audit(frame, _cross_future, split=split).findings[0]
    assert proof.verdict is Verdict.LEAK
    assert proof.evidence is not None
    negative = _audit(frame, _identity, split=split).findings[0]
    assert negative.verdict is Verdict.UNDETERMINED
    assert negative.reason is Reason.NOT_APPLICABLE
    assert "unsupported columns: True" in (negative.message or "")
    assert negative.evidence is not None
    assert negative.evidence.kind == "cross_entity_sampling"
    assert negative.evidence.details["windows_completed"] == 3
    assert negative.evidence.details["windows_planned"] == 3

    base = _frame(backend, rows)
    output_failure = _audit(base, _list_feature, split=split).findings[0]
    assert output_failure.verdict is Verdict.UNDETERMINED
    assert output_failure.reason is Reason.ROWS_NOT_ALIGNABLE
    assert "unsupported cell values" in (output_failure.message or "")


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(
    ("transform", "reason", "fragment"),
    [
        (_crash_after_alteration, Reason.CODE_CRASHED, "altered crash"),
        (_drop_last_row, Reason.ROWS_NOT_ALIGNABLE, "expected 8"),
        (_constant_time, Reason.ROWS_NOT_ALIGNABLE, "exact row keys differ"),
        (_missing_entity_output, Reason.ROWS_NOT_ALIGNABLE, "entity"),
    ],
)
def test_isolated_failures_are_undetermined(
    backend: str, transform: Any, reason: Reason, fragment: str
) -> None:
    rows = [
        {"entity": "A" if i < 4 else "B", "t": i, "x": float(i + 1), "y": 0.0} for i in range(8)
    ]
    finding = _audit(_frame(backend, rows), transform, split=((0, 1), (2,))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is reason
    assert fragment in (finding.message or "")


@pytest.mark.parametrize("backend", BACKENDS)
def test_shifted_native_output_key_is_not_alignable(backend: str) -> None:
    ticks = [1_700_000_000_000_000_000 + i for i in range(8)]
    rows = [
        {"entity": "A" if i < 4 else "B", "t": ticks[i], "x": float(i + 1), "y": 0.0}
        for i in range(8)
    ]
    if backend == "pandas":
        frame = pd.DataFrame(rows)
        frame["t"] = pd.to_datetime(frame["t"], unit="ns")
    else:
        frame = pl.DataFrame(rows).with_columns(pl.col("t").cast(pl.Datetime("ns")))
    finding = _audit(frame, _shifted_output_key, split=((0, 1), (2,))).findings[0]
    assert finding.verdict is Verdict.UNDETERMINED
    assert finding.reason is Reason.ROWS_NOT_ALIGNABLE


def test_sampled_coverage_is_deterministic_and_backend_independent() -> None:
    reports: dict[tuple[str, str], chrona.AuditReport] = {}
    for backend in BACKENDS:
        rows: list[dict[str, Any]] = []
        for stamp in range(6):
            for entity in ("A", "B", "C"):
                offset = 0.0 if entity == "A" else 5.0 if entity == "B" else 10.0
                rows.append(
                    {
                        "entity": entity,
                        "t": stamp,
                        "x": float(stamp + 1) + offset,
                        "y": 0.0,
                    }
                )
        frame = _frame(backend, rows)
        split = (tuple(range(0, 9)), tuple(range(9, 18)))
        for label, transform in (("leak", _peer_future), ("control", _peer_current)):
            report = _audit(frame, transform, split=split, seed=7)
            finding = report.findings[0]
            assert finding.verdict is (Verdict.LEAK if label == "leak" else Verdict.CLEAR)
            assert finding.evidence is not None
            details = finding.evidence.details
            assert details["possible_pairs"] == 6
            assert details["eligible_pairs"] == 6
            assert details["sampled_pairs"] == 4
            assert details["sampled"] is True
            assert details["windows_planned"] == 6
            assert len(details["source_entities"]) == 2
            if label == "leak":
                assert details["windows_completed"] == 0
                assert details["trial_seed"] == 7
                assert details["mode"] == "noise"
                assert details["source_entity"] != details["affected_entity"]
            else:
                assert details["windows_completed"] == 6
                assert details["effective_trials"] == 18
                assert details["n_compared"] == 120
            repeated = _audit(frame, transform, split=split, seed=7)
            assert repeated.to_json() == report.to_json()
            reports[(backend, label)] = report
    for label in ("leak", "control"):
        first = reports[("pandas", label)].findings[0]
        second = reports[("polars", label)].findings[0]
        assert first.evidence is not None and second.evidence is not None
        assert first.evidence == second.evidence


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize(
    ("train", "test"),
    [((0, 0), (1,)), ((0,), (0,)), ((0,), (3,))],
)
def test_invalid_split_is_refused_by_public_contract(
    backend: str, train: tuple[int, ...], test: tuple[int, ...]
) -> None:
    frame = _frame(
        backend,
        [
            {"entity": "A", "t": 0, "x": 1.0, "y": 0.0},
            {"entity": "B", "t": 1, "x": 2.0, "y": 0.0},
        ],
    )
    report = _audit(frame, _identity, split=(train, test))
    assert report.overall is Verdict.OUT_OF_SCOPE
    assert all(finding.reason is Reason.SPLIT_INVALID for finding in report.findings)
    assert report.scope["detectors_run"] == []
