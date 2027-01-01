"""Cartéclat tests exercise the real loopback HTTP boundary with synthetic PDFs."""
import csv
import http.client
import io
import json
from threading import Thread

import pymupdf as fitz
import pytest

from src import gui
from src.gui_worker import generate_document
from src.generator import Flashcard


@pytest.fixture
def server():
    instance = gui.create_server(port=0)
    thread = Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        yield instance
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join(timeout=3)


def request(server, method, path, body=None, headers=None):
    client = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=15)
    try:
        client.request(method, path, body, headers or {})
        response = client.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        client.close()


def authorized(server, content_type='application/pdf'):
    status, _, body = request(server, 'GET', '/api/session')
    assert status == 200
    return {'Origin': f'http://127.0.0.1:{server.server_port}', 'X-CSRF-Token': json.loads(body)['token'], 'Content-Type': content_type}


def pdf(text='INTRODUCTION\nLa tension est une grandeur électrique.'):
    with fitz.open() as doc:
        page = doc.new_page()
        if text:
            page.insert_text((72,72), text)
        return doc.tobytes()


def test_real_generation_and_provenance(server):
    status, _, body = request(server, 'POST', '/api/generate', pdf(), authorized(server))
    result = json.loads(body)
    assert status == 200, result
    assert result['pages'] == 1 and result['mode'] == 'offline'
    assert any('tension' in c['answer'] for c in result['cards'])
    assert all(c['page'] == 1 and c['section'] == 'INTRODUCTION' for c in result['cards'])


@pytest.mark.parametrize('bad_header,bad_value', [('Host','attacker.invalid'), ('Origin','http://attacker.invalid'), ('X-CSRF-Token','invalid')])
def test_forged_boundary_rejected(server,bad_header,bad_value):
    headers = authorized(server)
    headers[bad_header] = bad_value
    assert request(server,'POST','/api/generate',pdf(),headers)[0] == 403


def test_session_host_rejected_and_no_cors(server):
    status, headers, _ = request(server,'GET','/api/session',headers={'Host':'127.0.0.1.attacker.invalid'})
    assert status == 403
    assert 'Access-Control-Allow-Origin' not in headers


def test_invalid_scanned_and_wrong_type_rejected(server):
    headers = authorized(server)
    assert request(server,'POST','/api/generate',b'%PDF-invalid',headers)[0] == 422
    status, _, body = request(server,'POST','/api/generate',pdf(''),headers)
    assert status == 422 and 'OCR' in json.loads(body)['error']
    headers['Content-Type'] = 'text/plain'
    assert request(server,'POST','/api/generate',pdf(),headers)[0] == 415


def test_oversize_rejected_before_body(server, monkeypatch):
    monkeypatch.setattr(gui,'MAX_PDF_BYTES',10)
    assert request(server,'POST','/api/generate',pdf(),authorized(server))[0] == 413


def test_exports_actual_cards_and_escaping(server):
    cards = [{'question':'Question; "citation"','answer':'x < y\nligne 2','section':'Cours'}, {'question':'#test','answer':'<img src="https://example.invalid/a">','section':''}]
    headers = authorized(server,'application/json')
    for fmt in ('anki','md'):
        status, response_headers, body = request(server,'POST','/api/export',json.dumps({'format':fmt,'cards':cards}),headers)
        assert status == 200
        assert 'attachment' in response_headers['Content-Disposition']
        text = body.decode('utf-8')
        if fmt == 'anki':
            lines = io.StringIO(text)
            assert [lines.readline().strip() for _ in range(3)] == ['#separator:Semicolon','#html:false','#columns:Front;Back']
            assert list(csv.reader(lines,delimiter=';')) == [[c['question'],c['answer']] for c in cards]
        else:
            assert 'x &lt; y' in text and '&lt;img' in text


