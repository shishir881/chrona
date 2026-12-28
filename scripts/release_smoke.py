"""Exercise the installed wheel with exactly one tabular backend."""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import chrona


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["pandas", "polars"])
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    other = "polars" if args.backend == "pandas" else "pandas"
    assert importlib.util.find_spec(other) is None
    assert chrona.__version__ == args.version
    assert Path(chrona.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())

    data = {"t": list(range(8)), "x": list(range(8)), "y": list(range(8))}
    if args.backend == "pandas":
        import pandas as pd

        frame = pd.DataFrame(data)

        def leaking(frame):
            return frame.assign(feature=frame["x"].shift(-1))[["t", "feature"]]

    else:
        import polars as pl

        frame = pl.DataFrame(data)

        def leaking(frame):
            return frame.select("t", pl.col("x").shift(-1).alias("feature"))

    leak = chrona.audit(frame, target="y", time="t", transform_fn=leaking, detectors=["LK101"])
    assert leak.overall is chrona.Verdict.LEAK, leak.to_text()
    report = chrona.audit(
        frame,
        target="y",
        time="t",
        split=(range(4), range(5, 8)),
        transform_fn=lambda data: data,
        detectors=["LK101", "LK201", "LK202"],
    )
    assert report.overall is chrona.Verdict.CLEAR, report.to_text()
    assert {finding.code for finding in report.findings} == {"LK101", "LK201", "LK202"}
    assert report.scope["backend"] == args.backend

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        (path / "data.csv").write_text("t,y\n0,10\n1,11\n2,12\n3,13\n", encoding="utf-8")
        config = path / "audit.toml"
        config.write_text(
            'data = "data.csv"\ntarget = "y"\ntime = "t"\n'
            'detectors = ["LK201", "LK202"]\n[split]\ntrain = [0, 1]\ntest = [2, 3]\n',
            encoding="utf-8",
        )
        executable = Path(sys.executable).with_name(
            "chrona.exe" if sys.platform == "win32" else "chrona"
        )
        command = [str(executable), "run", str(config), "--format", "json"]
        result = subprocess.run(command, capture_output=True, text=True, check=True, cwd=path)
        payload = json.loads(result.stdout)
        assert payload["overall"] == "CLEAR", result.stdout
        assert payload["scope"]["backend"] == args.backend
        strict = subprocess.run(
            [*command, "--strict"], capture_output=True, text=True, check=False, cwd=path
        )
        assert strict.returncode == 2, strict.stdout + strict.stderr

    print(f"{chrona.__version__} {args.backend}: LEAK, CLEAR, CLI CLEAR, strict exit 2")


if __name__ == "__main__":
    main()
