"""Recipe registry. Import every recipe module here."""

from __future__ import annotations

from benchmarks.base import Case
from benchmarks.recipes import lk101, lk102, lk103, lk201, lk202, lk203, lk204, lk205

ALL_CASES: tuple[Case, ...] = (
    *lk101.ALL_CASES,
    *lk102.ALL_CASES,
    *lk103.ALL_CASES,
    *lk201.ALL_CASES,
    *lk202.ALL_CASES,
    *lk203.ALL_CASES,
    *lk204.ALL_CASES,
    *lk205.ALL_CASES,
)

__all__ = ["ALL_CASES"]
