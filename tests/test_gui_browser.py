"""Optional real Chromium workflow; no runtime browser dependency is introduced."""
import csv
import os
from pathlib import Path
from threading import Thread

import pymupdf as fitz
import pytest
from src.gui import create_server


CHROMIUM = os.environ.get('CARTECLAT_CHROMIUM')

@pytest.mark.skipif(not CHROMIUM or not Path(CHROMIUM).is_file(), reason='Set CARTECLAT_CHROMIUM to a working Chromium executable for optional visual QA')
def test_real_browser_atelier(tmp_path):
    api = pytest.importorskip('playwright.sync_api')
    pdf = tmp_path / 'cours-synthetique.pdf'
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((72,72), 'INTRODUCTION\nLa tension est une grandeur électrique.\nLe courant est un déplacement de charges.')
        doc.save(pdf)
    server = create_server(0)
    thread = Thread(target=server.serve_forever,daemon=True); thread.start()
    try:
        with api.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox'])
            try:
                page = browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
                errors=[]; requests=[]
                page.on('pageerror',lambda error: errors.append(str(error)))
                page.on('request',lambda request: requests.append(request.url))
                page.on('dialog',lambda dialog: dialog.accept())
                page.goto(server.origin)
                snapshots = os.environ.get('CARTECLAT_SCREENSHOTS')
                if snapshots: page.screenshot(path=str(Path(snapshots)/'import.png'),full_page=True)
                page.locator('#pdf').set_input_files(str(pdf))
                page.locator('#generate').wait_for(state='visible')
                assert not any('/api/generate' in url for url in requests)
                page.locator('#generate').click()
                page.locator('#review').wait_for(state='visible')
                assert 'p. 1' in page.locator('#page-reference').inner_text()
                assert 'cours-synthetique.pdf' in page.locator('#document-name').inner_text()
                if snapshots: page.screenshot(path=str(Path(snapshots)/'review.png'),full_page=True)
                page.locator('#question').fill('Question modifiée')
                page.locator('#answer').fill('x < y\nligne 2')
                page.locator('#toggle-answer').click()
                assert not page.locator('#answer').is_visible()
                page.locator('#toggle-answer').click()
                page.locator('#next').click()
                page.locator('#question').fill('Question modifiée')
                assert 'rectos identiques' in page.locator('#duplicate-warning').inner_text()
                page.locator('#skip').click()
                assert page.locator('#duplicate-warning').is_hidden()
                page.locator('#prepare-export').click()
                page.locator('#export').wait_for(state='visible')
                if snapshots: page.screenshot(path=str(Path(snapshots)/'export.png'),full_page=True)
                with page.expect_download() as downloaded:
                    page.locator('#download-anki').click()
                path = tmp_path/'cartes.csv'; downloaded.value.save_as(path)
                with path.open(encoding='utf-8',newline='') as stream:
                    assert stream.readline().strip()=='#separator:Semicolon'
                    stream.readline();stream.readline()
                    rows=list(csv.reader(stream,delimiter=';'))
                assert ['Question modifiée','x < y\nligne 2'] in rows
                assert sum(row[0]=='Question modifiée' for row in rows)==1
                with page.expect_download() as downloaded:
                    page.locator('#download-md').click()
                md=tmp_path/'cartes.md';downloaded.value.save_as(md)
                assert 'x &lt; y' in md.read_text(encoding='utf-8')
                page.locator('nav button[data-screen="review"]').click()
                page.locator('#delete').click()
                assert 'ignorée' not in page.locator('#skipped-label').inner_text() or page.locator('#skipped-label').is_hidden()
                for width in [320,390,768,1024,1440]:
                    page.set_viewport_size({'width':width,'height':900})
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'overflow {width}'
                page.set_viewport_size({'width':390,'height':844})
                if snapshots: page.screenshot(path=str(Path(snapshots)/'mobile-review.png'),full_page=True)
                while page.locator('#previous').is_enabled(): page.locator('#previous').click()
                if page.locator('#next').is_enabled():
                    assert page.evaluate('document.activeElement.id') == 'next'
                    while page.locator('#next').is_enabled(): page.locator('#next').click()
                    assert page.evaluate('document.activeElement.id') == 'previous'
                while page.locator('#delete').is_visible(): page.locator('#delete').click()
                assert page.evaluate('document.activeElement.id') == 'empty-review'
                assert not errors, errors
                assert all(url.startswith(server.origin+'/') for url in requests), requests
            finally:
                browser.close()
    finally:
        server.shutdown();server.server_close();thread.join(timeout=3)
