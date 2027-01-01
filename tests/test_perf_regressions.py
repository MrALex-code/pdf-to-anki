"""Bound extraction early and avoid regex scans that cannot match."""

import pymupdf as fitz
import pytest
from src import gui_worker, generator
from src.extractor import Section, extract_sections


def test_gui_opens_pdf_only_once(tmp_path, monkeypatch):
    path = tmp_path / 'course.pdf'
    with fitz.open() as doc:
        doc.new_page().insert_text((72,72), 'INTRODUCTION\nLa tension est une grandeur électrique.')
        doc.save(path)
    original = fitz.open
    calls = []
    def counted(*args, **kwargs):
        calls.append(args[0]); return original(*args, **kwargs)
    monkeypatch.setattr(fitz, 'open', counted)
    result = gui_worker.generate_document(path)
    assert result['cards'] and calls == [path]


def test_raw_text_cap_stops_before_reading_remaining_pages(tmp_path, monkeypatch):
    path = tmp_path / 'oversize.pdf'
    with fitz.open() as doc:
        for i in range(10):
            doc.new_page().insert_text((72,72), f'Page {i+1}\nA long synthetic sentence without a definition.')
        doc.save(path)
    monkeypatch.setattr(gui_worker, 'MAX_RAW_TEXT_CHARS', 70, raising=False)
    original = fitz.Page.get_text
    reads = []
    def counted(page, *args, **kwargs):
        reads.append(page.number);return original(page,*args,**kwargs)
    monkeypatch.setattr(fitz.Page, 'get_text', counted)
    with pytest.raises(ValueError,match='trop de texte'):
        gui_worker.generate_document(path)
    assert reads == [0,1]
    extract_sections(path)  # CLI remains uncapped, even when repeated margins remove all text.
    assert reads == [0,1] + list(range(10))


def test_margin_facts_and_section_start_pages_unchanged(tmp_path):
    path = tmp_path / 'facts.pdf'
    with fitz.open() as doc:
        for i in range(1,4):
            doc.new_page().insert_text((72,72), f'Cours commun\nCHAPITRE {i}\nTension = {10*i} volts.\nLe texte du chapitre est unique au numéro {i}.\nPage {i}')
        doc.save(path)
    cli = extract_sections(path)
    result = gui_worker.generate_document(path)
    assert [s.page_number for s in cli] == [1,2,3]
    for i, section in enumerate(cli,1):
        assert f'Tension = {10*i} volts.' in section.text
        assert any(c['page']==i and f'Tension = {10*i} volts.' in c['answer'] for c in result['cards'])


def test_non_definition_sentences_skip_expensive_patterns(monkeypatch):
    class MustNotSearch:
        def search(self,*_): pytest.fail('A regex cannot match without its required marker.')
    monkeypatch.setattr(generator,'_DEFINITION',MustNotSearch())
    monkeypatch.setattr(generator,'_COLON_DEFINITION',MustNotSearch())
    cards=generator.generate_flashcards([Section('Cours','Une observation synthétique sans marqueur de définition.',1)])
    assert len(cards)==1


def test_definition_matching_retains_original_grammar():
    text='La tension est une grandeur électrique. La vitesse se définit comme une grandeur vectorielle. Energy IS the capacity to perform work. Masse: quantité de matière présente. - alpha\n- beta\n- gamma'
    cards=generator.generate_flashcards([Section('Cours',text,1)])
    expected=[('Que signifie « La tension » ?', 'une grandeur électrique.'),('Que signifie « La vitesse » ?', 'une grandeur vectorielle.'),('Que signifie « Energy » ?', 'the capacity to perform work.'),('Que signifie « Masse » ?', 'quantité de matière présente.')]
    for pair in expected: assert pair in [(c.question,c.answer) for c in cards]
    assert any('beta\n- gamma' in c.answer for c in cards)


def test_gui_rejects_proven_retained_text_before_full_extraction(tmp_path, monkeypatch):
    path = tmp_path / 'long.pdf'
    with fitz.open() as doc:
        for i in range(10):
            lines = [f'Line {i}-{j} contains unique synthetic factual content.' for j in range(8)]
            doc.new_page().insert_text((72,72),'\n'.join(lines))
        doc.save(path)
    monkeypatch.setattr(gui_worker, 'MAX_TEXT_CHARS', 120)
    monkeypatch.setattr(gui_worker, 'MAX_RAW_TEXT_CHARS', 100_000)
    original=fitz.Page.get_text; reads=[]
    def counted(page,*args,**kwargs):
        reads.append(page.number);return original(page,*args,**kwargs)
    monkeypatch.setattr(fitz.Page,'get_text',counted)
    with pytest.raises(ValueError,match='trop de texte'):
        gui_worker.generate_document(path)
    assert reads == [0,1]


def test_repeated_margins_do_not_trigger_cleaned_text_budget(tmp_path, monkeypatch):
    path=tmp_path/'headers.pdf'
    with fitz.open() as doc:
        for i in range(3):
            doc.new_page().insert_text((72,72), f'Entête répétée assez longue.\nUnique fait {i}.\nPied répété assez long.')
        doc.save(path)
    monkeypatch.setattr(gui_worker,'MAX_TEXT_CHARS',70)
    monkeypatch.setattr(gui_worker,'MAX_RAW_TEXT_CHARS',1000)
    result=gui_worker.generate_document(path)
    assert result['cards'] and all(f'Unique fait {i}.' in result['cards'][0]['answer'] for i in range(3))
