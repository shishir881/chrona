"""Benchmark and gate runner.

Exit codes: 0 all thresholds pass, 1 a threshold failed, 2 harness error.
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
import tomllib
from dataclasses import asdict, dataclass
from functools import cache
from importlib.metadata import PackageNotFoundError, version
from itertools import product
from pathlib import Path

from jsonschema import Draft202012Validator

from benchmarks.base import REGIMES, Case, Regime
from benchmarks.recipes import ALL_CASES
from chrona import audit
from chrona.report import AuditReport, Verdict

ROOT = Path(__file__).resolve().parent.parent
GATE_CONFIG = ROOT / "benchmarks" / "gate.toml"
REPORT_SCHEMA = ROOT / "docs" / "schema" / "report-v1.json"
RESULTS = ROOT / "benchmarks" / "results" / "gate.json"
FULL_SEED_OFFSETS = (0, 1, 2)
MIN_FULL_OBSERVATIONS = 3384
MIN_FAST_OBSERVATIONS = 94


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
    seed: int = 0
    horizon: int | None = None
    freq: str | None = None
    panel: str | None = None
    determinism_mismatch: dict[str, str] | None = None


def _load_thresholds() -> dict[str, float]:
    with GATE_CONFIG.open("rb") as handle:
        config = tomllib.load(handle)
    return {key: float(value) for key, value in config["thresholds"].items()}


@cache
def _report_validator() -> Draft202012Validator:
    schema = json.loads(REPORT_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _validate_report(report: AuditReport) -> None:
    errors = sorted(
        _report_validator().iter_errors(report.model_dump(mode="json")),
        key=lambda error: ([str(part) for part in error.absolute_path], error.message),
    )
    if errors:
        first = errors[0]
        path = ".".join(str(part) for part in first.absolute_path) or "<root>"
        raise ValueError(f"report does not match report-v1 at {path}: {first.message}")


def _run_case(case: Case, backend: str, seed: int, regime: Regime | None = None) -> Observation:
    started = time.perf_counter()
    mismatch = None
    try:
        if regime is None:
            inputs = case.build(seed, backend)
        elif case.build_regime is not None:
            inputs = case.build_regime(seed, backend, regime)
        else:
            raise ValueError(f"case {case.id} has no regime builder")
        kwargs = dict(inputs.kwargs)
        kwargs.setdefault("detectors", [case.detector])
        first = audit(inputs.data, seed=seed, **kwargs)
        _validate_report(first)
        second = audit(inputs.data, seed=seed, **kwargs)
        _validate_report(second)
        first_json, second_json = first.to_json(), second.to_json()
        determinism = first_json == second_json
        if not determinism:
            mismatch = {"first": first_json, "second": second_json}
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
        seed=seed,
        horizon=regime.horizon if regime is not None else None,
        freq=regime.freq if regime is not None else None,
        panel=regime.panel if regime is not None else None,
        determinism_mismatch=mismatch,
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

    by_case: dict[tuple[str, int, int | None, str | None, str | None], dict[str, str]] = {}
    for obs in observations:
        key = (obs.case_id, obs.seed, obs.horizon, obs.freq, obs.panel)
        by_case.setdefault(key, {})[obs.backend] = obs.verdict
    comparable = [verdicts for verdicts in by_case.values() if len(verdicts) > 1]
    parity = (
        sum(1 for verdicts in comparable if len(set(verdicts.values())) == 1) / len(comparable)
        if comparable
        else 1.0
    )
    return {
        "observation_count": float(len(observations)),
        "control_mismatches": float(sum(obs.verdict != Verdict.CLEAR.value for obs in controls)),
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


def _git_provenance() -> dict[str, str | bool]:
    """Record the revision and worktree state before running the grid."""
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    installed = {}
    for package in ("pandas", "polars"):
        try:
            installed[package] = version(package)
        except PackageNotFoundError:
            installed[package] = "not installed"
    return {
        "commit": commit,
        "working_tree_dirty": bool(status.strip()),
        "python": platform.python_version(),
        "platform": f"{platform.system()} {platform.machine()}",
        **installed,
    }


def _markdown(
    observations: list[Observation],
    metrics: dict[str, float],
    *,
    per_detector: dict[str, dict[str, float]],
    thresholds: dict[str, float],
    failures: list[str],
    provenance: dict[str, str | bool],
    mode: str,
    minimum: int,
    targeted: bool,
) -> str:
    lines = [
        "# Chrona benchmark report",
        "",
        f"- Audited commit: `{provenance['commit']}`",
        f"- Working tree dirty at start: {provenance['working_tree_dirty']}",
        f"- Mode: {mode}; targeted run: {targeted}",
        f"- Environment: Python {provenance['python']}, {provenance['platform']}, "
        f"pandas {provenance['pandas']}, polars {provenance['polars']}",
        f"- Gate: **{'FAILED' if failures else 'PASSED'}**",
        "",
        "Each observation runs the named detector twice, validates both reports against "
        "[report-v1](schema/README.md), and compares canonical JSON. Case time includes "
        "both audits and schema validation. Local benchmark results depend on the environment.",
        "",
        "## Gate metrics",
        "",
        "| Metric | Observed | Required |",
        "|---|---:|---:|",
        f"| Observations | {len(observations)} | ≥ {minimum} |",
        f"| False alarms | {metrics['false_alarms']:.0f} | ≤ {thresholds['false_alarms']:.0f} |",
        f"| Leak recall | {metrics['recall']:.3f} | ≥ {thresholds['recall']:.3f} |",
        f"| Undetermined rate | {metrics['undetermined_rate']:.3f} | "
        f"≤ {thresholds['undetermined_rate']:.3f} |",
        f"| Backend parity | {metrics['parity']:.3f} | ≥ {thresholds['parity']:.3f} |",
        f"| Determinism | {metrics['determinism']:.3f} | ≥ {thresholds['determinism']:.3f} |",
        f"| Maximum case time | {metrics['max_seconds']:.3f} s | "
        f"≤ {thresholds['max_seconds']:.3f} s |",
        "",
        f"Controls without CLEAR: {metrics['control_mismatches']:.0f}. "
        f"Observation errors: {sum(obs.error is not None for obs in observations)}.",
        "",
        "## Per-detector results",
        "",
        "| Detector | Observations | False alarms | Recall | Undetermined | "
        "Parity | Determinism | Max seconds |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for code, values in per_detector.items():
        lines.append(
            f"| {code} | {values['observation_count']:.0f} | {values['false_alarms']:.0f} | "
            f"{values['recall']:.3f} | {values['undetermined_rate']:.3f} | "
            f"{values['parity']:.3f} | {values['determinism']:.3f} | "
            f"{values['max_seconds']:.3f} |"
        )
    if failures:
        lines.extend(["", "## Gate failures", "", *[f"- {failure}" for failure in failures]])
    lines.extend(
        [
            "",
            "## Individual observations",
            "",
            "| case | detector | kind | backend | horizon | frequency | panel | seed | "
            "expected | verdict | seconds | deterministic |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    for obs in observations:
        lines.append(
            f"| {obs.case_id} | {obs.detector} | {obs.kind} | {obs.backend} | "
            f"{obs.horizon or '—'} | {obs.freq or '—'} | {obs.panel or '—'} | {obs.seed} | "
            f"{obs.expected} | {obs.verdict} | {obs.seconds:.3f} | {obs.deterministic} |"
        )
    return "\n".join([*lines, ""])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Chrona benchmark gate")
    parser.add_argument("--mode", choices=("fast", "full"), default="fast")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--backend", choices=("pandas", "polars"), default=None)
    parser.add_argument("--filter", default=None, help="substring match on case id")
    parser.add_argument("--report", type=Path, default=None, help="write markdown here")
    args = parser.parse_args(argv)

    provenance = None
    if args.report is not None:
        try:
            provenance = _git_provenance()
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"cannot record report provenance: {exc}", file=sys.stderr)
            return 2

    cases = [case for case in ALL_CASES if args.filter is None or args.filter in case.id]
    if not cases:
        print("no benchmark cases matched", file=sys.stderr)
        return 2
    backends = (args.backend,) if args.backend else ("pandas", "polars")
    if args.mode == "full":
        regimes = [
            Regime(horizon, freq, panel)
            for horizon, freq, panel in product(
                REGIMES["horizon"],
                REGIMES["freq"],
                REGIMES["panel"],
            )
        ]
        seeds = [args.seed + offset for offset in FULL_SEED_OFFSETS]
    else:
        regimes = [None]
        seeds = [args.seed]
    observations = []
    for case, regime, seed, backend in product(cases, regimes, seeds, backends):
        observations.append(_run_case(case, backend, seed, regime))
        if args.mode == "full" and len(observations) % 20 == 0:
            print(f"Completed {len(observations)} observations", flush=True)
    per_detector = {
        code: _metrics([obs for obs in observations if obs.detector == code])
        for code in sorted({obs.detector for obs in observations})
    }
    metrics = _metrics(observations)
    try:
        thresholds = _load_thresholds()
    except (OSError, KeyError, tomllib.TOMLDecodeError) as exc:
        print(f"cannot read gate config: {exc}", file=sys.stderr)
        return 2
    failures = _check(metrics, thresholds)
    targeted = args.filter is not None or args.backend is not None
    minimum = len(cases) * len(regimes) * len(seeds) * len(backends)
    if not targeted:
        minimum = max(
            minimum, MIN_FULL_OBSERVATIONS if args.mode == "full" else MIN_FAST_OBSERVATIONS
        )
    if len(observations) < minimum:
        failures.append(f"observation count {len(observations)} < {minimum}")

    print(f"{'case':32} {'backend':7} {'expected':12} {'verdict':14} {'sec':>7} {'det':>5}")
    for obs in observations:
        print(
            f"{obs.case_id:32} {obs.backend:7} {obs.expected:12} "
            f"{obs.verdict:14} {obs.seconds:7.3f} {obs.deterministic!s:>5}"
            + (
                f" h={obs.horizon} freq={obs.freq} panel={obs.panel} seed={obs.seed}"
                if args.mode == "full"
                else ""
            )
        )
    print()
    print(
        "false_alarms={false_alarms:.0f} recall={recall:.3f} "
        "undetermined={undetermined_rate:.3f} parity={parity:.3f} "
        "determinism={determinism:.3f} max_s={max_seconds:.3f}".format(**metrics)
    )

    print(f"observations={len(observations)} minimum={minimum}")
    for code, values in per_detector.items():
        print(f"{code}: {values}")

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(
        json.dumps(
            {
                "metrics": metrics,
                "per_detector": per_detector,
                "observation_count": len(observations),
                "minimum_observations": minimum,
                "targeted": targeted,
                "thresholds": thresholds,
                "failures": failures,
                "observations": [asdict(obs) for obs in observations],
                "mode": args.mode,
                "seed": args.seed,
                "provenance": provenance,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        assert provenance is not None
        args.report.write_text(
            _markdown(
                observations,
                metrics,
                per_detector=per_detector,
                thresholds=thresholds,
                failures=failures,
                provenance=provenance,
                mode=args.mode,
                minimum=minimum,
                targeted=targeted,
            ),
            encoding="utf-8",
        )

    if failures:
        print("\nGATE FAILED:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1
    print("\nGATE PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
