"""LK205 — isolated temporal and unseen-entity perturbation proofs."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, ClassVar, Final, cast

from pydantic import JsonValue

from chrona.backends._common import (
    FrameError,
    is_missing,
    quantile_index,
    scalar_entity_key,
    temporal_order_key,
    values_equal,
)
from chrona.backends.frames import Frame
from chrona.context import AuditContext
from chrona.detectors._split_common import json_key, json_time, precheck, undetermined
from chrona.detectors._transform_common import run_failure, unalignable, validate_output
from chrona.detectors.registry import register
from chrona.perturb import DEFAULT_ATOL, DEFAULT_MODES, DEFAULT_QUANTILES, DEFAULT_RTOL, run_once
from chrona.report import Evidence, Finding, Reason, Verdict

_CODE: Final = "LK205"
_MAX_SOURCES: Final = 2
EntityKey = tuple[str, Any]


@dataclass(frozen=True, slots=True)
class Window:
    source: EntityKey
    cutoff: Any
    positions: tuple[int, ...]
    affected_rows: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Plan:
    windows: tuple[Window, ...]
    possible_pairs: int
    eligible_pairs: int
    sampled_pairs: int
    sources: tuple[EntityKey, ...]


@dataclass(frozen=True, slots=True)
class Output:
    frame: Frame
    encoded: dict[str, list[bytes]]


def _normalize_time(value: Any) -> Any:
    if is_missing(value) or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError("every time key must be present and finite")
    if isinstance(value, datetime) and value.utcoffset() is not None:
        return value.astimezone(UTC)
    return value


def _groups(entities: list[Any]) -> dict[EntityKey, list[int]]:
    groups: dict[EntityKey, list[int]] = {}
    for position, entity in enumerate(entities):
        key = scalar_entity_key(entity)
        if key is None:
            raise ValueError("every entity key must have a supported nonmissing scalar ID")
        groups.setdefault(key, []).append(position)
    # Equal numeric IDs with different types have ambiguous membership.
    if len({key[1] for key in groups}) != len(groups):
        raise ValueError("entity IDs have ambiguous mixed numeric identity")
    return groups


def _plan(
    ctx: AuditContext, groups: dict[EntityKey, list[int]], times: list[Any], deadline: float
) -> Plan:
    split = ctx.split
    assert split is not None
    holdout = ctx.goal == "new_entities"
    if holdout:
        train_positions = set(split.train)
        test_positions = set(split.test)
        train = [key for key, rows in groups.items() if any(i in train_positions for i in rows)]
        test = [key for key, rows in groups.items() if any(i in test_positions for i in rows)]
        if set(train).intersection(test):
            raise ValueError("entity holdout requires disjoint train and test entity IDs")
        eligible = {key: train for key in test}
        possible_pairs = len(train) * len(test)
        cutoffs: dict[EntityKey, tuple[Any, ...]] = {}
    else:
        cutoffs = {}
        for key, rows in groups.items():
            ordered = sorted(times[i] for i in rows)
            cutoffs[key] = tuple(
                dict.fromkeys(ordered[quantile_index(len(ordered), q)] for q in DEFAULT_QUANTILES)
            )
        eligible = {}
        for source, rows in groups.items():
            if time.monotonic() >= deadline:
                raise TimeoutError("time budget exhausted while planning entity pairs")
            latest = max(times[i] for i in rows)
            targets = [
                target
                for target, boundaries in cutoffs.items()
                if target != source and any(cutoff < latest for cutoff in boundaries)
            ]
            if targets:
                eligible[source] = targets
        possible_pairs = len(groups) * (len(groups) - 1)

    candidates = list(eligible)
    selected = (
        candidates
        if len(candidates) <= _MAX_SOURCES
        else random.Random(ctx.seed).sample(candidates, _MAX_SOURCES)
    )
    windows: list[Window] = []
    for source in selected:
        if time.monotonic() >= deadline:
            raise TimeoutError("time budget exhausted while planning entity windows")
        if holdout:
            windows.append(Window(source, None, tuple(groups[source]), tuple(split.train)))
            continue
        # All selected targets with a common cutoff share the same source
        # perturbation and isolated rerun.
        affected: dict[Any, list[int]] = {}
        for target in eligible[source]:
            for cutoff in cutoffs[target]:
                if any(times[i] > cutoff for i in groups[source]):
                    affected.setdefault(cutoff, []).extend(
                        i for i in groups[target] if times[i] <= cutoff
                    )
        for cutoff, rows in affected.items():
            positions = tuple(i for i in groups[source] if times[i] > cutoff)
            windows.append(Window(source, cutoff, positions, tuple(sorted(rows))))
    return Plan(
        tuple(windows),
        possible_pairs,
        sum(len(targets) for targets in eligible.values()),
        sum(len(eligible[source]) for source in selected),
        tuple(selected),
    )


def _run_output(
    ctx: AuditContext,
    frame: Frame,
    keys: tuple[str, str],
    input_keys: dict[str, list[bytes | None]],
    deadline: float,
    context: str,
) -> tuple[Output | None, Finding | None]:
    result = run_once(ctx.transform_fn, frame.to_native(), timeout_s=deadline - time.monotonic())
    if not result.ok:
        return None, run_failure(_CODE, result, context)
    aligned, failure = validate_output(
        ctx, result.value, keys, code=_CODE, align_to_input=True, exact_keys=True
    )
    if failure is not None:
        return None, failure
    if not isinstance(aligned, Frame) or not set(aligned.columns()).difference(keys):
        return None, unalignable(_CODE, keys, "transform must return tabular feature columns")
    encoded = {name: aligned.exact_column_keys(name) for name in aligned.columns()}
    if any(None in column for column in encoded.values()):
        return None, unalignable(_CODE, keys, "output contains unsupported cell values")
    if any(encoded[name] != input_keys[name] for name in keys):
        return None, unalignable(_CODE, keys, "output keys differ at native precision")
    return Output(aligned, cast(dict[str, list[bytes]], encoded)), None


def _difference(
    original: Output, altered: Output, columns: tuple[str, ...], positions: tuple[int, ...]
) -> tuple[int, str, Any, Any] | None:
    # Exact encodings protect temporal precision and mixed scalar identities.
    # Floating-point output comparisons retain the shared numeric tolerance.
    raw: dict[str, tuple[list[Any], list[Any]]] = {}
    for position in positions:
        for name in columns:
            if original.encoded[name][position] == altered.encoded[name][position]:
                continue
            if name not in raw:
                raw[name] = original.frame.column(name), altered.frame.column(name)
            before, after = raw[name][0][position], raw[name][1][position]
            left, right = scalar_entity_key(before), scalar_entity_key(after)
            if (
                left is not None
                and right is not None
                and left[0] == right[0] == "float"
                and values_equal(before, after, rtol=DEFAULT_RTOL, atol=DEFAULT_ATOL)
            ):
                continue
            return position, name, before, after
    return None


def _trial_valid(
    altered: Frame,
    original_keys: dict[str, list[bytes | None]],
    columns: tuple[str, ...],
    positions: tuple[int, ...],
) -> bool:
    selected = set(positions)
    for name in columns:
        after = altered.exact_column_keys(name)
        before = original_keys[name]
        if None in after:
            return False
        changed = False
        for i, (old, new) in enumerate(zip(before, after, strict=True)):
            if old != new:
                if i not in selected:
                    return False
                changed = True
        if not changed:
            return False
    return bool(columns)


def _coverage(
    ctx: AuditContext, plan: Plan, completed: int, trials: int, compared: int
) -> dict[str, JsonValue]:
    return {
        "goal": ctx.goal,
        "possible_pairs": plan.possible_pairs,
        "eligible_pairs": plan.eligible_pairs,
        "sampled_pairs": plan.sampled_pairs,
        "sampled": plan.sampled_pairs < plan.eligible_pairs,
        "source_entities": [json_key(key[1]) for key in plan.sources],
        "windows_planned": len(plan.windows),
        "windows_completed": completed,
        "effective_trials": trials,
        "n_compared": compared,
    }


@register
class CrossEntityDetector:
    """Test eligible directed source/affected entity pairs under the declared goal."""

    code: ClassVar[str] = _CODE
    requires: ClassVar[frozenset[str]] = frozenset(
        {"split", "entity", "time", "transform_fn", "goal"}
    )
    missing_reasons: ClassVar[dict[str, Reason]] = {
        "split": Reason.SPLIT_NOT_GIVEN,
        "entity": Reason.NO_ENTITY_COLUMN,
        "time": Reason.NO_TIME_COLUMN,
        "transform_fn": Reason.NO_TRANSFORM_FN,
        "goal": Reason.GOAL_NOT_GIVEN,
    }
    can_leak: ClassVar[bool] = True

    def run(self, ctx: AuditContext) -> Finding:
        deadline = time.monotonic() + ctx.time_budget_s
        frame = ctx.frame
        if not isinstance(frame, Frame):
            return undetermined(_CODE, Reason.BACKEND_UNSUPPORTED, "Tabular input is required")
        if ctx.entity is None:
            return undetermined(_CODE, Reason.NO_ENTITY_COLUMN, "Entity column is required")
        if ctx.transform_fn is None or not callable(ctx.transform_fn):
            return undetermined(_CODE, Reason.NO_TRANSFORM_FN, "Feature transform is required")
        if ctx.goal not in {"future_time", "new_entities"}:
            return undetermined(_CODE, Reason.GOAL_NOT_GIVEN, "Evaluation goal is required")
        failure = precheck(ctx, _CODE, split_title="Split indices are required")
        if failure is not None:
            return failure
        assert ctx.split is not None
        if (
            len(set(ctx.split.train)) != len(ctx.split.train)
            or len(set(ctx.split.test)) != len(ctx.split.test)
            or set(ctx.split.train).intersection(ctx.split.test)
        ):
            return undetermined(_CODE, Reason.SPLIT_INVALID, "Split row positions are invalid")
        keys = (ctx.entity, ctx.time)
        try:
            entities = frame.column(ctx.entity)
            groups = _groups(entities)
            times = [_normalize_time(value) for value in frame.column(ctx.time)]
            input_keys = {name: frame.exact_column_keys(name) for name in keys}
            if any(None in values for values in input_keys.values()):
                return unalignable(_CODE, keys, "input keys cannot be represented exactly")
            order_times = (
                [temporal_order_key(value) for value in input_keys[ctx.time]]
                if frame.schema()[ctx.time] in {"datetime", "duration"}
                else times
            )
            plan = _plan(ctx, groups, order_times, deadline)
        except TimeoutError as exc:
            return undetermined(
                _CODE, Reason.CODE_TIMEOUT, "Entity pair planning timed out", message=str(exc)
            )
        except (TypeError, ValueError, OverflowError, FrameError) as exc:
            return undetermined(
                _CODE,
                Reason.MISSING_CONTEXT,
                "Entity pair windows cannot be resolved",
                message=str(exc),
            )
        if not plan.windows:
            return undetermined(
                _CODE,
                Reason.NOT_APPLICABLE,
                "No eligible cross-entity windows",
                message="at least two entities and a nonempty source/affected window are required",
            )

        value_keys = {
            name: frame.exact_column_keys(name) for name in frame.columns() if name not in keys
        }
        columns = tuple(name for name, values in value_keys.items() if None not in values)
        unsupported = len(columns) != len(value_keys)
        if not columns:
            return undetermined(
                _CODE, Reason.NOT_APPLICABLE, "No supported value columns to perturb"
            )

        original, failure = _run_output(
            ctx, frame, keys, input_keys, deadline, "original transform"
        )
        if failure is not None:
            return failure
        repeated, failure = _run_output(
            ctx, frame, keys, input_keys, deadline, "repeat original transform"
        )
        if failure is not None:
            return failure
        assert original is not None and repeated is not None
        if original.encoded != repeated.encoded:
            return undetermined(
                _CODE, Reason.NONDETERMINISTIC_CODE, "Original output could not be reproduced"
            )
        features = tuple(name for name in original.frame.columns() if name not in keys)

        completed = trials = compared = 0
        build_failed = False
        for window_index, window in enumerate(plan.windows):
            effective = False
            for mode_index, mode in enumerate(DEFAULT_MODES):
                if time.monotonic() >= deadline:
                    return undetermined(
                        _CODE, Reason.CODE_TIMEOUT, "Cross-entity trial budget exhausted"
                    )
                seed = ctx.seed + window_index * len(DEFAULT_MODES) + mode_index
                try:
                    candidate = frame.alter_rows(window.positions, columns, mode, seed)
                    altered, changed = frame.guard_alteration(candidate, window.positions, columns)
                    if not _trial_valid(altered, value_keys, changed, window.positions):
                        continue
                except Exception:
                    # A backend can refuse a proposed alteration. Keep
                    # independent valid trials, but qualify a negative check.
                    build_failed = True
                    continue
                context = f"source {window.source[1]!r}, cutoff {window.cutoff!r}, mode {mode}"
                output, failure = _run_output(ctx, altered, keys, input_keys, deadline, context)
                if failure is not None:
                    return failure
                assert output is not None
                if output.encoded.keys() != original.encoded.keys():
                    return unalignable(_CODE, keys, "feature column sets differ")
                effective = True
                trials += 1
                compared += len(window.affected_rows)
                difference = _difference(original, output, features, window.affected_rows)
                if difference is None:
                    continue
                repeated, failure = _run_output(ctx, altered, keys, input_keys, deadline, context)
                if failure is not None:
                    return failure
                assert repeated is not None
                if output.encoded != repeated.encoded:
                    return undetermined(
                        _CODE,
                        Reason.NONDETERMINISTIC_CODE,
                        "Triggering cross-entity output could not be reproduced",
                    )
                position, feature, before, after = difference
                cutoff_row = next(
                    (i for i in window.affected_rows if order_times[i] == window.cutoff), None
                )
                details = _coverage(ctx, plan, completed, trials, compared)
                details.update(
                    {
                        "source_entity": json_key(window.source[1]),
                        "source_id_type": window.source[0],
                        "affected_entity": json_key(entities[position]),
                        "cutoff": json_time(times[cutoff_row]) if cutoff_row is not None else None,
                        "cutoff_row": cutoff_row,
                        "cutoff_key": (
                            original.encoded[ctx.time][cutoff_row].hex()
                            if cutoff_row is not None
                            else None
                        ),
                        "affected_time": json_time(times[position]),
                        "affected_time_key": original.encoded[ctx.time][position].hex(),
                        "affected_row": position,
                        "feature": feature,
                        "before_value": json_key(before),
                        "after_value": json_key(after),
                        "before_key": original.encoded[feature][position].hex(),
                        "after_key": output.encoded[feature][position].hex(),
                        "mode": mode,
                        "trial_seed": seed,
                        "altered_columns": list(changed),
                        "source_rows": len(window.positions),
                    }
                )
                return Finding(
                    code=_CODE,
                    verdict=Verdict.LEAK,
                    title="Training features depend on held-out entity values"
                    if ctx.goal == "new_entities"
                    else "Feature reads another entity's future values",
                    evidence=Evidence(
                        kind="cross_entity_perturbation", details=details, seed=ctx.seed
                    ),
                    columns=changed,
                    fix=(
                        "Restrict cross-entity features to information available "
                        "under the declared evaluation goal."
                    ),
                )
            completed += int(effective)

        if time.monotonic() >= deadline:
            return undetermined(_CODE, Reason.CODE_TIMEOUT, "Cross-entity trial budget exhausted")
        evidence = Evidence(
            kind="cross_entity_sampling",
            details=_coverage(ctx, plan, completed, trials, compared),
            seed=ctx.seed,
        )
        if unsupported or build_failed or completed != len(plan.windows):
            return Finding(
                code=_CODE,
                verdict=Verdict.UNDETERMINED,
                reason=Reason.NOT_APPLICABLE,
                title="Cross-entity perturbation check is incomplete",
                message=(
                    f"{completed} of {len(plan.windows)} sampled windows had effective trials; "
                    f"unsupported columns: {unsupported}; alteration failure: {build_failed}"
                ),
                evidence=evidence,
            )
        return Finding(
            code=_CODE,
            verdict=Verdict.CLEAR,
            title="No cross-entity leakage detected in checked pairs",
            message=(
                f"checked {plan.sampled_pairs} of {plan.eligible_pairs} eligible directed pairs "
                f"in {completed} windows"
            ),
            evidence=evidence,
            columns=columns,
        )
