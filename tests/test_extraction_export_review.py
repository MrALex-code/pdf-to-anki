"""Regression tests for the extraction and export public interfaces."""

import csv
from pathlib import Path

import pymupdf as fitz

from src.exporters import export_anki, export_markdown
from src.extractor import extract_sections
from src.generator import Flashcard


def make_pdf(path: Path, pages: list[str]) -> None:
    with fitz.open() as document:
        for text in pages:
            page = document.new_page()
            page.insert_text((72, 72), text)
        document.save(path)


def test_normalized_margin_variants_count_once_per_page(tmp_path):
    pdf_path = tmp_path / "lesson.pdf"
    make_pdf(pdf_path, ["Version 1.\nVersion 2.\nFirst lesson.", "A separate lesson."])

    content = "\n".join(section.text for section in extract_sections(pdf_path))

    assert "Version 1." in content
    assert "Version 2." in content


def test_repeated_margin_text_is_preserved_in_page_body(tmp_path):
    pdf_path = tmp_path / "lesson.pdf"
    make_pdf(pdf_path, [
        "Common text.\nAlpha.\nBeta.\nCommon text.\nGamma.\nDelta.\nEpsilon.\nZeta.",
        "Common text.\nEta.\nTheta.\nIota.\nKappa.\nLambda.\nMu.\nNu.",
    ])

    content = "\n".join(section.text for section in extract_sections(pdf_path))

    assert content.count("Common text.") == 1
    assert "Beta.\nCommon text.\nGamma." in content


def test_consecutive_heading_candidates_do_not_swallow_course_content(tmp_path):
    pdf_path = tmp_path / "lesson.pdf"
    make_pdf(pdf_path, ["Introduction\nThe first observation\nThe complete observation follows.\nFinal note"])

    sections = extract_sections(pdf_path)

    assert sections[0].title == "Introduction"
    assert "The first observation" in sections[0].text
    assert "Final note" in "\n".join(section.text for section in sections)


def test_heading_only_document_still_yields_course_text(tmp_path):
    pdf_path = tmp_path / "lesson.pdf"
    make_pdf(pdf_path, ["Important fact"])

    sections = extract_sections(pdf_path)

    assert "Important fact" in "\n".join(section.text for section in sections)


def test_anki_csv_has_import_directives_and_roundtrips_literal_cards(tmp_path):
    path = tmp_path / "revision.csv"
    cards = [
        Flashcard('#Question', 'x < y & z > 0\nDeuxième ligne.'),
        Flashcard('Question; "quoted"', 'Réponse; "citation"'),
        Flashcard('What is this?', '<img src="https://example.invalid/a">'),
    ]
    export_anki(cards, path)

    with path.open(encoding="utf-8", newline="") as stream:
        assert stream.readline().strip() == "#separator:Semicolon"
        assert stream.readline().strip() == "#html:false"
        assert stream.readline().strip() == "#columns:Front;Back"
        assert stream.read(1) != "#"
        stream.seek(0)
        for _ in range(3):
            stream.readline()
        assert list(csv.reader(stream, delimiter=";")) == [[card.question, card.answer] for card in cards]


def test_markdown_treats_card_html_and_embeds_as_literal_text(tmp_path):
    path = tmp_path / "revision.md"
    export_markdown([
        Flashcard("Why is x < y?", '<img src="https://example.invalid/a">\n![[private-note]]\n![image](https://example.invalid/b)\nx > 0 & y > 0', '<iframe>Course</iframe>')
    ], path)

    content = path.read_text(encoding="utf-8")

    assert "## &lt;iframe&gt;Course&lt;/iframe&gt;" in content
    assert "### 1. Why is x &lt; y?" in content
    assert '&lt;img src="https://example.invalid/a"&gt;' in content
    assert "!&#91;&#91;private-note&#93;&#93;" in content
    assert "!&#91;image&#93;(https://example.invalid/b)" in content
    assert "x &gt; 0 &amp; y &gt; 0" in content
