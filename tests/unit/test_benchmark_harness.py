"""Benchmark harness contract: a case runs only its own detector."""

from __future__ import annotations

import numpy as np
from benchmarks.base import Case, CaseInputs
from benchmarks.run import _run_case

from chrona.report import Verdict


def _array_frame() -> np.ndarray:
    return np.column_stack(
        [
            np.arange(6, dtype=float),
            np.arange(6, dtype=float),
            np.arange(6, dtype=float),
        ]
    )


def test_missing_detector_is_undetermined_not_clear() -> None:
    case = Case(
        id="missing-detector",
        detector="LK999",
        kind="leak",
        expected=Verdict.LEAK,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0"},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.UNDETERMINED.value
    assert observation.error is not None
    assert "unknown detector" in observation.error
    assert not observation.deterministic


def test_case_runs_only_the_named_detector(fake_detector: None) -> None:
    case = Case(
        id="lk000-control",
        detector="LK000",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0"},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.CLEAR.value
    assert observation.error is None
    assert observation.deterministic


def test_explicit_detector_list_overrides_the_case_default(fake_detector: None) -> None:
    case = Case(
        id="explicit-list",
        detector="LK000",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=_array_frame(),
            kwargs={"target": "c2", "time": "c0", "detectors": ["LK000"]},
        ),
    )
    observation = _run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.CLEAR.value


def test_full_grid_has_all_regimes_seeds_and_backends(monkeypatch, tmp_path) -> None:
    import json

    from benchmarks import run

    def observe(case, backend, seed, regime=None):
        assert regime is not None
        return run.Observation(
            case.id,
            case.detector,
            case.kind,
            backend,
            case.expected.value,
            case.expected.value,
            0.01,
            True,
            seed=seed,
            horizon=regime.horizon,
            freq=regime.freq,
            panel=regime.panel,
        )

    monkeypatch.setattr(run, "_run_case", observe)
    monkeypatch.setattr(run, "RESULTS", tmp_path / "gate.json")
    assert run.main(["--mode", "full"]) == 0
    result = json.loads(run.RESULTS.read_text())
    expected_count = len(run.ALL_CASES) * 3 * 2 * 2 * 2 * 3
    assert result["observation_count"] == expected_count
    assert result["minimum_observations"] == max(run.MIN_FULL_OBSERVATIONS, expected_count)
    distinct = {
        (obs["case_id"], obs["backend"], obs["horizon"], obs["freq"], obs["panel"], obs["seed"])
        for obs in result["observations"]
    }
    assert len(distinct) == expected_count
    monkeypatch.setattr(run, "ALL_CASES", run.ALL_CASES[:1])
    assert run.main(["--mode", "full"]) == 1


def test_parity_detects_a_disagreement_in_an_individual_regime() -> None:
    from benchmarks.run import Observation, _metrics

    observations = [
        Observation("case", "LK101", "leak", backend, "LEAK", verdict, 0.01, True, seed=seed)
        for seed, pair in [(0, ("LEAK", "CLEAR")), (1, ("LEAK", "LEAK"))]
        for backend, verdict in zip(("pandas", "polars"), pair, strict=True)
    ]
    assert _metrics(observations)["parity"] == 0.5


def test_run_case_validates_both_audit_reports(monkeypatch) -> None:
    from benchmarks import run

    reports = []
    real_validate = run._validate_report

    def spy(report):
        real_validate(report)
        reports.append(report)

    monkeypatch.setattr(run, "_validate_report", spy)
    data = np.column_stack([np.arange(6, dtype=float)] * 3)
    case = Case(
        id="schema-validated",
        detector="LK201",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=data,
            kwargs={
                "target": "c2",
                "time": "c0",
                "split": (range(3), range(3, 6)),
            },
        ),
    )
    observation = run._run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.CLEAR.value
    assert observation.error is None
    assert len(reports) == 2


def test_run_case_rejects_a_schema_invalid_report(monkeypatch) -> None:
    from benchmarks import run

    class InvalidReport:
        overall = Verdict.CLEAR

        def model_dump(self, *, mode: str = "python"):
            return {"schema_version": "1", "overall": "CLEAR", "findings": [], "scope": {}}

        def to_json(self) -> str:
            return "{}"

    monkeypatch.setattr(run, "audit", lambda *args, **kwargs: InvalidReport())
    case = Case(
        id="invalid-report",
        detector="LK201",
        kind="control",
        expected=Verdict.CLEAR,
        build=lambda seed, backend: CaseInputs(
            data=np.zeros((3, 3)),
            kwargs={"target": "c2", "time": "c0"},
        ),
    )
    observation = run._run_case(case, "numpy", seed=0)
    assert observation.verdict == Verdict.UNDETERMINED.value
    assert observation.error is not None
    assert "report-v1" in observation.error
    assert not observation.deterministic


def test_grouped_rolling_recipe_values_match_each_entity_on_both_backends() -> None:
    import narwhals as nw
    from benchmarks.base import Regime, synth_frame
    from benchmarks.recipes.lk101 import centered_rolling, trailing_rolling

    for backend in ("pandas", "polars"):
        data = synth_frame(backend, regime=Regime(1, "h", "ten"))
        for transform, centered in ((trailing_rolling, False), (centered_rolling, True)):
            original = nw.from_native(data)
            output = nw.from_native(transform(data))
            for entity in Regime(1, "h", "ten").entities:
                values = original.filter(nw.col("entity") == entity).get_column("x").to_list()
                actual = output.filter(nw.col("entity") == entity).get_column("feature").to_list()
                expected = []
                for i in range(len(values)):
                    start = max(0, i - (2 if centered else 4))
                    stop = min(len(values), i + (3 if centered else 1))
                    window = values[start:stop]
                    expected.append(sum(window) / len(window))
                assert actual == expected
