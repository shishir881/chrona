"""Parsing for declared publication lags such as ``"6h"`` or ``"1D"``."""

from __future__ import annotations

import re
from datetime import timedelta

_PATTERN = re.compile(r"^\s*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>[smhdw])\s*$", re.IGNORECASE)

_SECONDS = {
    "s": 1.0,
    "m": 60.0,
    "h": 3_600.0,
    "d": 86_400.0,
    "w": 604_800.0,
}


def parse_duration(value: str | timedelta | int | float) -> timedelta:
    """Parse a lag declaration into a :class:`datetime.timedelta`.

    Accepted forms: ``"30s"``, ``"15m"``, ``"6h"``, ``"1d"``, ``"2w"``, an
    integer/float number of seconds, or an existing ``timedelta``.
    """

    if isinstance(value, timedelta):
        if value < timedelta(0):
            raise ValueError("duration must be non-negative")
        return value
    if isinstance(value, bool):
        raise ValueError("duration must be a number or duration string")
    if isinstance(value, int | float):
        if value < 0:
            raise ValueError("duration must be non-negative")
        return timedelta(seconds=float(value))
    match = _PATTERN.match(value)
    if match is None:
        raise ValueError(f"cannot parse duration: {value!r}")
    amount = float(match.group("value"))
    unit = match.group("unit").lower()
    return timedelta(seconds=amount * _SECONDS[unit])
