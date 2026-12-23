"""Shared validation for isolated feature-transform perturbation checks."""

from __future__ import annotations

from typing import Final, cast

from chrona.backends._common import FrameError
from chrona.backends.arrays import ArrayFrame
from chrona.backends.frames import Frame
from chrona.context import AuditContext, FrameLike
from chrona.detectors._split_common import undetermined
from chrona.perturb import RunResult
from chrona.report import Finding, Reason, Verdict

_TITLES: Final[dict[Reason, str]] = {
    Reason.NONDETERMINISTIC_CODE: "Feature transform is nondeterministic",
    Reason.CODE_CRASHED: "Feature transform crashed",
    Reason.CODE_TIMEOUT: "Feature transform timed out",
}


def _coerce_output(output: object) -> FrameLike:
    if isinstance(output, Frame | ArrayFrame):
        return output
    module = type(output).__module__.split(".")[0]
    if module in {"pandas", "polars"}:
        try:
            return Frame.from_native(output)
        except Exception as exc:
            raise TypeError(f"cannot wrap frame output: {exc}") from exc
    if module == "numpy":
        try:
            return ArrayFrame.from_native(output)
        except Exception as exc:
            raise TypeError(f"cannot wrap array output: {exc}") from exc
    raise TypeError(f"unsupported output type: {type(output).__name__}")


def unalignable(code: str, keys: tuple[str, ...], message: str) -> Finding:
    return undetermined(
        code,
        Reason.ROWS_NOT_ALIGNABLE,
        "Feature output cannot be aligned for perturbation",
        message=message,
        columns=keys,
    )


def run_failure(code: str, result: RunResult, context: str) -> Finding:
    reason = result.reason() or Reason.INTERNAL_ERROR
    title = _TITLES.get(reason, f"{code} could not run")
    message = result.message
    if context:
        message = f"{context}: {message}" if message else context
    return Finding(
        code=code,
        verdict=Verdict.UNDETERMINED,
        title=title,
        reason=reason,
        message=message or None,
    )


def validate_output(
    ctx: AuditContext,
    output: object,
    keys: tuple[str, ...],
    *,
    code: str,
    align_to_input: bool = False,
    exact_keys: bool = False,
) -> tuple[FrameLike | None, Finding | None]:
    try:
        frame = _coerce_output(output)
    except Exception as exc:
        return None, unalignable(code, keys, f"transform_fn output is not frame-like: {exc}")
    expected = ctx.frame.height()
    if frame.height() != expected:
        return (
            None,
            unalignable(
                code,
                keys,
                f"transform_fn output has {frame.height()} row(s), expected {expected}",
            ),
        )
    missing_keys = [key for key in keys if key not in frame.columns()]
    if missing_keys:
        return (
            None,
            unalignable(
                code,
                keys,
                "transform_fn output is missing key column(s): " + ", ".join(missing_keys),
            ),
        )
    # Validate the full key set before slicing. Empty prefixes otherwise compare equal.
    try:
        original = cast(Frame, ctx.frame)
        if exact_keys:
            expected_keys = list(
                zip(*(original.exact_column_keys(name) for name in keys), strict=True)
            )
            actual_keys = list(zip(*(frame.exact_column_keys(name) for name in keys), strict=True))
            if any(None in key for key in (*expected_keys, *actual_keys)):
                raise FrameError("unsupported exact output key")
            positions = {key: i for i, key in enumerate(actual_keys)}
            if (
                len(set(expected_keys)) != expected
                or len(positions) != expected
                or set(expected_keys) != positions.keys()
            ):
                raise FrameError("exact row keys differ or are not unique")
            aligned = cast(Frame, frame).take([positions[key] for key in expected_keys])
        else:
            _, aligned = original.key_align(cast(Frame, frame), list(keys))
    except (TypeError, ValueError, FrameError) as exc:
        return None, unalignable(code, keys, f"output keys differ from input keys: {exc}")
    return aligned if align_to_input else frame, None
