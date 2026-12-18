"""Recipe registry. Import every recipe module here."""

from __future__ import annotations

from benchmarks.base import Case
from benchmarks.recipes import lk000, lk101, lk102, lk201, lk202

ALL_CASES: tuple[Case, ...] = (
    *lk000.ALL_CASES,
    *lk101.ALL_CASES,
    *lk102.ALL_CASES,
    *lk201.ALL_CASES,
    *lk202.ALL_CASES,
)

__all__ = ["ALL_CASES"]
