"""Basic tests for PDF extraction and cleanup."""

from pathlib import Path

import pymupdf as fitz

from src.extractor import _repeated_margin_lines, extract_sections


def _make_pdf(path: Path, pages: list[str]) -> None:
    document = fitz.open()
    for text in pages:
        page = document.new_page()
        page.insert_text((72, 72), text)
    document.save(path)
    document.close()


def test_extracts_text_into_sections(tmp_path: Path) -> None:
    pdf_path = tmp_path / "lesson.pdf"
    _make_pdf(pdf_path, ["Introduction\nLa mémoire est un processus important."])

    sections = extract_sections(pdf_path)

    assert len(sections) == 1
    assert sections[0].title == "Introduction"
    assert "La mémoire est un processus important." in sections[0].text


def test_removes_repeated_headers_and_footers(tmp_path: Path) -> None:
    pdf_path = tmp_path / "lesson.pdf"
    _make_pdf(
        pdf_path,
        [
            "Cours de biologie\nCellule\nLa cellule est l'unité de base.\nPage 1",
            "Cours de biologie\nMembrane\nLa membrane protège la cellule.\nPage 2",
        ],
    )

    sections = extract_sections(pdf_path)
    extracted = "\n".join(section.text for section in sections)

    assert "Cours de biologie" not in extracted
    assert "Page 1" not in extracted
    assert "Page 2" not in extracted
    assert "La membrane protège la cellule." in extracted
    assert {section.title for section in sections} >= {"Cellule", "Membrane"}


def test_does_not_remove_single_page_margin_text() -> None:
    assert _repeated_margin_lines([["En-tête", "Texte", "Pied"]]) == set()
