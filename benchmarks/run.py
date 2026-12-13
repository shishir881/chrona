"""Benchmark and gate runner.

Exit codes: 0 all thresholds pass, 1 a threshold failed, 2 harness error.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

from benchmarks.base import Case
from benchmarks.recipes import ALL_CASES
from chrona import audit
from chrona.report import Verdict

ROOT = Path(__file__).resolve().parent.parent
GATE_CONFIG = ROOT / "benchmarks" / "gate.toml"
RESULTS = ROOT / "benchmarks" / "results" / "gate.json"


@dataclass(frozen=True)
class Observation:
    case_id: str
    detector: str
    kind: str
    backend: str
    expected: str
    verdict: str
    seconds: float
    deterministic: bool
    error: str | None = None


def _load_thresholds() -> dict[str, float]:
    with GATE_CONFIG.open("rb") as handle:
        config = tomllib.load(handle)
    return {key: float(value) for key, value in config["thresholds"].items()}


def _run_case(case: Case, backend: str, seed: int) -> Observation:
    inputs = case.build(seed, backend)
    kwargs = dict(inputs.kwargs)
    # Run only the detector under test. Multi-detector cases (for example LK202
    # consuming LK101's measured depth) must list both codes explicitly.
    kwargs.setdefault("detectors", [case.detector])
    started = time.perf_counter()
    try:
        first = audit(inputs.data, seed=seed, **kwargs)
        second = audit(inputs.data, seed=seed, **kwargs)
        determinism = first.to_json() == second.to_json()
        verdict = first.overall.value
        error = None
    except Exception as exc:
        first = None
        determinism = False
        verdict = Verdict.UNDETERMINED.value
        error = f"{type(exc).__name__}: {exc}"
    seconds = time.perf_counter() - started
    return Observation(
        case_id=case.id,
        detector=case.detector,
        kind=case.kind,
        backend=backend,
        expected=case.expected.value,
        verdict=verdict,
        seconds=seconds,
        deterministic=determinism,
        error=error,
    )


def _metrics(observations: list[Observation]) -> dict[str, float]:
    leaks = [obs for obs in observations if obs.kind == "leak"]
    controls = [obs for obs in observations if obs.kind == "control"]
    false_alarms = sum(1 for obs in controls if obs.verdict == Verdict.LEAK.value)
    recall = (
        sum(1 for obs in leaks if obs.verdict == Verdict.LEAK.value) / len(leaks) if leaks else 1.0
    )
    undetermined = sum(
        1 for obs in observations if obs.verdict == Verdict.UNDETERMINED.value
    ) / len(observations)
    determinism = sum(1 for obs in observations if obs.deterministic) / len(observations)

    by_case: dict[str, dict[str, str]] = {}
    for obs in observations:
        by_case.setdefault(obs.case_id, {})[obs.backend] = obs.verdict
    comparable = [verdicts for verdicts in by_case.values() if len(verdicts) > 1]
    parity = (
        sum(1 for verdicts in comparable if len(set(verdicts.values())) == 1) / len(comparable)
        if comparable
        else 1.0
    )
    return {
        "false_alarms": float(false_alarms),
        "recall": recall,
        "undetermined_rate": undetermined,
        "parity": parity,
        "determinism": determinism,
        "max_seconds": max(obs.seconds for obs in observations),
    }


def _check(metrics: dict[str, float], thresholds: dict[str, float]) -> list[str]:
    failures: list[str] = []
    if metrics["false_alarms"] > thresholds["false_alarms"]:
        failures.append(
            f"false alarms {metrics['false_alarms']:.0f} > {thresholds['false_alarms']:.0f}"
        )
    if metrics["recall"] < thresholds["recall"]:
        failures.append(f"recall {metrics['recall']:.3f} < {thresholds['recall']:.3f}")
    if metrics["undetermined_rate"] > thresholds["undetermined_rate"]:
        failures.append(
            f"undetermined {metrics['undetermined_rate']:.3f} "
            f"> {thresholds['undetermined_rate']:.3f}"
        )
    if metrics["parity"] < thresholds["parity"]:
        failures.append(f"parity {metrics['parity']:.3f} < {thresholds['parity']:.3f}")
    if metrics["determinism"] < thresholds["determinism"]:
        failures.append(
            f"determinism {metrics['determinism']:.3f} < {thresholds['determinism']:.3f}"
        )
    if metrics["max_seconds"] > thresholds["max_seconds"]:
        failures.append(
            f"max case time {metrics['max_seconds']:.2f}s > {thresholds['max_seconds']:.2f}s"
        )
    return failures


def _markdown(observations: list[Observation], metrics: dict[str, float]) -> str:
    lines = [
        "# Chrona gate report",
        "",
        "| case | detector | kind | backend | expected | verdict | seconds | deterministic |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for obs in observations:
        lines.append(
            f"| {obs.case_id} | {obs.detector} | {obs.kind} | {obs.backend} | "
            f"{obs.expected} | {obs.verdict} | {obs.seconds:.3f} | {obs.deterministic} |"
        )
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            f"- false alarms: {metrics['false_alarms']:.0f}",
            f"- recall: {metrics['recall']:.3f}",
            f"- undetermined rate: {metrics['undetermined_rate']:.3f}",
            f"- backend parity: {metrics['parity']:.3f}",
            f"- determinism: {metrics['determinism']:.3f}",
            f"- max case time: {metrics['max_seconds']:.3f}s",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Chrona benchmark gate")
    parser.add_argument("--mode", choices=("fast", "full"), default="fast")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--backend", choices=("pandas", "polars"), default=None)
    parser.add_argument("--filter", default=None, help="substring match on case id")
    parser.add_argument("--report", type=Path, default=None, help="write markdown here")
    args = parser.parse_args(argv)

    cases = [case for case in ALL_CASES if args.filter is None or args.filter in case.id]
    if not cases:
        print("no benchmark cases matched", file=sys.stderr)
        return 2
    backends = (args.backend,) if args.backend else ("pandas", "polars")
    observations = [_run_case(case, backend, args.seed) for case in cases for backend in backends]
    metrics = _metrics(observations)
    try:
        thresholds = _load_thresholds()
    except (OSError, KeyError, tomllib.TOMLDecodeError) as exc:
        print(f"cannot read gate config: {exc}", file=sys.stderr)
        return 2
    failures = _check(metrics, thresholds)

    print(f"{'case':32} {'backend':7} {'expected':12} {'verdict':14} {'sec':>7} {'det':>5}")
    for obs in observations:
        print(
            f"{obs.case_id:32} {obs.backend:7} {obs.expected:12} "
            f"{obs.verdict:14} {obs.seconds:7.3f} {obs.deterministic!s:>5}"
        )
    print()
    print(
        "false_alarms={false_alarms:.0f} recall={recall:.3f} "
        "undetermined={undetermined_rate:.3f} parity={parity:.3f} "
        "determinism={determinism:.3f} max_s={max_seconds:.3f}".format(**metrics)
    )

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(
        json.dumps(
            {
                "metrics": metrics,
                "thresholds": thresholds,
                "failures": failures,
                "observations": [asdict(obs) for obs in observations],
                "mode": args.mode,
                "seed": args.seed,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(_markdown(observations, metrics), encoding="utf-8")

    if failures:
        print("\nGATE FAILED:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("\nGATE PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
