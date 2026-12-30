"""PDF text extraction, repeated-header removal, and section detection."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz


@dataclass(frozen=True)
class Section:
    """A logical PDF section and the page on which it starts."""

    title: str
    text: str
    page_number: int


_WHITESPACE = re.compile(r"\s+")
_DIGITS = re.compile(r"\d+")
_NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+\S")
_BULLET = re.compile(r"^(?:[-*•▪◦]|\d+[.)])\s+")


def _normalize_line(line: str) -> str:
    """Normalize a line for matching headers that contain varying page numbers."""
    return _DIGITS.sub("#", _WHITESPACE.sub(" ", line).strip()).casefold()


def _repeated_margin_lines(pages: list[list[str]]) -> set[str]:
    """Find normalized lines repeated near the top or bottom of most pages."""
    if len(pages) < 2:
        return set()

    margin_counts: Counter[str] = Counter()
    for lines in pages:
        visible = [line.strip() for line in lines if line.strip()]
        for line in set(visible[:3] + visible[-3:]):
            normalized = _normalize_line(line)
            if normalized:
                margin_counts[normalized] += 1

    threshold = max(2, math.ceil(len(pages) * 0.6))
    return {line for line, count in margin_counts.items() if count >= threshold}


def _is_heading(line: str) -> bool:
    """Recognize common heading styles without relying on PDF font metadata."""
    stripped = line.strip()
    if not stripped or len(stripped) > 100 or _BULLET.match(stripped):
        return False
    if stripped.endswith((".", "!", "?", ";", ",")):
        return False
    if _NUMBERED_HEADING.match(stripped):
        return True

    letters = [char for char in stripped if char.isalpha()]
    if not letters:
        return False
    uppercase_ratio = sum(char.isupper() for char in letters) / len(letters)
    if len(letters) >= 3 and uppercase_ratio > 0.8:
        return True

    words = stripped.split()
    return (
        len(stripped) <= 70
        and len(words) <= 9
        and words[0][0].isupper()
        and not stripped.endswith(":")
    )


def _make_sections(pages: list[list[str]]) -> list[Section]:
    """Split cleaned page lines into sections, preserving their start pages."""
    sections: list[Section] = []
    current_title = "Document"
    current_lines: list[str] = []
    current_page = 1
    has_heading = False

    def save_current() -> None:
        text = "\n".join(current_lines).strip()
        if text:
            sections.append(Section(current_title, text, current_page))

    for page_number, lines in enumerate(pages, start=1):
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                if current_lines and current_lines[-1] != "":
                    current_lines.append("")
                continue
            if _is_heading(line):
                save_current()
                current_title = line
                current_lines = []
                current_page = page_number
                has_heading = True
            else:
                current_lines.append(line)

    save_current()
    if not has_heading and sections:
        sections = [Section("Document", "\n".join(s.text for s in sections), 1)]
    return sections


def extract_sections(pdf_path: str | Path) -> list[Section]:
    """Extract readable text from a PDF and divide it into logical sections.

    Repeated lines in the top or bottom margins are removed when they appear
    on at least 60% of pages. Raises ``FileNotFoundError`` for missing paths
    and propagates errors reported by PyMuPDF for invalid or unreadable PDFs.
    """
    path = Path(pdf_path)
    with fitz.open(path) as document:
        raw_pages = [page.get_text("text", sort=True).splitlines() for page in document]

    repeated = _repeated_margin_lines(raw_pages)
    cleaned_pages: list[list[str]] = []
    for lines in raw_pages:
        cleaned_pages.append(
            [
                line
                for line in lines
                if not line.strip() or _normalize_line(line) not in repeated
            ]
        )
    return _make_sections(cleaned_pages)
