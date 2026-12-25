"""Importable callables used by CLI configuration tests."""

from __future__ import annotations

from typing import Any


def identity(data: Any) -> Any:
    """Return the native frame unchanged."""

    return data


def make_pipeline() -> object:
    """Return a harmless stand-in object for config-resolution tests."""

    return object()


def broken_pipeline() -> object:
    """Raise to exercise the config error path."""

    raise RuntimeError("factory failed")


def none_pipeline() -> None:
    """Return nothing to exercise the factory validation path."""

    return None


not_callable = 42
