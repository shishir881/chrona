"""Registry tests."""

from __future__ import annotations

import pytest

from chrona.detectors.registry import _REGISTRY, all_detectors, get_detector, register


def test_lk000_is_not_registered() -> None:
    codes = [detector.code for detector in all_detectors()]
    assert "LK000" not in codes
    with pytest.raises(KeyError):
        get_detector("LK000")


def test_unknown_detector() -> None:
    with pytest.raises(KeyError):
        get_detector("LK999")


def test_register_requires_valid_code() -> None:
    class Bad:
        code = "nope"
        requires: frozenset[str] = frozenset()
        can_leak = True

    with pytest.raises(ValueError, match="LKddd"):
        register(Bad)


def test_register_requires_attributes() -> None:
    class Missing:
        code = "LK901"

    with pytest.raises(ValueError, match="requires"):
        register(Missing)


def test_duplicate_registration_rejected() -> None:
    class First:
        code = "LK902"
        requires: frozenset[str] = frozenset()
        can_leak = True

    class Second:
        code = "LK902"
        requires: frozenset[str] = frozenset()
        can_leak = True

    register(First)
    try:
        with pytest.raises(ValueError, match="duplicate"):
            register(Second)
    finally:
        _REGISTRY.pop("LK902", None)


def test_register_is_idempotent_for_same_class() -> None:
    class Only:
        code = "LK903"
        requires: frozenset[str] = frozenset()
        can_leak = True

    assert register(Only) is Only
    assert register(Only) is Only
    _REGISTRY.pop("LK903", None)
