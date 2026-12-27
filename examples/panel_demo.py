"""Run with python examples/panel_demo.py --backend pandas|polars."""

from __future__ import annotations

import argparse
from typing import Any

import narwhals as nw

import chrona


def panel(backend: str) -> Any:
    data = {
        "station": [station for _ in range(24) for station in ("upstream", "downstream")],
        "t": [step for step in range(24) for _ in range(2)],
        "level": [float(step + offset) for step in range(24) for offset in (1, 3)],
        "y": [float(step + offset + 1) for step in range(24) for offset in (1, 3)],
    }
    if backend == "pandas":
        import pandas as pd

        return pd.DataFrame(data)
    import polars as pl

    return pl.DataFrame(data)


def peer_feature(data: Any, *, future: bool) -> Any:
    frame = nw.from_native(data).sort(["station", "t"])
    source = nw.col("level").shift(-1).over("station") if future else nw.col("level")
    peers = frame.select("t", nw.col("station").alias("source"), source.alias("peer_level"))
    return (
        frame.select("station", "t")
        .join(peers, on="t", how="inner")
        .filter(nw.col("station") != nw.col("source"))
        .select("station", "t", nw.col("peer_level").alias("feature"))
        .sort(["station", "t"])
        .to_native()
    )


def leaking_peer(data: Any) -> Any:
    return peer_feature(data, future=True)


def causal_peer(data: Any) -> Any:
    return peer_feature(data, future=False)


def run(backend: str) -> None:
    data = panel(backend)
    chronological = (tuple(range(24)), tuple(range(32, 48)))
    common = {"target": "y", "time": "t", "entity": "station", "horizon": 1}
    for label, transform, expected in (
        ("future peer", leaking_peer, chrona.Verdict.LEAK),
        ("current peer", causal_peer, chrona.Verdict.CLEAR),
    ):
        report = chrona.audit(
            data,
            **common,
            split=chronological,
            goal="future_time",
            transform_fn=transform,
            detectors=["LK205"],
        )
        assert report.overall is expected, report.to_text()
        print(f"{label}: {report.overall.value}")
        print(report.to_text())

    # The same stations may appear on both sides for future forecasting.
    # An unseen-station evaluation requires a whole-station holdout.
    disjoint = (tuple(range(0, 24, 2)), tuple(range(33, 48, 2)))
    for label, split, expected in (
        ("shared stations", chronological, chrona.Verdict.LEAK),
        ("held-out station", disjoint, chrona.Verdict.CLEAR),
    ):
        report = chrona.audit(data, **common, split=split, goal="new_entities", detectors=["LK203"])
        assert report.overall is expected, report.to_text()
        print(f"{label}: {report.overall.value}")
        print(report.to_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("pandas", "polars"), default="pandas")
    run(parser.parse_args().backend)
