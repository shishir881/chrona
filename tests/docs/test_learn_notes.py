"""The learning notes follow the fixed template and word budget."""

from __future__ import annotations

import re
from pathlib import Path

LEARN = Path(__file__).resolve().parents[2] / "docs" / "learn"
WORD = re.compile(r"\b[\w'-]+\b")
REQUIRED = (
    "## Goal",
    "## What changed",
    "## What I learned",
    "## Evidence",
    "## Next micro-step",
)


def _notes() -> list[Path]:
    return sorted(LEARN.glob("[0-9][0-9]-*.md"))


def test_template_exists() -> None:
    template = LEARN / "000-template.md"
    assert template.is_file()
    for heading in REQUIRED:
        assert heading in template.read_text(encoding="utf-8")


def test_there_is_at_least_one_note() -> None:
    assert _notes()


def test_each_note_has_the_template_sections() -> None:
    for note in _notes():
        text = note.read_text(encoding="utf-8")
        for heading in REQUIRED:
            assert heading in text, f"{note.name} is missing {heading!r}"


def test_each_note_is_about_250_words() -> None:
    for note in _notes():
        words = len(WORD.findall(note.read_text(encoding="utf-8")))
        assert 200 <= words <= 300, f"{note.name}: {words} words (expected 200-300)"
