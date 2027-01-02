"""Audit orchestration: contract gate, detector scheduling, report assembly."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import timedelta
from graphlib import TopologicalSorter
from typing import Any, Final, Literal, cast

from pydantic import JsonValue

from chrona.backends._common import UnsupportedBackendError
from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.context import AuditContext, EvidenceStore, FrameLike, SplitIndices
from chrona.detectors.registry import all_detectors
from chrona.duration import parse_duration
from chrona.report import AuditReport, Finding, Reason, Verdict

CONTRACT_CODE: Final = "LK999"
TimeKind: Final = {"numeric", "datetime", "date", "duration"}
_GOALS: Final = {"future_time", "new_entities"}
_ROW_SEMANTICS: Final = {"origin", "target"}


def _backend_and_frame(data: Any) -> tuple[FrameLike, str]:
    module = type(data).__module__.split(".")[0]
    if module in {"pandas", "polars"}:
        try:
            return Frame(data), module
        except UnsupportedBackendError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise UnsupportedBackendError(str(exc)) from exc
    if module == "numpy":
        try:
            return ArrayFrame(data), "numpy"
        except Exception as exc:
            raise UnsupportedBackendError(str(exc)) from exc
    raise UnsupportedBackendError(f"unsupported input type: {type(data).__name__}")


def _contract_finding(
    reason: Reason,
    title: str,
    *,
    message: str | None = None,
    columns: Sequence[str] = (),
    verdict: Verdict = Verdict.OUT_OF_SCOPE,
) -> Finding:
    return Finding(
        code=CONTRACT_CODE,
        verdict=verdict,
        title=title,
        reason=reason,
        message=message,
        columns=tuple(columns),
        fix="Provide input inside the documented v0.1 scope; see docs/scope.md.",
    )


def _coerce_lags(
    availability_lags: Mapping[str, str | timedelta | int | float] | None,
) -> tuple[dict[str, timedelta], list[Finding]]:
    lags: dict[str, timedelta] = {}
    findings: list[Finding] = []
    if not availability_lags:
        return lags, findings
    for column, declaration in availability_lags.items():
        try:
            lags[column] = parse_duration(declaration)
        except (TypeError, ValueError, OverflowError) as exc:
            findings.append(
                _contract_finding(
                    Reason.LAG_UNRESOLVABLE,
                    f"Publication lag for {column!r} cannot be parsed",
                    message=str(exc),
                    columns=(column,),
                    verdict=Verdict.UNDETERMINED,
                )
            )
    return lags, findings


def _validate_split(
    split: SplitIndices | None,
    height: int,
) -> list[Finding]:
    if split is None:
        return []
    findings: list[Finding] = []
    train = set(split.train)
    test = set(split.test)
    if len(train) != len(split.train) or len(test) != len(split.test):
        findings.append(
            _contract_finding(Reason.SPLIT_INVALID, "Split contains duplicate row positions")
        )
    if train & test:
        findings.append(
            _contract_finding(
                Reason.SPLIT_INVALID,
                "Train and test splits overlap",
                message=f"{len(train & test)} shared row positions",
            )
        )
    for name, positions in (("train", split.train), ("test", split.test)):
        if any(position >= height for position in positions):
            findings.append(
                _contract_finding(
                    Reason.SPLIT_INVALID,
                    f"{name} split contains out-of-range positions",
                    message=f"frame has {height} rows",
                )
            )
            break
    if len(split.train) + len(split.test) > height:
        findings.append(
            _contract_finding(
                Reason.SPLIT_INVALID,
                "Split covers more rows than the frame contains",
            )
        )
    return findings


def _validate(
    frame: FrameLike,
    *,
    target: str,
    time: str,
    entity: str | None,
    horizon: int,
    split_scope: str | None,
    goal: str,
    row_semantics: str | None,
    split: SplitIndices | None,
    transform_fn: Any,
) -> list[Finding]:
    findings: list[Finding] = []
    columns = frame.columns()
    if frame.is_empty():
        findings.append(_contract_finding(Reason.EMPTY_FRAME, "Input frame is empty"))
    if time not in columns:
        findings.append(
            _contract_finding(
                Reason.NO_TIME_COLUMN,
                f"Time column {time!r} not found",
                columns=(time,),
            )
        )
    elif frame.schema().get(time) not in TimeKind:
        findings.append(
            _contract_finding(
                Reason.TIME_NOT_ORDERABLE,
                f"Time column {time!r} is not numeric or temporal",
                message=f"dtype kind: {frame.schema().get(time)}",
                columns=(time,),
            )
        )
    if target not in columns:
        findings.append(
            _contract_finding(
                Reason.TARGET_MISSING,
                f"Target column {target!r} not found",
                columns=(target,),
            )
        )
    if entity is not None and entity not in columns:
        findings.append(
            _contract_finding(
                Reason.NO_ENTITY_COLUMN,
                f"Entity column {entity!r} not found",
                columns=(entity,),
            )
        )
    if entity is None and goal == "new_entities":
        findings.append(
            _contract_finding(
                Reason.NO_ENTITY_COLUMN,
                'goal="new_entities" requires an entity column',
            )
        )
    if not isinstance(horizon, int) or isinstance(horizon, bool) or horizon < 1:
        findings.append(
            _contract_finding(
                Reason.HORIZON_INVALID,
                "horizon must be an integer >= 1",
                message=f"got {horizon!r}",
            )
        )
    if split_scope not in (None, "global", "entity"):
        findings.append(
            _contract_finding(Reason.SPLIT_INVALID, f"Unknown split_scope {split_scope!r}")
        )
    elif split_scope == "entity" and (entity is None or goal != "future_time"):
        findings.append(
            _contract_finding(
                Reason.SPLIT_INVALID,
                'split_scope="entity" requires an entity column and goal="future_time"',
            )
        )
    if goal not in _GOALS:
        findings.append(_contract_finding(Reason.GOAL_NOT_GIVEN, f"Unknown goal {goal!r}"))
    if row_semantics is not None and row_semantics not in _ROW_SEMANTICS:
        findings.append(
            _contract_finding(
                Reason.INVALID_ROW_SEMANTICS,
                f"Unknown row_semantics {row_semantics!r}",
            )
        )
    if transform_fn is not None and not callable(transform_fn):
        findings.append(
            _contract_finding(
                Reason.NO_TRANSFORM_FN,
                "transform_fn is not callable",
                columns=(),
            )
        )
    findings.extend(_validate_split(split, frame.height()))
    return findings


def _scope(
    *,
    backend: str,
    frame: FrameLike,
    target: str,
    time: str,
    entity: str | None,
    horizon: int,
    split_scope: str | None,
    goal: str,
    row_semantics: str | None,
    split: SplitIndices | None,
    seed: int,
    time_budget_s: float,
    detector_codes: Sequence[str],
) -> dict[str, Any]:
    return {
        "backend": backend,
        "target": target,
        "time": time,
        "entity": entity,
        "goal": goal,
        "split_scope": split_scope,
        "horizon": horizon,
        "row_semantics": row_semantics,
        "rows": frame.height(),
        "columns": len(frame.columns()),
        "split": split.as_dict() if split else None,
        "seed": seed,
        "time_budget_s": time_budget_s,
        "detectors": list(detector_codes),
        "detectors_skipped": [],
        "depth_measured": False,
    }


def _is_missing_requirement(ctx: AuditContext, field: str) -> bool:
    value = getattr(ctx, field, None)
    if field == "availability_lags":
        return not value
    return value is None


def _detector_classes(codes: Iterable[str] | None) -> tuple[type[Any], ...]:
    available = {cls.code: cls for cls in all_detectors()}
    requested = set(available) if codes is None else set(codes)
    unknown = requested - available.keys()
    if unknown:
        raise ValueError(f"unknown detector code(s): {', '.join(sorted(unknown))}")
    graph = {
        code: tuple(sorted(requested.intersection(getattr(available[code], "depends_on", ()))))
        for code in sorted(requested)
    }
    return tuple(available[code] for code in TopologicalSorter(graph).static_order())


def run_audit(
    data: Any,
    *,
    target: str,
    time: str,
    entity: str | None = None,
    horizon: int = 1,
    split_scope: Literal["global", "entity"] | None = None,
    goal: Literal["future_time", "new_entities"] = "future_time",
    row_semantics: Literal["origin", "target"] | None = None,
    split: SplitIndices | None = None,
    transform_fn: Any = None,
    pipeline: Any = None,
    availability_lags: Mapping[str, str | timedelta | int | float] | None = None,
    seed: int = 0,
    time_budget_s: float = 60.0,
    detectors: Iterable[str] | None = None,
) -> AuditReport:
    """Run the contract gate and every selected detector, returning a report."""

    classes = _detector_classes(detectors)
    codes = [cls.code for cls in classes]

    try:
        frame, backend = _backend_and_frame(data)
    except UnsupportedBackendError as exc:
        finding = _contract_finding(
            Reason.BACKEND_UNSUPPORTED,
            "Input type is not supported",
            message=str(exc),
        )
        return AuditReport.build([finding], {"backend": "unsupported"})

    lags, lag_findings = _coerce_lags(availability_lags)
    if row_semantics is None and not availability_lags:
        row_semantics = "origin"
    scope = _scope(
        backend=backend,
        frame=frame,
        target=target,
        time=time,
        entity=entity,
        horizon=horizon,
        split_scope=split_scope,
        goal=goal,
        row_semantics=row_semantics,
        split=split,
        seed=seed,
        time_budget_s=time_budget_s,
        detector_codes=codes,
    )

    findings = lag_findings + _validate(
        frame,
        target=target,
        time=time,
        entity=entity,
        horizon=horizon,
        split_scope=split_scope,
        goal=goal,
        row_semantics=row_semantics,
        split=split,
        transform_fn=transform_fn,
    )
    if findings:
        scope["detectors_run"] = []
        scope["detectors_skipped"] = codes
        return AuditReport.build(findings, cast(dict[str, JsonValue], scope))

    evidence = EvidenceStore()
    ctx = AuditContext(
        frame=frame,
        target=target,
        time=time,
        entity=entity,
        horizon=horizon,
        row_semantics=row_semantics,
        split_scope=split_scope,
        goal=goal,
        split=split,
        transform_fn=transform_fn,
        pipeline=pipeline,
        availability_lags=lags,
        seed=seed,
        time_budget_s=time_budget_s,
        evidence=evidence,
    )

    run_codes: list[str] = []
    skipped: list[str] = []
    results: list[Finding] = []
    for cls in classes:
        missing = sorted(field for field in cls.requires if _is_missing_requirement(ctx, field))
        if missing:
            skipped.append(cls.code)
            results.append(
                Finding(
                    code=cls.code,
                    verdict=Verdict.UNDETERMINED,
                    title=f"{cls.code} could not run: missing context",
                    reason=getattr(cls, "missing_reasons", {}).get(
                        missing[0], Reason.MISSING_CONTEXT
                    ),
                    message="missing: " + ", ".join(missing),
                )
            )
            continue
        run_codes.append(cls.code)
        if cls.code == "LK101":
            evidence.set("lookahead_depth_incomplete", True)
        try:
            detector = cls()
            finding = cast(Finding, detector.run(ctx))
        except Exception as exc:
            results.append(
                Finding(
                    code=cls.code,
                    verdict=Verdict.UNDETERMINED,
                    title=f"{cls.code} raised an internal error",
                    reason=Reason.INTERNAL_ERROR,
                    message=f"{type(exc).__name__}: {exc}",
                )
            )
            continue
        if finding.code != cls.code:
            results.append(
                Finding(
                    code=cls.code,
                    verdict=Verdict.UNDETERMINED,
                    title=f"{cls.code} returned a mismatched finding",
                    reason=Reason.INTERNAL_ERROR,
                    message=f"got {finding.code}",
                )
            )
            continue
        results.append(finding)
        if cls.code == "LK101" and finding.verdict is Verdict.CLEAR:
            evidence.set("lookahead_depth_incomplete", False)

    scope["detectors_run"] = run_codes
    scope["detectors_skipped"] = skipped
    depth = evidence.get("lookahead_depth")
    if depth is not None:
        scope["lookahead_depth"] = depth
        scope["depth_measured"] = True
    if evidence.get("lookahead_depth_incomplete", False):
        scope["depth_is_lower_bound"] = True
    for field in ("lookahead_coverage", "target_availability_coverage"):
        coverage = evidence.get(field)
        if coverage is not None:
            scope[field] = coverage
    return AuditReport.build(results, cast(dict[str, JsonValue], scope))
