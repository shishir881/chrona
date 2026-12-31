"""Parsing for declared publication lags such as ``"6h"`` or ``"1D"``."""

from __future__ import annotations

import re
from datetime import timedelta
from decimal import Decimal

_PATTERN = re.compile(r"^\s*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>[smhdw])\s*$", re.IGNORECASE)

_SECONDS = {
    "s": 1,
    "m": 60,
    "h": 3_600,
    "d": 86_400,
    "w": 604_800,
}


def _whole_duration(value: Decimal, seconds: int = 1) -> timedelta:
    if not value.is_finite() or value < 0:
        raise ValueError("duration must be finite and non-negative")
    numerator, denominator = value.as_integer_ratio()
    micros, remainder = divmod(numerator * seconds * 1_000_000, denominator)
    if remainder:
        raise ValueError("duration must be representable in whole microseconds")
    return timedelta(microseconds=micros)


def parse_duration(value: str | timedelta | int | float) -> timedelta:
    """Parse a lag declaration into a :class:`datetime.timedelta`.

    Accepted forms: ``"30s"``, ``"15m"``, ``"6h"``, ``"1d"``, ``"2w"``, an
    integer/float number of seconds, or an existing ``timedelta``. Declared
    delays must be exactly representable in whole microseconds.
    """

    if isinstance(value, timedelta):
        if value < timedelta(0):
            raise ValueError("duration must be non-negative")
        normalized = timedelta(
            days=value.days, seconds=value.seconds, microseconds=value.microseconds
        )
        if normalized != value:
            raise ValueError("duration must be representable in whole microseconds")
        return normalized
    if isinstance(value, bool):
        raise ValueError("duration must be a number or duration string")
    if isinstance(value, int | float):
        return _whole_duration(Decimal(str(value)))
    match = _PATTERN.match(value)
    if match is None:
        raise ValueError(f"cannot parse duration: {value!r}")
    amount = Decimal(match.group("value"))
    unit = match.group("unit").lower()
    return _whole_duration(amount, _SECONDS[unit])
