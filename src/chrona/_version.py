"""Package version, resolved once."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__: str = version("chrona")
except PackageNotFoundError:  # pragma: no cover - editable/source checkout
    __version__ = "0.1.1"
