"""The dependency boundary: only backends may import pandas, polars, or torch."""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN = {"pandas", "polars", "torch"}
SRC = Path(__file__).resolve().parents[2] / "src" / "chrona"


def test_only_backends_import_frameworks() -> None:
    violations: list[str] = []
    for path in SRC.rglob("*.py"):
        if "backends" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in FORBIDDEN:
                        violations.append(f"{path}: import {alias.name}")
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.split(".")[0] in FORBIDDEN
            ):
                violations.append(f"{path}: from {node.module}")
    assert violations == []
