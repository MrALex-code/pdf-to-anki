"""Preserve numeric facts, source pages, and list formatting."""

import pymupdf as fitz

from src.exporters import export_markdown
from src.extractor import Section, extract_sections
from src.generator import generate_flashcards


def make_pdf(path, texts):
    with fitz.open() as document:
        for text in texts:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        document.save(path)


def test_distinct_numbered_facts_are_not_mistaken_for_page_numbers(tmp_path):
    path = tmp_path / 'numbers.pdf'
    make_pdf(path, ['Voltage is 10 volts.\nPage 1', 'Voltage is 20 volts.\nPage 2'])
    content = '\n'.join(s.text for s in extract_sections(path))
    assert 'Voltage is 10 volts.' in content
    assert 'Voltage is 20 volts.' in content
    assert 'Page 1' not in content and 'Page 2' not in content


def test_unheaded_content_source_page_reflects_first_text(tmp_path):
    path = tmp_path / 'blank-first.pdf'
    make_pdf(path, ['', 'The first readable sentence.'])
    assert extract_sections(path) == [Section('Document', 'The first readable sentence.', 2)]


def test_bullet_answers_keep_line_boundaries(tmp_path):
    cards = generate_flashcards([Section('Principles', '- first principle\n- second principle', 1)])
    assert any(c.answer == '- first principle\n- second principle' for c in cards)

    path = tmp_path / "revision.md"
    export_markdown(cards, path)
    assert "**Réponse :**\n\n- first principle\n- second principle" in path.read_text(encoding="utf-8")
