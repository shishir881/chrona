"""Detector package. Importing this package registers every detector module."""

from __future__ import annotations

from chrona.detectors import lk101_lookahead as _lk101_lookahead  # noqa: F401
from chrona.detectors import lk102_fit_order as _lk102_fit_order  # noqa: F401
from chrona.detectors import lk103_publication_lag as _lk103_publication_lag  # noqa: F401
from chrona.detectors import lk201_split_order as _lk201_split_order  # noqa: F401
from chrona.detectors import lk202_gap as _lk202_gap  # noqa: F401
from chrona.detectors import lk203_entity_overlap as _lk203_entity_overlap  # noqa: F401
from chrona.detectors import lk204_duplicates as _lk204_duplicates  # noqa: F401
from chrona.detectors import lk205_cross_entity as _lk205_cross_entity  # noqa: F401
from chrona.detectors.registry import all_detectors, get_detector, register

__all__ = ["all_detectors", "get_detector", "register"]
