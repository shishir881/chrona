"""Detector registry. Importing :mod:`chrona.detectors` registers every module."""

from __future__ import annotations

import re
from typing import Any, TypeVar

_CODE = re.compile(r"^LK\d{3}$")
_REGISTRY: dict[str, type[Any]] = {}

DetectorT = TypeVar("DetectorT", bound=type[Any])


def register(cls: DetectorT) -> DetectorT:
    code = getattr(cls, "code", None)
    if not isinstance(code, str) or _CODE.match(code) is None:
        raise ValueError(f"detector {cls!r} must define code matching LKddd")
    existing = _REGISTRY.get(code)
    if existing is not None and existing is not cls:
        raise ValueError(f"duplicate detector code {code}: {existing!r} and {cls!r}")
    for attribute in ("requires", "can_leak"):
        if not hasattr(cls, attribute):
            raise ValueError(f"detector {code} must define {attribute}")
    _REGISTRY[code] = cls
    return cls


def all_detectors() -> tuple[type[Any], ...]:
    return tuple(_REGISTRY[code] for code in sorted(_REGISTRY))


def get_detector(code: str) -> type[Any]:
    try:
        return _REGISTRY[code]
    except KeyError as exc:
        raise KeyError(f"unknown detector: {code}") from exc