@pytest.mark.parametrize('payload',[b'invalid',b'{"format":"csv","cards":[]}',b'{"format":"anki","cards":[]}',b'{"format":"anki","cards":[{"question":"","answer":"x"}]}'])
def test_bad_exports_refused(server,payload):
    assert request(server,'POST','/api/export',payload,authorized(server,'application/json'))[0] == 422


def test_ollama_is_explicit_and_provenance_ambiguous(monkeypatch,tmp_path):
    from src import gui_worker
    path=tmp_path/'course.pdf'; path.write_bytes(pdf())
    from src.extractor import Section
    monkeypatch.setattr(gui_worker,'extract_document_sections',lambda *_: [Section('X','a',1),Section('X','b',2)])
    def fake_generate(sections,model):
        assert model == 'qwen3:latest'
        return [Flashcard('Q','A','X')]
    monkeypatch.setattr(gui_worker,'generate_flashcards',fake_generate)
    result=generate_document(path,'qwen3:latest')
    assert result['mode']=='ollama' and result['cards'][0]['page'] is None


def test_ollama_cloud_name_rejected(server):
    headers=authorized(server); headers['X-Ollama-Model']='qwen3:cloud'
    assert request(server,'POST','/api/generate',pdf(),headers)[0]==422


def test_static_ui_routes_and_security_headers(server):
    status, headers, body=request(server,'GET','/')
    assert status==200 and b'Cart' in body and b'/app.js' in body
    assert "default-src 'self'" in headers['Content-Security-Policy']
    assert 'no-store' in headers['Cache-Control']
    for path in ('/app.js','/style.css','/logo.svg'):
        assert request(server,'GET',path)[0]==200
    assert request(server,'GET','/../README.md')[0]==404


def test_encrypted_pdf_rejected(server):
    with fitz.open() as doc:
        doc.new_page().insert_text((72,72), 'Texte synthétique.')
        raw=doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw='owner',user_pw='secret')
    status, _, body=request(server,'POST','/api/generate',raw,authorized(server))
    assert status==422 and 'chiffré' in json.loads(body)['error']


def test_page_limit_rejected(server):
    with fitz.open() as doc:
        for _ in range(151): doc.new_page()
        raw=doc.tobytes()
    status, _, body=request(server,'POST','/api/generate',raw,authorized(server))
    assert status==422 and '150 pages' in json.loads(body)['error']


def test_text_limit_before_generation(monkeypatch,tmp_path):
    from src import gui_worker
    from src.extractor import Section
    path=tmp_path/'course.pdf';path.write_bytes(pdf())
    monkeypatch.setattr(gui_worker,'MAX_TEXT_CHARS',10)
    monkeypatch.setattr(gui_worker,'extract_document_sections',lambda *_: [Section('X','this is too long',1)])
    monkeypatch.setattr(gui_worker,'generate_flashcards',lambda *_: pytest.fail('must not generate'))
    with pytest.raises(ValueError,match='trop de texte'):
        generate_document(path)


def test_ollama_failure_is_clear_and_private(monkeypatch,tmp_path):
    from src import gui_worker
    path=tmp_path/'course.pdf';path.write_bytes(pdf())
    def fail(*_): raise RuntimeError('private internal data')
    monkeypatch.setattr(gui_worker,'generate_flashcards',fail)
    with pytest.raises(ValueError,match='Ollama') as error:
        generate_document(path,'qwen3:latest')
    assert 'private' not in str(error.value)


def test_worker_timeout_cleans_temporary_upload(monkeypatch):
    import subprocess
    from pathlib import Path
    paths=[]
    def timeout(command, **kwargs):
        paths.append(Path(command[-1]));assert paths[0].is_file()
        assert kwargs['timeout']==35
        raise subprocess.TimeoutExpired(command,35)
    monkeypatch.setattr(gui.subprocess,'run',timeout)
    with pytest.raises(gui.ApiError,match='trop de temps'):
        gui.generate_pdf(pdf(),None)
    assert paths and not paths[0].exists() and not paths[0].parent.exists()
