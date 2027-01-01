"""PDF text extraction, repeated-header removal, and section detection."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable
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
_PAGE_NUMBER = re.compile(r"\bpages?\s+\d+(?:\s*(?:/|sur|of)\s*\d+)?$")
_NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+\S")
_BULLET = re.compile(r"^(?:[-*•▪◦]|\d+[.)])\s+")


def _normalize_line(line: str) -> str:
    """Normalize a line for matching headers that contain varying page numbers."""
    normalized = _WHITESPACE.sub(" ", line).strip().casefold()
    # Only explicit page labels are variable; digits may be substantive facts.
    return _PAGE_NUMBER.sub("page #", normalized)


def _margin_indices(lines: list[str]) -> set[int]:
    visible = [index for index, line in enumerate(lines) if line.strip()]
    return set(visible[:3] + visible[-3:])


def _repeated_margin_lines(pages: list[list[str]]) -> set[str]:
    """Find normalized lines repeated near the top or bottom of most pages."""
    if len(pages) < 2:
        return set()

    margin_counts: Counter[str] = Counter()
    for lines in pages:
        margin_counts.update({_normalize_line(lines[index]) for index in _margin_indices(lines)})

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


def _make_sections(pages: Iterable[list[str]]) -> list[Section]:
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
            if _is_heading(line) and (not has_heading or current_lines):
                save_current()
                current_title = line
                current_lines = []
                current_page = page_number
                has_heading = True
            else:
                if not has_heading and not current_lines:
                    current_page = page_number
                current_lines.append(line)

    if has_heading and not current_lines:
        # A final heading candidate may actually be substantive text.
        if sections:
            previous = sections[-1]
            sections[-1] = Section(previous.title, f"{previous.text}\n{current_title}", previous.page_number)
        else:
            sections.append(Section("Document", current_title, current_page))
    else:
        save_current()
    return sections


def extract_sections(pdf_path: str | Path) -> list[Section]:
    """Extract readable text from a PDF and divide it into logical sections.

    Repeated lines in the top or bottom margins are removed when they appear
    on at least 60% of pages. Raises ``FileNotFoundError`` for missing paths
    and propagates errors reported by PyMuPDF for invalid or unreadable PDFs.
    """
    with fitz.open(Path(pdf_path)) as document:
        return extract_document_sections(document)


def extract_document_sections(document: fitz.Document, max_raw_text_chars: int | None = None,
                              max_retained_chars: int | None = None) -> list[Section]:
    """Use an already-open PDF; optionally stop before retaining excess raw text."""
    raw_pages = []
    raw_chars = retained_chars = 0
    for page in document:
        text = page.get_text("text", sort=True)
        raw_chars += len(text)
        if max_raw_text_chars is not None and raw_chars > max_raw_text_chars:
            raise ValueError("Ce PDF contient trop de texte brut. Découpe-le en chapitres.")
        lines = text.splitlines()
        if max_retained_chars is not None:
            # Margin cleanup can only remove the first/last three visible
            # lines. Interior non-space characters necessarily survive.
            visible = [line for line in map(str.strip, lines) if line]
            retained_chars += sum(map(len, visible[3:-3]))
            if retained_chars > max_retained_chars:
                raise ValueError("Ce document contient trop de texte. Découpe-le en chapitres.")
        raw_pages.append(lines)

    repeated = _repeated_margin_lines(raw_pages)

    def cleaned_pages():
        for lines in raw_pages:
            margins = _margin_indices(lines)
            yield [line for index, line in enumerate(lines)
                   if index not in margins or _normalize_line(line) not in repeated]

    return _make_sections(cleaned_pages())
